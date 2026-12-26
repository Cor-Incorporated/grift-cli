"""The person across repositories (横軸) and within each project (縦軸) — ADR-0006.

Falsification pairs:

- `grift me A B` writes a person-v1 document whose counts equal the per-project
  reports, and the project-wide counts never carry another person's name or email;
- `grift verify` recomputes person-v1 from the repositories: VERIFIED as written,
  MISMATCH when a recorded count is edited, CANNOT_VERIFY under another definition;
- each cross-project hypothesis appears at its threshold and not just below it.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from git_fixture import commit, init_repo
from tep_cli.__main__ import main
from tep_core.person import CROSS_HYPOTHESES, cross_hypotheses, cross_repo

EMAIL = "kt@example.com"
OTHER = "someone.else@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _project(path: Path, *, mine: int, theirs: int, start_day: int = 1) -> Path:
    repo = init_repo(path)
    for index in range(mine):
        name = f"tests/test_{index}.py" if index % 3 == 0 else f"src/mod_{index}.py"
        commit(
            repo,
            email=EMAIL,
            date=f"2025-02-{(start_day + index) % 27 + 1:02d}",
            message=f"feat: {index}",
            filename=name,
            name="Hanako Example",
        )
    for index in range(theirs):
        commit(
            repo,
            email=OTHER,
            date=f"2025-03-{index % 27 + 1:02d}",
            message=f"docs: {index}",
            filename=f"docs/page_{index}.md",
            name="Someone Else",
        )
    return repo


@pytest.fixture()
def projects(tmp_path: Path) -> tuple[Path, Path]:
    return _project(tmp_path / "alpha", mine=24, theirs=5), _project(
        tmp_path / "beta", mine=12, theirs=3, start_day=5
    )


def _me(projects: tuple[Path, Path], out: Path, identity: Path) -> None:
    code, _out, err = _run(
        [
            "me",
            *map(str, projects),
            "--yes",
            "--detail",
            "--email",
            EMAIL,
            "--save-identity",
            str(identity),
        ]
        + ["--format", "both", "--out", str(out), "--as-of", "2025-04-01"]
    )
    assert code == 0, err


def test_person_document_matches_the_project_reports(
    projects: tuple[Path, Path], tmp_path: Path
) -> None:
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    _me(projects, out, identity)
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert person["schema_version"] == "person-v1"
    assert [row["project"] for row in person["projects"]] == ["alpha", "beta"]
    for row in person["projects"]:
        report = json.loads((out / "repos" / f"{row['project']}.json").read_text(encoding="utf-8"))
        assert row["person_commits"] == report["activity"]["tenant_commits"]["value"]
    assert [row["person_commits"] for row in person["projects"]] == [24, 12]
    assert [row["project_commits"] for row in person["projects"]] == [29, 15]
    assert person["cross_repo"]["person_commits"] == 36
    text = "\n".join(path.read_text(encoding="utf-8") for path in out.rglob("*") if path.is_file())
    assert OTHER not in text and "Someone Else" not in text and EMAIL not in text
    markdown = (out / "me.md").read_text(encoding="utf-8")
    assert markdown.startswith("# `hanako-example` の詳細記録（2 つのプロジェクト）")
    assert "## プロジェクトをまたいだ記録（横軸）" in markdown
    assert "| alpha | py | 24 / 29 |" in markdown


def test_verify_recomputes_the_person_document(projects: tuple[Path, Path], tmp_path: Path) -> None:
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    _me(projects, out, identity)
    argv = ["verify", str(out), "--identity", str(identity), "--repos", *map(str, projects)]
    code, stdout, _err = _run(argv)
    assert code == 0 and stdout.startswith("VERIFIED"), stdout

    document = json.loads((out / "me.json").read_text(encoding="utf-8"))
    document["projects"][0]["person_commits"] += 1
    (out / "me.json").write_text(json.dumps(document), encoding="utf-8")
    code, stdout, _err = _run(argv)
    assert code == 1 and "projects[0].person_commits" in stdout, stdout

    document["projects"][0]["person_commits"] -= 1
    document["provenance"]["definition_version"] = "tep-v0.0.0-1970-01-01"
    (out / "me.json").write_text(json.dumps(document), encoding="utf-8")
    code, stdout, _err = _run(argv)
    assert code == 2 and stdout.startswith("CANNOT_VERIFY"), stdout


def test_verify_needs_every_repository(projects: tuple[Path, Path], tmp_path: Path) -> None:
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    _me(projects, out, identity)
    code, _out, err = _run(
        ["verify", str(out), "--identity", str(identity), "--repos", str(projects[0])]
    )
    assert code == 2 and "alpha, beta" in err


def test_verify_says_how_to_get_me_json_when_only_markdown_was_written(
    projects: tuple[Path, Path], tmp_path: Path
) -> None:
    """`grift me --out DIR` writes me.json only with --format both.

    A receiver handed a folder holding me.md alone used to get "collection manifest
    is missing", which names nothing they can act on.
    """
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    code, _out, err = _run(
        ["me", *map(str, projects), "--yes", "--email", EMAIL, "--save-identity", str(identity)]
        + ["--out", str(out), "--as-of", "2025-04-01"]
    )
    assert code == 0, err
    assert (out / "me.md").is_file() and not (out / "me.json").exists()
    code, stdout, err = _run(
        ["verify", str(out), "--identity", str(identity), "--repos", *map(str, projects)]
    )
    assert code == 2, (stdout, err)
    assert "me.json" in err and "--format both" in err, err


def _row(
    project: str, production: int, tested: int | None, first: str, last: str, months: int = 1
) -> dict:
    return {
        "project": project,
        "person_commits": production,
        "production_commits": production,
        "production_with_tests": tested,
        "first_date": first,
        "last_date": last,
        "active_months": months,
        "main_language": "py",
    }


@pytest.mark.parametrize(("projects_with_code", "shown"), [(4, True), (3, False)])
def test_many_projects_needs_four(projects_with_code: int, shown: bool) -> None:
    rows = [
        _row(f"p{index}", 5, 0, "2025-01-01", "2025-01-02") for index in range(projects_with_code)
    ]
    rows.append(_row("docs-only", 0, None, "2025-01-01", "2025-01-02"))
    assert ("many_projects" in cross_hypotheses(cross_repo(rows))) is shown


def test_tests_across_projects_edges() -> None:
    at = [
        _row("a", 10, 3, "2025-01-01", "2025-01-02"),
        _row("b", 10, 3, "2025-01-01", "2025-01-02"),
    ]
    below = [
        _row("a", 10, 3, "2025-01-01", "2025-01-02"),
        _row("b", 10, 2, "2025-01-01", "2025-01-02"),
    ]
    small = [
        _row("a", 9, 9, "2025-01-01", "2025-01-02"),
        _row("b", 10, 10, "2025-01-01", "2025-01-02"),
    ]
    assert "tests_across_projects" in cross_hypotheses(cross_repo(at))
    assert "tests_across_projects" not in cross_hypotheses(cross_repo(below))
    assert cross_repo(small)["pooled_production_with_tests"] is None


@pytest.mark.parametrize(
    ("first", "last", "months", "shown"),
    [
        ("2024-01-01", "2024-12-31", 6, True),
        ("2024-01-01", "2024-12-30", 6, False),
        ("2024-01-01", "2024-12-31", 5, False),
    ],
)
def test_long_tenure_needs_a_year_and_six_active_months(
    first: str, last: str, months: int, shown: bool
) -> None:
    rows = [_row("a", 5, 0, first, last, months)]
    assert ("long_tenure" in cross_hypotheses(cross_repo(rows))) is shown


def test_cross_wording_passes_the_template_vocabulary_gates() -> None:
    import sys

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    sys.path.insert(0, str(root / "tests"))
    from check_forbidden_vocab import violations
    from test_gloss_gates import NORMATIVE
    from test_v090_trait_tables import COMPARISON_WORDS, TYPE_WORDS

    from tep_core import person

    texts = [
        *person.CROSS_HYPOTHESES.values(),
        *person.CROSS_QUESTIONS.values(),
        *person.CROSS_THRESHOLDS.values(),
    ]
    offenders = []
    for text in texts:
        offenders += [(text, hit) for hit in violations(text)]
        offenders += [(text, word) for word in NORMATIVE if word in text]
        offenders += [(text, word) for word in COMPARISON_WORDS + TYPE_WORDS if word in text]
    assert not offenders, offenders
    assert set(CROSS_HYPOTHESES) == set(person.CROSS_THRESHOLDS) == set(person.CROSS_QUESTIONS)
