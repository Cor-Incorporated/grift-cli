"""`grift me --all DIR`: every local checkout with the person's commits (1.0.0a1,
ADR-0008 R1/R7).

Falsification pairs:

- checkouts without the person's commits, dependency folders and excluded paths are
  not read, and a clone of a found history is counted once;
- `--hide-names` keeps folder names out of every output, and the receiver can still
  recompute the record with grift verify;
- the scope is recorded as declared (how the projects were chosen).
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from git_fixture import commit, init_repo
from tep_cli.__main__ import main
from tep_core.checkouts import find_checkouts

EMAIL = "kt@example.com"
OTHER = "someone.else@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _project(path: Path, count: int, *, email: str = EMAIL) -> Path:
    repo = init_repo(path)
    for index in range(count):
        commit(
            repo,
            email=email,
            date=f"2025-{index + 1:02d}-10",
            message=f"feat: {path.name} {index}",
            filename=f"src/{path.name}_{index}.py",
            name="Hanako Example" if email == EMAIL else "Someone Else",
        )
    return repo


@pytest.fixture()
def workspace(tmp_path: Path) -> Path:
    root = tmp_path / "work"
    alpha = _project(root / "alpha", 3)
    remote = "https://example.com/client-co/alpha.git"  # never contacted
    subprocess.run(["git", "-C", str(alpha), "remote", "add", "origin", remote], check=True)
    subprocess.run(
        ["git", "clone", "-q", str(alpha), str(root / "backups" / "alpha-copy")], check=True
    )
    _project(root / "beta", 2)
    _project(root / "gamma", 4, email=OTHER)
    _project(root / "web" / "node_modules" / "delta", 2)
    return root


def test_find_checkouts_skips_dependency_folders_and_excluded_paths(workspace: Path) -> None:
    names = [path.name for path in find_checkouts([workspace])]
    assert names == ["alpha", "alpha-copy", "beta", "gamma"]
    names = [path.name for path in find_checkouts([workspace], [workspace / "beta"])]
    assert names == ["alpha", "alpha-copy", "gamma"]


def test_all_reads_the_persons_histories_once(workspace: Path, tmp_path: Path) -> None:
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    code, _out, err = _run(
        ["me", "--all", str(workspace), "--yes", "--email", EMAIL]
        + ["--save-identity", str(identity), "--format", "both", "--out", str(out)]
    )
    assert code == 0, err
    assert "4 個の git の作業木を見つけました" in err
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert [row["project"] for row in person["projects"]] == ["alpha", "beta"]
    assert person["cross_repo"]["person_commits"] == 5
    assert person["scope"] == {
        "mode": "all",
        "checkouts_found": 4,
        "projects_counted": 2,
        "names_hidden": False,
    }
    code, stdout, _err = _run(
        ["verify", str(out), "--identity", str(identity)]
        + ["--repos", str(workspace / "alpha"), str(workspace / "beta")]
    )
    assert code == 0 and stdout.startswith("VERIFIED"), stdout


def test_hidden_names_never_reach_the_output(workspace: Path, tmp_path: Path) -> None:
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    code, _out, err = _run(
        ["me", "--all", str(workspace), "--hide-names", "--detail", "--yes", "--email", EMAIL]
        + ["--save-identity", str(identity), "--format", "both", "--out", str(out)]
    )
    assert code == 0, err
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert [row["project"] for row in person["projects"]] == ["project-1", "project-2"]
    written = "\n".join(
        path.read_text(encoding="utf-8") for path in out.rglob("*") if path.is_file()
    )
    assert "alpha" not in written and "beta" not in written and "client-co" not in written
    assert not (out / "repos").exists()  # each report-v2 names its repository and remote
    code, stdout, _err = _run(
        ["verify", str(out), "--identity", str(identity)]
        + ["--repos", str(workspace / "alpha"), str(workspace / "beta")]
    )
    assert code == 0 and stdout.startswith("VERIFIED"), stdout


def test_exclude_and_mixing_are_explained(workspace: Path, tmp_path: Path) -> None:
    code, _out, err = _run(["me", str(workspace / "alpha"), "--all", str(workspace), "--yes"])
    assert code == 2 and "--all と REPO" in err
    code, _out, err = _run(["me", "--exclude", str(workspace), "--yes"])
    assert code == 2 and "--exclude は --all" in err
    code, _out, err = _run(["me", "--all", str(tmp_path / "nothing-here"), "--yes"])
    assert code == 2 and "見つかりません" in err


def test_hidden_names_with_a_revision_verify(tmp_path: Path) -> None:
    """Review H1: one project with --hide-names writes person-v1; verify must reuse --rev."""

    repo = _project(tmp_path / "alpha", 5)
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    code, _out, err = _run(
        ["me", str(repo), "--rev", "HEAD~2", "--hide-names", "--yes", "--email", EMAIL]
        + ["--save-identity", str(identity), "--format", "both", "--out", str(out)]
    )
    assert code == 0, err
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert person["projects"][0]["person_commits"] == 3
    code, stdout, _err = _run(["verify", str(out), "--identity", str(identity), "--repos", str(repo)])
    assert code == 0 and stdout.startswith("VERIFIED"), stdout


def test_all_skips_a_checkout_git_cannot_read(workspace: Path, tmp_path: Path) -> None:
    """Review H2: one empty checkout under the folder stopped the whole run."""

    init_repo(workspace / "fresh")  # no commits yet
    code, _out, err = _run(
        ["me", "--all", str(workspace), "--yes", "--email", EMAIL]
        + ["--format", "md", "--out", str(tmp_path / "me")]
    )
    assert code == 0, err
    assert "読めない作業木（変更が無い・壊れている）が 1 個" in err
