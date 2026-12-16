"""Repository-controlled tenant patterns must not stall author classification.

``.tep/identity.toml`` discovered from the tree under analysis (or from the
process cwd, for the legacy analyze/report fallback) is compiled and searched
against commit author addresses. One address must not keep ``grift analyze``,
``grift report``, ``grift repo``, ``grift actor --all``, export, or verify
from returning.

``grift project`` is not covered: it analyzes with an empty identity and never
loads repository email patterns. ``grift align`` is not covered: it requires an
explicit identity file and refuses email patterns before classification.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from git_fixture import commit, init_repo
from tep_core.version import DEFINITION_VERSION

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
# One commit. Long enough that an unbounded backtracking search cannot finish
# inside the deadline on CPython's regular-expression engine, and short enough
# that a bounded or rejected pattern still classifies this repository promptly.
REPEAT = 32
DEADLINE_SECONDS = 10

# Distinct nested patterns so a denylist of one literal does not satisfy both.
_PATTERNS = {
    "a": "(a+)+$",
    "b": "(b+)+$",
}


def _identity_text(schema: str, pattern: str) -> str:
    return (
        f'schema_version = "{schema}"\n\n'
        "[tenant]\n"
        f"email_patterns = [{json.dumps(pattern)}]\n"
    )


def _hostile_email(letter: str) -> str:
    return letter * REPEAT + "!"


def _repo_with_committed_identity(tmp: Path, *, schema: str, letter: str) -> Path:
    repo = init_repo(tmp / "repo")
    commit(
        repo,
        email=_hostile_email(letter),
        date="2026-01-02",
        message="crafted",
        filename=".tep/identity.toml",
        content=_identity_text(schema, _PATTERNS[letter]),
        name="Author",
    )
    return repo


def _repo_without_identity(tmp: Path, *, letter: str) -> Path:
    repo = init_repo(tmp / "repo")
    commit(
        repo,
        email=_hostile_email(letter),
        date="2026-01-02",
        message="crafted",
        filename="file.txt",
        content="notes\n",
        name="Author",
    )
    return repo


def _run(mode: str, repo: Path, cwd: Path, extra: str | None = None) -> None:
    argv = [sys.executable, str(Path(__file__).resolve()), mode, str(repo)]
    if extra is not None:
        argv.append(extra)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC) + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.Popen(
        argv,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    try:
        stdout, stderr = proc.communicate(timeout=DEADLINE_SECONDS)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        pytest.fail(
            f"{mode} did not finish within {DEADLINE_SECONDS}s while classifying "
            "one author address from a repository identity pattern"
        )
    text = stdout.decode("utf-8", errors="replace")
    err = stderr.decode("utf-8", errors="replace")
    assert "READY" in text, f"{mode} exited before classification started:\n{err or text}"
    assert proc.returncode is not None


def test_analyze_action_command_finishes(tmp_path: Path) -> None:
    """The bundled action runs ``grift analyze . --scope repo --format both --out .grift``."""
    repo = _repo_with_committed_identity(tmp_path, schema="identity-v1", letter="a")
    _run("analyze", repo, repo)


def test_report_finishes(tmp_path: Path) -> None:
    repo = _repo_with_committed_identity(tmp_path, schema="identity-v1", letter="a")
    _run("report", repo, repo)


def test_repo_command_finishes_from_committed_blob(tmp_path: Path) -> None:
    """``grift repo`` loads ``.tep/identity.toml`` from the fixed commit, not only the worktree."""
    repo = _repo_with_committed_identity(tmp_path, schema="identity-v1", letter="a")
    _run("repo", repo, repo)


def test_actor_all_finishes(tmp_path: Path) -> None:
    repo = _repo_with_committed_identity(tmp_path, schema="identity-v1", letter="a")
    _run("actor", repo, repo)


def test_analyze_export_finishes(tmp_path: Path) -> None:
    repo = _repo_with_committed_identity(tmp_path, schema="identity-v1", letter="a")
    _run("export", repo, repo, extra=str(tmp_path / "export-out"))


def test_verify_finishes_without_explicit_identity(tmp_path: Path) -> None:
    repo = _repo_with_committed_identity(tmp_path, schema="identity-v1", letter="a")
    sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    report = tmp_path / "stub-report.json"
    report.write_text(
        json.dumps(
            {
                "schema_version": "report-v1",
                "provenance": {
                    "analyzed_commit_sha": sha,
                    "definition_version": DEFINITION_VERSION,
                    "analysis_scope": "repo",
                },
            }
        ),
        encoding="utf-8",
    )
    _run("verify", repo, repo, extra=str(report))


def test_identity_v2_pattern_does_not_stall_analyze(tmp_path: Path) -> None:
    repo = _repo_with_committed_identity(tmp_path, schema="identity-v2", letter="b")
    _run("analyze", repo, repo)


def test_cwd_identity_fallback_does_not_stall_analyze(tmp_path: Path) -> None:
    """Legacy discovery also compiles ``./.tep/identity.toml`` when the target repo has none."""
    repo = _repo_without_identity(tmp_path, letter="b")
    home = tmp_path / "cwd"
    identity = home / ".tep" / "identity.toml"
    identity.parent.mkdir(parents=True)
    identity.write_text(_identity_text("identity-v1", _PATTERNS["b"]), encoding="utf-8")
    _run("analyze-cwd", repo, home)


def test_state_for_email_finishes_for_discovered_pattern(tmp_path: Path) -> None:
    repo = _repo_with_committed_identity(tmp_path, schema="identity-v1", letter="a")
    _run("state", repo, repo)


def _worker(mode: str, repo: Path, extra: str | None) -> int:
    from tep_cli.__main__ import main

    print("READY", flush=True)
    if mode == "analyze":
        return main(["analyze", ".", "--scope", "repo", "--format", "both", "--out", ".grift"])
    if mode == "analyze-cwd":
        return main(["analyze", str(repo), "--scope", "repo", "--format", "json"])
    if mode == "report":
        return main(["report"])
    if mode == "repo":
        return main(["repo", "."])
    if mode == "actor":
        return main(["actor", "--all", "."])
    if mode == "export":
        assert extra is not None
        return main(["analyze", ".", "--scope", "repo", "--format", "json", "--export", extra])
    if mode == "verify":
        assert extra is not None
        return main(["verify", extra, "--repo", str(repo)])
    if mode == "state":
        from tep_core.gitutil import read_commits
        from tep_core.identity import discover_legacy_identity

        identity = discover_legacy_identity(repo, None)
        email = read_commits(repo)[0].author_email
        identity.state_for_email(email)
        return 0
    raise SystemExit(f"unknown mode {mode}")


if __name__ == "__main__":
    mode_arg = sys.argv[1]
    repo_arg = Path(sys.argv[2])
    extra_arg = sys.argv[3] if len(sys.argv) > 3 else None
    raise SystemExit(_worker(mode_arg, repo_arg, extra_arg))
