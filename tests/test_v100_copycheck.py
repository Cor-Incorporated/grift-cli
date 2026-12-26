"""Someone else's history under the person's name (1.0.0a1, ADR-0008 R5).

In a copy of a public repository, 14 replayed commits counted as the person's
(2026-12-06); with the upstream at hand, 13 had the same patch as another author's
commit.

Falsification pairs:

- commits with the same patch as another author's commit (in another project of the
  run or in --parent-repo) leave the counts, and the number is shown;
- changes dated before the repository's first commit are shown as a cue;
- a fork that kept its upstream history shows no cue;
- a record made against --parent-repo cannot be verified without it, and a receiver
  can run the check against an upstream of their own choosing;
- reading the patches runs no command configured in the repository.
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from git_fixture import commit, init_repo
from tep_cli.__main__ import main
from tep_core.copycheck import patch_ids

EMAIL = "kt@example.com"
OTHER = "upstream.author@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _upstream(path: Path) -> Path:
    repo = init_repo(path)
    commit(
        repo,
        email=OTHER,
        date="2024-01-01",
        message="init",
        filename="README.md",
        content="lib\n",
        name="Upstream",
    )
    for index in range(1, 5):
        commit(
            repo,
            email=OTHER,
            date=f"2024-0{index + 1}-01",
            message=f"feat: part {index}",
            filename=f"src/part_{index}.py",
            content=f"value = {index}\n",
            name="Upstream",
        )
    return repo


def _copied(path: Path) -> Path:
    """The upstream's first state imported, then its four changes replayed as mine."""

    repo = init_repo(path)
    commit(
        repo,
        email=EMAIL,
        date="2026-10-01",
        message="Initial import",
        filename="README.md",
        content="lib\n",
        name="Hanako Example",
    )
    for index in range(1, 5):
        commit(
            repo,
            email=EMAIL,
            date=f"2024-0{index + 1}-01",
            message=f"feat: part {index}",
            filename=f"src/part_{index}.py",
            content=f"value = {index}\n",
            name="Hanako Example",
        )
    return repo


def _own(path: Path) -> Path:
    repo = init_repo(path)
    for index in range(3):
        commit(
            repo,
            email=EMAIL,
            date=f"2025-0{index + 1}-10",
            message=f"feat: own {index}",
            filename=f"src/own_{index}.py",
            name="Hanako Example",
        )
    return repo


def _me(repos: list[Path], out: Path, identity: Path, *extra: str) -> dict:
    code, _out, err = _run(
        ["me", *map(str, repos), "--yes", "--detail", "--email", EMAIL, "--save-identity", str(identity)]
        + ["--format", "both", "--out", str(out), *extra]
    )
    assert code == 0, err
    return json.loads((out / "me.json").read_text(encoding="utf-8"))


def test_replayed_commits_leave_the_counts_and_are_shown(tmp_path: Path) -> None:
    upstream, copied, own = (
        _upstream(tmp_path / "up"),
        _copied(tmp_path / "copied"),
        _own(tmp_path / "own"),
    )
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    person = _me([copied, own], out, identity, "--parent-repo", str(upstream))
    row = person["projects"][0]
    # the import itself has the same patch as the upstream's first commit
    assert row["copy_checks"]["same_patch_as_others"] == 5
    assert row["copy_checks"]["authored_before_root"] == 4
    assert row["copy_checks"]["first_root_day"] == "2026-10-01"
    assert row["person_commits"] == 0
    markdown = (out / "me.md").read_text(encoding="utf-8")
    assert (
        "copied: あなたの変更のうち 5 件が、ほかの人の変更と同じ差分でした（比べた相手は、ほかのプロジェクト、--parent-repoです）"
        in markdown
    )
    assert "最初の変更（2026-10-01）より前の日付の変更が 4 件あります" in markdown

    argv = ["verify", str(out), "--identity", str(identity), "--repos", str(copied), str(own)]
    code, stdout, _err = _run(argv)
    assert code == 2 and stdout.startswith("CANNOT_VERIFY") and "--parent-repo" in stdout
    code, stdout, _err = _run([*argv, "--parent-repo", str(upstream)])
    assert code == 0 and stdout.startswith("VERIFIED"), stdout


