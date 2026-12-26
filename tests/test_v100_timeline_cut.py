"""The timeline behind the tendencies is cut where the report is cut (1.0.0a1).

Up to 1.0.0a1 candidates the timeline read the whole history of HEAD, so with
`--as-of` or `--rev` the table and the tendencies counted different commits.

Falsification pairs: dropping the `--as-of` cut or the `--rev` start in
`tep_core.timeline` makes these tests fail; a value that is not a commit is refused.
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
from tep_core.gitutil import GitError
from tep_core.timeline import records_by_email, resolve_revision

EMAIL = "kt@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _months(first_year: int, count: int) -> list[str]:
    return [f"{first_year + index // 12}-{index % 12 + 1:02d}" for index in range(count)]


def _project(path: Path, months: list[str]) -> Path:
    repo = init_repo(path)
    for index, month in enumerate(months):
        commit(
            repo,
            email=EMAIL,
            date=f"{month}-15",
            message=f"feat: {index}",
            filename=f"src/{path.name}_{index}.py",  # distinct histories per repository
            name="Hanako Example",
        )
    return repo


def _me(repos: list[Path], out: Path, *extra: str) -> None:
    code, _out, err = _run(
        ["me", *map(str, repos), "--yes", "--email", EMAIL, "--format", "both", "--out", str(out)]
        + list(extra)
    )
    assert code == 0, err


def test_as_of_cuts_the_timeline_like_the_report(tmp_path: Path) -> None:
    first = _project(tmp_path / "alpha", _months(2024, 18))  # 2024-01 .. 2025-06
    second = _project(tmp_path / "beta", _months(2024, 6))
    out = tmp_path / "me"
    _me([first, second], out, "--as-of", "2024-12-31")
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    alpha = person["projects"][0]
    assert alpha["timeline"]["commits"] == 12, alpha["timeline"]
    assert alpha["last_date"] == "2024-12-15"
    assert alpha["person_commits"] == 12


def test_rev_cuts_the_timeline_like_the_report(tmp_path: Path) -> None:
    repo = _project(tmp_path / "alpha", _months(2024, 18))
    rev = subprocess.run(  # the 2024-12 commit
        ["git", "-C", str(repo), "rev-list", "--skip=6", "-1", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    out = tmp_path / "me"
    _me([repo], out, "--rev", rev)
    markdown = (out / "me.md").read_text(encoding="utf-8")
    row = next(line for line in markdown.splitlines() if line.startswith("| alpha |"))
    assert "2024-01〜2024-12" in markdown
    assert "24-01..24-12" in row, row


def test_the_timeline_reads_only_the_given_revision(tmp_path: Path) -> None:
    repo = _project(tmp_path / "alpha", _months(2024, 3))
    rev = resolve_revision(repo, "HEAD~1")
    rows = records_by_email(repo, rev)[EMAIL]
    assert [row["day"] for row in rows] == ["2024-01-15", "2024-02-15"]
    assert len(records_by_email(repo, until="2024-01-31")[EMAIL]) == 1
    assert len(records_by_email(repo, since="2024-02-01")[EMAIL]) == 2


def test_a_value_that_is_not_a_commit_is_refused(tmp_path: Path) -> None:
    repo = _project(tmp_path / "alpha", _months(2024, 1))
    with pytest.raises(GitError):
        resolve_revision(repo, "--output=/tmp/grift-should-not-exist")


def test_a_revision_cannot_become_a_git_option(tmp_path: Path) -> None:
    """Review M1: --rev reached `git rev-list` unchecked and wrote the --output file."""

    repo = _project(tmp_path / "alpha", _months(2024, 2))
    target = tmp_path / "should-not-exist"
    code, _out, _err = _run(
        ["me", str(repo), f"--rev=--output={target}", "--yes", "--email", EMAIL]
        + ["--format", "md", "--out", str(tmp_path / "me")]
    )
    assert code == 2
    assert not target.exists()
