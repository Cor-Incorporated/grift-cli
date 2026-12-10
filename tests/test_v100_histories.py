"""One history is counted once (1.0.0a1, ADR-0008 R2).

A repository and its clone turned 6 commits into 12, and a developer's work folder
held 1,728 checkouts of only 248 histories (2026-12-06), so counting every checkout
would count the same work many times.

Falsification pairs: treating every checkout as its own project makes these tests
fail; the checkout kept is the one holding the most of the person's commits.
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from git_fixture import commit, init_repo
from tep_cli.__main__ import main
from tep_core.checkouts import group_by_history

EMAIL = "kt@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _project(path: Path, count: int, *, prefix: str = "mod") -> Path:
    repo = init_repo(path)
    _add(repo, count, prefix=prefix)
    return repo


def _add(repo: Path, count: int, *, prefix: str, start: int = 1) -> None:
    for index in range(count):
        commit(
            repo,
            email=EMAIL,
            date=f"2025-{start + index:02d}-10",
            message=f"feat: {prefix} {index}",
            filename=f"src/{prefix}_{index}.py",
            name="Hanako Example",
        )


def _clone(source: Path, target: Path) -> Path:
    subprocess.run(["git", "clone", "-q", str(source), str(target)], check=True)
    return target


def test_checkouts_that_share_a_root_are_one_history(tmp_path: Path) -> None:
    alpha = _project(tmp_path / "alpha", 2)
    clone = _clone(alpha, tmp_path / "alpha-clone")
    beta = _project(tmp_path / "beta", 1, prefix="other")
    empty = init_repo(tmp_path / "empty")
    assert group_by_history([alpha, beta, clone, empty]) == [[0, 2], [1], [3]]


def test_a_repository_and_its_clone_count_once(tmp_path: Path) -> None:
    alpha = _project(tmp_path / "alpha", 6)
    clone = _clone(alpha, tmp_path / "alpha-clone")
    beta = _project(tmp_path / "beta", 3, prefix="other")
    out = tmp_path / "me"
    code, _out, err = _run(
        ["me", str(alpha), str(clone), str(beta), "--yes", "--email", EMAIL]
        + ["--format", "both", "--out", str(out)]
    )
    assert code == 0, err
    assert "alpha と alpha-clone は根元の変更が同じ履歴" in err
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert [row["project"] for row in person["projects"]] == ["alpha", "beta"]
    assert person["cross_repo"]["person_commits"] == 9


def test_the_checkout_with_more_of_the_persons_commits_is_kept(tmp_path: Path) -> None:
    alpha = _project(tmp_path / "alpha", 3)
    clone = _clone(alpha, tmp_path / "alpha-clone")
    _add(clone, 2, prefix="extra", start=6)
    beta = _project(tmp_path / "beta", 3, prefix="other")
    out = tmp_path / "me"
    code, _out, err = _run(
        ["me", str(alpha), str(clone), str(beta), "--yes", "--email", EMAIL]
        + ["--format", "both", "--out", str(out)]
    )
    assert code == 0, err
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert [row["project"] for row in person["projects"]] == ["alpha-clone", "beta"]
    assert person["projects"][0]["person_commits"] == 5
