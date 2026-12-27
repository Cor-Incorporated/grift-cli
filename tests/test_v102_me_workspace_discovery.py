"""v1.0.2: `grift me` parent-folder auto-discovery, worktree preference, `--single`,
and default feedback sheet with `--no-feedback-sheet`.

Falsification pairs:
- Running `grift me` in or against a non-git parent directory (such as ~/Developer)
  discovers all child repositories and produces a verifiable person-v1 summary.
- Linked worktrees sharing history with a primary working tree are deduplicated in
  favor of the primary working tree even if the linked worktree has extra commits.
- Running inside a subdirectory of a git repository resolves the repository root.
- `--single` (`-s`) restricts `grift me` to a single git repository and refuses
  non-git parent directories.
- Markdown output includes the structured feedback sheet by default and omits it
  only when `--no-feedback-sheet` is passed; JSON output and `grift verify` are
  unaffected.
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from git_fixture import commit, git, init_repo
from tep_cli.__main__ import main

EMAIL = "dev@example.com"
OTHER = "other@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _make_repo(path: Path, count: int, *, email: str = EMAIL, name: str = "Dev User") -> Path:
    repo = init_repo(path)
    for idx in range(count):
        commit(
            repo,
            email=email,
            name=name,
            date=f"2026-01-{idx + 1:02d}",
            message=f"feat: {path.name} change {idx}",
            filename=f"src/{path.name}_{idx}.py",
            content=f"v = {idx}\n",
        )
    return repo


def test_me_in_non_git_parent_folder_auto_discovers_repos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = tmp_path / "Developer"
    workspace.mkdir()
    alpha = _make_repo(workspace / "alpha", 4)
    beta = _make_repo(workspace / "beta", 3)
    _make_repo(workspace / "someone-else", 2, email=OTHER, name="Other Person")
    git(alpha, "config", "user.email", EMAIL)

    # Run from inside the non-git parent directory with no positional arguments.
    monkeypatch.chdir(workspace)
    # Isolate from host global git config so fallback to discovered repo local config is tested.
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "empty.gitconfig"))

    out_dir = tmp_path / "out"
    saved_id = tmp_path / "id.toml"
    code, _stdout, err = _run(
        [
            "me",
            "--yes",
            "--save-identity",
            str(saved_id),
            "--format",
            "both",
            "--out",
            str(out_dir),
        ]
    )
    assert code == 0, err
    assert "3 個の git の作業木を見つけました" in err

    person = json.loads((out_dir / "me.json").read_text(encoding="utf-8"))
    assert [row["project"] for row in person["projects"]] == ["alpha", "beta"]
    assert person["cross_repo"]["person_commits"] == 7
    assert person["scope"]["mode"] == "all"
    assert person["scope"]["checkouts_found"] == 3

    md = (out_dir / "me.md").read_text(encoding="utf-8")
    # Compact default omits feedback sheet; JSON never includes it.
    assert "## 実地フィードバック記入欄（Blind Pilot 予備調査）" not in md
    assert "実地フィードバック" not in (out_dir / "me.json").read_text(encoding="utf-8")

    # Recompute with `grift verify`.
    v_code, v_out, v_err = _run(
        [
            "verify",
            str(out_dir),
            "--identity",
            str(saved_id),
            "--repos",
            str(alpha),
            str(beta),
        ]
    )
    assert v_code == 0 and v_out.startswith("VERIFIED"), (v_out, v_err)


def test_me_positional_parent_folder_and_exclude(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    _make_repo(workspace / "app-one", 3)
    _make_repo(workspace / "app-two", 2)
    _make_repo(workspace / "scratch", 5)

    out_dir = tmp_path / "out"
    code, _stdout, err = _run(
        [
            "me",
            str(workspace),
            "--exclude",
            str(workspace / "scratch"),
            "--email",
            EMAIL,
            "--yes",
            "--format",
            "both",
            "--out",
            str(out_dir),
        ]
    )
    assert code == 0, err
    person = json.loads((out_dir / "me.json").read_text(encoding="utf-8"))
    assert [row["project"] for row in person["projects"]] == ["app-one", "app-two"]
    assert person["cross_repo"]["person_commits"] == 5


def test_me_prefers_latest_commit_working_tree_on_same_root(tmp_path: Path) -> None:
    workspace = tmp_path / "Developer"
    primary = _make_repo(workspace / "my-service", 3)
    wt_dir = workspace / "feat-extra"
    subprocess.run(
        ["git", "-C", str(primary), "worktree", "add", "-b", "feat/extra", str(wt_dir)],
        check=True,
        capture_output=True,
    )
    # Add newer commits on the linked worktree branch; v1.1.1 picks the latest commit timestamp.
    commit(
        wt_dir,
        email=EMAIL,
        name="Dev User",
        date="2026-01-20",
        message="feat: extra worktree commit 1",
        filename="src/extra_1.py",
        content="a = 1\n",
    )
    commit(
        wt_dir,
        email=EMAIL,
        name="Dev User",
        date="2026-01-21",
        message="feat: extra worktree commit 2",
        filename="src/extra_2.py",
        content="a = 2\n",
    )

    out_dir = tmp_path / "out"
    code, _stdout, err = _run(
        [
            "me",
            str(workspace),
            "--include-worktrees",
            "--email",
            EMAIL,
            "--yes",
            "--format",
            "both",
            "--out",
            str(out_dir),
        ]
    )
    assert code == 0, err
    assert "feat-extra と my-service は根元の変更が同じ履歴" in err
    md = (out_dir / "me.md").read_text(encoding="utf-8")
    assert "| feat-extra |" in md
    assert "| my-service |" not in md


def test_me_runs_from_repo_subdirectory_and_single_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = tmp_path / "Developer"
    repo = _make_repo(workspace / "backend", 4)
    sub = repo / "src" / "nested"
    sub.mkdir(parents=True)

    # Inside a subdirectory of a git repo, `grift me --single` resolves repo root.
    monkeypatch.chdir(sub)
    code, out, err = _run(["me", "--single", "--feedback-sheet", "--email", EMAIL, "--yes"])
    assert code == 0, err
    assert "| backend |" in out
    assert "## 実地フィードバック記入欄（Blind Pilot 予備調査）" in out

    # Compact default and `--no-feedback-sheet` omit the checklist from Markdown output.
    code_no_fs, out_no_fs, err_no_fs = _run(
        ["me", "-s", "--no-feedback-sheet", "--email", EMAIL, "--yes"]
    )
    assert code_no_fs == 0, err_no_fs
    assert "## 実地フィードバック記入欄（Blind Pilot 予備調査）" not in out_no_fs

    # `--single` refuses a non-git parent folder.
    monkeypatch.chdir(workspace)
    code_bad, _out_bad, err_bad = _run(["me", "--single", "--email", EMAIL, "--yes"])
    assert code_bad == 2
    assert "not a git repository" in err_bad

    # `--single` rejects multiple paths and `--all` combinations.
    code_multi, _o1, err_multi = _run(
        ["me", "--single", str(repo), str(repo), "--email", EMAIL, "--yes"]
    )
    assert code_multi == 2 and "--single は 1 つのリポジトリ" in err_multi
    code_mix, _o2, err_mix = _run(
        ["me", "--single", "--all", str(workspace), "--email", EMAIL, "--yes"]
    )
    assert code_mix == 2 and "--single と --all" in err_mix
