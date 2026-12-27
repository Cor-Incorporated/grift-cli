"""v1.0.3 regression tests: grift me resilience on real-world workspaces.

Covers:
1. Preferring complete non-hidden clones over partial (promisor) clones and
   dot-prefixed scratch directories when deduplicating identical histories.
2. Gracefully skipping standalone partial (promisor) clones during folder
   discovery instead of crashing the whole multi-repo run.
3. Skipping `.worktrees` nested inside an already-discovered git checkout
   while still discovering worktrees when a `.worktrees` directory itself is
   passed as the search root.
4. Summarizing large duplicate-history notices instead of flooding stderr.
"""

from __future__ import annotations

import io
import os
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tep_cli.__main__ import main
from tep_cli.me_cmd import _format_merged_others
from tep_core.checkouts import find_checkouts, is_promisor_repo

_EMAIL = "hanako@example.com"
_NAME = "Hanako Example"


def _git(repo: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": _NAME,
        "GIT_AUTHOR_EMAIL": _EMAIL,
        "GIT_COMMITTER_NAME": _NAME,
        "GIT_COMMITTER_EMAIL": _EMAIL,
        "GIT_AUTHOR_DATE": "2025-05-10T10:00:00+0000",
        "GIT_COMMITTER_DATE": "2025-05-10T10:00:00+0000",
    }
    proc = subprocess.run(  # noqa: S603
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    return proc.stdout.strip()


def _init_repo(path: Path, filename: str) -> None:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.name", _NAME)
    _git(path, "config", "user.email", _EMAIL)
    for i in range(1, 4):
        (path / filename).write_text(f"v = {i}\n", encoding="utf-8")
        _git(path, "add", filename)
        _git(path, "commit", "-m", f"feat: step {i}")


def _run_cli(argv: list[str], cwd: Path) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    prev = Path.cwd()
    os.chdir(cwd)
    try:
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
    finally:
        os.chdir(prev)
    return code, out.getvalue(), err.getvalue()


def test_find_checkouts_skips_nested_worktrees_but_discovers_worktrees_root(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    repo = workspace / "alpha"
    _init_repo(repo, "app.py")

    wt = repo / ".worktrees" / "agent" / "feat-branch"
    wt.parent.mkdir(parents=True, exist_ok=True)
    _git(repo, "worktree", "add", "-b", "feat/branch", str(wt))

    # Scanning workspace skips `.worktrees` inside `alpha` (already a checkout).
    found_workspace = find_checkouts([workspace])
    assert found_workspace == [repo.resolve()]

    # Scanning `.worktrees` directly still discovers the worktrees inside it.
    found_wt_root = find_checkouts([repo / ".worktrees"])
    assert found_wt_root == [wt.resolve()]


def test_me_prefers_complete_non_hidden_clone_over_hidden_promisor_clone(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    complete = workspace / "real-app"
    _init_repo(complete, "app.py")

    # Dot-prefixed scratch directory is skipped by default during parent-folder discovery.
    hidden_promisor = workspace / ".scratch" / "real-app"
    hidden_promisor.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(  # noqa: S603
        ["git", "clone", str(complete), str(hidden_promisor)],
        check=True,
        capture_output=True,
        text=True,
    )
    _git(hidden_promisor, "config", "remote.origin.promisor", "true")
    _git(hidden_promisor, "config", "extensions.partialclone", "origin")

    assert is_promisor_repo(hidden_promisor) is True
    assert is_promisor_repo(complete) is False

    # 1) Parent-folder auto-discovery skips `.scratch` entirely, scanning only `real-app`.
    code, stdout, stderr = _run_cli(["me", "--email", _EMAIL, "--yes"], cwd=workspace)
    assert code == 0, stderr
    assert "| real-app |" in stdout
    assert ".scratch/real-app" not in stderr
    assert "履歴が不完全" not in stderr

    # 2) When both checkouts are explicitly passed, dedup safety guard still picks complete over promisor.
    code2, stdout2, stderr2 = _run_cli(
        ["me", str(hidden_promisor), str(complete), "--email", _EMAIL, "--yes"],
        cwd=workspace,
    )
    assert code2 == 0, stderr2
    assert "| real-app |" in stdout2
    assert "数えるのは workspace/real-app。" in stderr2
    assert ".scratch/real-app" in stderr2
    assert "履歴が不完全" not in stderr2


def test_me_skips_standalone_promisor_repo_during_folder_discovery(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    healthy = workspace / "healthy"
    _init_repo(healthy, "app.py")

    partial = workspace / "partial-only"
    _init_repo(partial, "lib.py")
    _git(partial, "config", "remote.origin.promisor", "true")
    _git(partial, "config", "extensions.partialclone", "origin")

    code, stdout, stderr = _run_cli(["me", "--email", _EMAIL, "--yes"], cwd=workspace)
    assert code == 0, stderr
    assert "| healthy |" in stdout
    assert "partial-only" not in stdout
    assert "履歴が不完全（partial clone / promisor）" in stderr
    assert "partial-only" in stderr


def test_format_merged_others_summarizes_when_more_than_five() -> None:
    assert _format_merged_others(["a", "b", "c"]) == "a、b、c"
    assert _format_merged_others(["a", "b", "c", "d", "e"]) == "a、b、c、d、e"
    assert _format_merged_others(["a", "b", "c", "d", "e", "f"]) == "a、b、c ほか 3 件"
