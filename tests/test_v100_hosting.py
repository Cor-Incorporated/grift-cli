"""Hosting services other than GitHub (1.0.0a1, ADR-0008 R6).

Measured on public GitLab repositories (2026-12-06): grift counted 620 of one
repository's 773 bot commits as human, and every one of another's 42; it did not read
GitLab merge request references; and the integrator tendency depends on how a project
takes changes in (merge commits 36/159 people, squash 8/121, linear 0/77).

Falsification pairs:

- GitLab access-token bots and service accounts named "...-bot" are bots; private
  noreply addresses and names that merely end in "bot" are people;
- "!123" and "group/project!123" are references, "Wow!1" is not;
- a squash project says the integrator tendency cannot be judged, a merge-commit
  project judges it;
- an email that .mailmap joins to the person's is offered, not counted.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from git_fixture import commit, init_repo, merge_commit
from tep_cli.__main__ import main
from tep_cli.me_cmd import other_emails
from tep_core.coordination import _ISSUE_RE
from tep_core.origin import is_bot_email
from tep_core.workflow import integration_style

EMAIL = "kt@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


@pytest.mark.parametrize(
    ("email", "bot"),
    [
        ("project_123_bot_4ffca233d8298ea1@noreply.gitlab.example", True),
        ("project278964_bot@noreply.gitlab.com", True),
        ("project278964_bot2@noreply.gitlab.com", True),
        ("group_9_bot_ab12@noreply.gitlab.com", True),
        ("gitlab-bot@gitlab.com", True),
        ("fdroid-bot@f-droid.org", True),
        ("someone+gitlab-renovate-bot@gitlab.com", True),
        ("dependabot[bot]@users.noreply.github.com", True),
        ("12-someone@users.noreply.gitlab.com", False),
        ("1+someone@users.noreply.github.com", False),
        ("talbot@example.com", False),
        ("abbot@example.org", False),
    ],
)
def test_bot_emails_across_forges(email: str, bot: bool) -> None:
    assert is_bot_email(email) is bot


@pytest.mark.parametrize(
    ("subject", "linked"),
    [
        ("Fix the parser (see !123)", True),
        ("group/project!45 follow-up", True),
        ("!7 first", True),
        ("fix #12", True),
        ("Wow!1 crash", False),
        ("hello!world", False),
    ],
)
def test_merge_request_references(subject: str, linked: bool) -> None:
    assert bool(_ISSUE_RE.search(subject)) is linked


def _commit_as(repo: Path, *, committer: str, day: str, subject: str, filename: str) -> None:
    (repo / filename).parent.mkdir(parents=True, exist_ok=True)
    (repo / filename).write_text(subject + "\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", filename], check=True)
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Hanako Example",
        "GIT_AUTHOR_EMAIL": EMAIL,
        "GIT_AUTHOR_DATE": f"{day}T12:00:00",
        "GIT_COMMITTER_NAME": "Forge",
        "GIT_COMMITTER_EMAIL": committer,
        "GIT_COMMITTER_DATE": f"{day}T12:00:00",
    }
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", subject], check=True, env=env)


def _squash_project(path: Path, count: int) -> Path:
    repo = init_repo(path)
    for index in range(count):
        _commit_as(
            repo,
            committer="noreply@github.com",
            day=f"2025-{index % 12 + 1:02d}-{index // 12 + 1:02d}",
            subject=f"feat: change {index} (#{index + 1})",
            filename=f"src/{path.name}_{index}.py",
        )
    return repo


def _merge_project(path: Path, merges: int) -> Path:
    repo = init_repo(path)
    for index in range(merges):
        commit(
            repo,
            email=EMAIL,
            date=f"2025-{index % 12 + 1:02d}-{index // 12 + 1:02d}",
            message=f"feat: {index}",
            filename=f"src/{path.name}_{index}.py",
            name="Hanako Example",
        )
        merge_commit(
            repo,
            email=EMAIL,
            date=f"2025-{index % 12 + 1:02d}-{index // 12 + 2:02d}",
            name="Hanako Example",
        )
        subprocess.run(
            ["git", "-C", str(repo), "branch", "-D", "feature"], check=True, capture_output=True
        )
    return repo


def test_integration_style_from_git_facts(tmp_path: Path) -> None:
    assert integration_style(_squash_project(tmp_path / "squash", 6)) == "squash_on_forge"
    assert integration_style(_merge_project(tmp_path / "merges", 3)) == "merge_commits"
    linear = init_repo(tmp_path / "linear")
    commit(linear, email=EMAIL, date="2025-01-01", message="feat: one", filename="a.py")
    assert integration_style(linear) == "linear"


def test_a_squash_project_says_integration_cannot_be_judged(tmp_path: Path) -> None:
    squash = _squash_project(tmp_path / "squash", 24)
    merges = _merge_project(tmp_path / "merges", 22)
    out = tmp_path / "me"
    code, _out, err = _run(
        ["me", str(squash), str(merges), "--yes", "--detail", "--email", EMAIL]
        + ["--format", "both", "--out", str(out)]
    )
    assert code == 0, err
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert [row["integration_style"] for row in person["projects"]] == [
        "squash_on_forge",
        "merge_commits",
    ]
    markdown = (out / "me.md").read_text(encoding="utf-8")
    squash_part = markdown.split("### squash で見られる傾向", 1)[1].split("###", 1)[0]
    assert (
        "- [未判定] 変更の統合: 取り込みが git に残らない進め方（forge で squash して取り込む）"
        in squash_part
    )
    merge_part = markdown.split("### merges で見られる傾向", 1)[1].split("\n## ", 1)[0]
    assert "[複合観測] 変更統合（merge）中心の関与" in merge_part
    assert "プロジェクトをまたいでは判断できません" in markdown


def test_mailmap_aliases_are_offered(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "alpha")
    commit(
        repo,
        email="old@example.com",
        date="2024-01-01",
        message="feat: old",
        filename="a.py",
        name="Old Name",
    )
    commit(
        repo,
        email=EMAIL,
        date="2024-02-01",
        message="feat: new",
        filename="b.py",
        name="Hanako Example",
    )
    (repo / ".mailmap").write_text(
        f"Hanako Example <{EMAIL}> <old@example.com>\n", encoding="utf-8"
    )
    commit(
        repo,
        email=EMAIL,
        date="2024-03-01",
        message="chore: mailmap",
        filename=".mailmap",
        content="",
        name="Hanako Example",
    )
    assert other_emails(repo, [EMAIL]) == [("old@example.com", 1)]


def test_a_person_with_a_bot_like_address_is_counted_in_the_project(tmp_path: Path) -> None:
    """Review LOW: the person's own changes left the project total when their address
    looked like a bot's, so "your changes / all" read 3 / 0."""

    first, second = init_repo(tmp_path / "alpha"), init_repo(tmp_path / "beta")
    for repo in (first, second):
        for index in range(3):
            commit(repo, email="kt.bot@example.com", date=f"2025-0{index + 1}-10", message=f"feat: {repo.name} {index}", filename=f"src/{repo.name}_{index}.py", name="Hanako Example")
    out = tmp_path / "me"
    code, _out, err = _run(
        ["me", str(first), str(second), "--yes", "--email", "kt.bot@example.com"]
        + ["--format", "both", "--out", str(out)]
    )
    assert code == 0, err
    row = json.loads((out / "me.json").read_text(encoding="utf-8"))["projects"][0]
    assert row["person_commits"] == row["project_commits"] == 3


def test_integration_style_ends_on_as_of(tmp_path: Path) -> None:
    """Review LOW: the style looked at the year before HEAD, not before --as-of."""

    repo = init_repo(tmp_path / "late-merges")
    commit(repo, email=EMAIL, date="2024-01-10", message="feat: early", filename="a.py")
    commit(repo, email=EMAIL, date="2024-02-10", message="feat: early 2", filename="b.py")
    for index in range(3):
        commit(repo, email=EMAIL, date=f"2025-0{index + 1}-10", message=f"feat: {index}", filename=f"c{index}.py")
        merge_commit(repo, email=EMAIL, date=f"2025-0{index + 1}-11")
        subprocess.run(["git", "-C", str(repo), "branch", "-D", "feature"], check=True, capture_output=True)
    assert integration_style(repo) == "merge_commits"
    assert integration_style(repo, until="2024-12-31") == "linear"
