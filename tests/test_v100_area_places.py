"""A test file is a test, not also server-side code (1.0.0a1, found while writing the
README example on 2026-12-07).

The timeline gave every file all the places its path matched, so `tests/test_x.py`
was both a test and server-side code. A person who wrote features in one commit and
their tests in the next was told "サーバー側の処理を、テストと一緒に変えてきた傾向が
見られます", while the table beside it said 0 of their production changes came with
tests, and the work areas of the same 1 枚 counted fewer server-side changes.

Falsification pairs:

- features and tests in separate commits: no "<area> with tests" tendency, and the
  server-side count is the feature commits only;
- features and tests in the same commit: the tendency appears;
- the table's server-side count is the actor report's work-area count.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from git_fixture import commit, git, init_repo
from tep_cli.__main__ import main
from tep_core.patterns import evaluate
from tep_core.timeline import records_by_email, summarize

EMAIL = "hanako@example.com"
NAME = "Hanako Example"
COUNT = 24


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _day(index: int, day: int) -> str:
    return f"{2024 + index // 12}-{index % 12 + 1:02d}-{day:02d}"


def _apart(path: Path) -> Path:
    """Each feature in one commit, its test in the next."""

    repo = init_repo(path)
    for index in range(COUNT):
        commit(
            repo,
            email=EMAIL,
            date=_day(index, 5),
            message=f"feat: feature {index}",
            filename=f"src/app/feature_{index}.py",
            name=NAME,
        )
        commit(
            repo,
            email=EMAIL,
            date=_day(index, 6),
            message=f"test: cover feature {index}",
            filename=f"tests/test_feature_{index}.py",
            name=NAME,
        )
    return repo


def _together(path: Path) -> Path:
    """Each feature and its test in one commit."""

    repo = init_repo(path)
    for index in range(COUNT):
        test = repo / f"tests/test_feature_{index}.py"
        test.parent.mkdir(parents=True, exist_ok=True)
        test.write_text(f"def test_{index}(): pass\n", encoding="utf-8")
        git(repo, "add", str(test.relative_to(repo)))
        commit(
            repo,
            email=EMAIL,
            date=_day(index, 5),
            message=f"feat: feature {index}",
            filename=f"src/app/feature_{index}.py",
            name=NAME,
        )
    return repo


def _summary(repo: Path) -> dict:
    return summarize(records_by_email(repo)[EMAIL])


def test_tests_in_their_own_commits_are_not_server_side_changes(tmp_path: Path) -> None:
    summary = _summary(_apart(tmp_path / "apart"))
    assert summary["area_commits"].get("backend") == COUNT, summary["area_commits"]
    assert summary["area_commits"].get("test") == COUNT, summary["area_commits"]
    assert not summary["area_with_tests"].get("backend"), summary["area_with_tests"]
    assert "area_with_tests" not in {item["key"] for item in evaluate(summary)}


def test_tests_in_the_same_commit_make_the_tendency(tmp_path: Path) -> None:
    summary = _summary(_together(tmp_path / "together"))
    assert summary["area_commits"].get("backend") == COUNT, summary["area_commits"]
    assert summary["area_with_tests"].get("backend") == COUNT, summary["area_with_tests"]
    assert "area_with_tests" in {item["key"] for item in evaluate(summary)}


def test_the_table_counts_the_same_server_side_changes_as_the_work_areas(
    tmp_path: Path,
) -> None:
    repo = _apart(tmp_path / "apart")
    out = tmp_path / "me"
    code, _out, err = _run(
        ["me", str(repo), "--yes", "--detail", "--email", EMAIL, "--format", "both", "--out", str(out)]
    )
    assert code == 0, err
    markdown = (out / "me.md").read_text(encoding="utf-8")
    row = next(line for line in markdown.splitlines() if line.startswith("| apart |"))
    assert f"サーバー側の処理 {COUNT} / {COUNT}" in row, row
    assert "サーバー側の処理を、テストと一緒に" not in markdown
    assert (
        f"いちばん多いのはサーバー側の処理で、自分の変更 {2 * COUNT} 件のうち {COUNT} 件"
        in markdown
    )
    report = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert report["schema_version"].startswith("report-v2"), report["schema_version"]


def test_a_test_file_the_test_flag_counts_is_never_another_place(tmp_path: Path) -> None:
    """Review LOW (2026-12-07): `.tests/helpers.py` is a test to the "test" flag but
    server-side code to the place rules, so a commit changing only that file still
    counted as "server-side code with tests"."""

    repo = init_repo(tmp_path / "dot-tests")
    for index in range(COUNT):
        commit(repo, email=EMAIL, date=_day(index, 5), message=f"test: helper {index}",
               filename=f".tests/helper_{index}.py", name=NAME)
    summary = _summary(repo)
    assert not summary["area_commits"].get("backend"), summary["area_commits"]
    assert summary["area_commits"].get("test") == COUNT, summary["area_commits"]
    assert not summary["area_with_tests"].get("backend"), summary["area_with_tests"]