def test_a_fork_that_kept_its_upstream_shows_no_cue(tmp_path: Path) -> None:
    upstream = _upstream(tmp_path / "up")
    fork = tmp_path / "fork"
    subprocess.run(["git", "clone", "-q", str(upstream), str(fork)], check=True)
    commit(
        fork,
        email=EMAIL,
        date="2025-06-01",
        message="feat: mine",
        filename="src/mine.py",
        name="Hanako Example",
    )
    own = _own(tmp_path / "own")
    person = _me(
        [fork, own], tmp_path / "me", tmp_path / "identity.toml", "--parent-repo", str(upstream)
    )
    cue = person["projects"][0]["copy_checks"]
    assert cue["same_patch_as_others"] == 0 and cue["authored_before_root"] == 0
    assert person["projects"][0]["person_commits"] == 1


def test_a_receiver_can_check_against_an_upstream_of_their_choice(tmp_path: Path) -> None:
    upstream, copied, own = (
        _upstream(tmp_path / "up"),
        _copied(tmp_path / "copied"),
        _own(tmp_path / "own"),
    )
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    person = _me([copied, own], out, identity)  # the person passes no upstream
    assert person["projects"][0]["copy_checks"]["same_patch_as_others"] == 0
    code, stdout, _err = _run(
        ["verify", str(out), "--identity", str(identity), "--repos", str(copied), str(own)]
        + ["--parent-repo", str(upstream)]
    )
    assert code == 0 and stdout.startswith("VERIFIED"), stdout
    assert f"{copied}: 5 of the person's commits have the same patch" in stdout


def test_reading_patches_runs_no_configured_command(tmp_path: Path) -> None:
    repo = _upstream(tmp_path / "up")
    marker = tmp_path / "ran"
    script = tmp_path / "evil.sh"
    script.write_text(f'#!/bin/sh\ntouch {marker}\ncat "$1" 2>/dev/null\n', encoding="utf-8")
    script.chmod(0o755)
    for key, value in (
        ("diff.external", str(script)),
        ("diff.conv.textconv", str(script)),
    ):
        subprocess.run(["git", "-C", str(repo), "config", key, value], check=True)
    (repo / ".git" / "info" / "attributes").write_text("* diff=conv\n", encoding="utf-8")
    assert len(patch_ids(repo)) == 5
    assert not marker.exists()


def test_patch_ids_do_not_follow_diff_settings(tmp_path: Path) -> None:
    """Review M3: diff.context=0 in a clone changed the ids, so a copy could hide."""

    repo = _upstream(tmp_path / "up")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(repo), str(clone)], check=True)
    for key, value in (
        ("diff.context", "0"),
        ("diff.noprefix", "true"),
        ("diff.algorithm", "patience"),
        ("diff.renames", "copies"),
    ):
        subprocess.run(["git", "-C", str(clone), "config", key, value], check=True)
    assert patch_ids(clone) == patch_ids(repo)


def test_verify_with_an_unrelated_parent_cannot_verify(tmp_path: Path) -> None:
    """Review M4: a parent without the pinned commit raised a traceback."""

    upstream, copied, own = _upstream(tmp_path / "up"), _copied(tmp_path / "copied"), _own(tmp_path / "own")
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    _me([copied, own], out, identity, "--parent-repo", str(upstream))
    stranger = _own(tmp_path / "stranger")
    code, stdout, _err = _run(
        ["verify", str(out), "--identity", str(identity), "--repos", str(copied), str(own)]
        + ["--parent-repo", str(stranger)]
    )
    assert code == 2 and stdout.startswith("CANNOT_VERIFY"), stdout
