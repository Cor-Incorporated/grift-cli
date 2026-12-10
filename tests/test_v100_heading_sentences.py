"""The headings of the person-facing summary are sentences, not "語: 値" (after 1.0.0a1).

Falsification pairs:

- a tendency, a trait hypothesis and a cross-project hypothesis read "根拠は、…です。
  確からしさは、…です。目安は、…ときです。" and the question label is 「確認したいこと:」;
  the old labels cannot come back unnoticed;
- the sample output in both READMEs is a line of the real format, built from the same
  threshold text and question the code prints (one fact in two places);
- the sentences for "not observed" and the usage terms read as sentences too.
"""

from __future__ import annotations

import copy
import io
import json
import re
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
from git_fixture import commit, init_repo

from tep_cli.__main__ import main
from tep_core import patterns, person, self_view, trait_hypotheses as hyp, trait_tables
from tep_core.patterns import evaluate
from tep_core.usage_terms import usage_terms_lines, usage_terms_payload

ROOT = Path(__file__).resolve().parents[1]
OLD_LABELS = ("根拠:", "確からしさ:", "目安:", "確かめる問い:", "（理由:")
TENDENCY = re.compile(
    r"^- .+。（根拠は、.+(です|ます)。.*確からしさは、(弱い|中くらい)です。目安は、.+ときです。）$"
)
QUESTION = "  - 確認したいこと: "


def _summary() -> dict:
    """A timeline summary that shows all five tendencies."""

    return {
        "commits": 100,
        "first_day": "2024-01-05",
        "last_day": "2025-11-19",
        "active_months": 20,
        "span_months": 23,
        "production_commits": 60,
        "densest_30d_production": 40,
        "docs_only_commits": 35,
        "docs_months": 6,
        "area_commits": {"backend": 60},
        "area_with_tests": {"backend": 40},
        "merge_commits": 50,
    }


def _tendency_lines() -> list[str]:
    found = evaluate(_summary())
    assert {item["key"] for item in found} == set(patterns.PATTERNS)
    return patterns.pattern_lines(found, "### x")


def _obs(value: float, **extra: object) -> dict:
    return {"kind": "observed", "value": value, **extra}


def _hypothesis_report() -> dict:
    return {
        "schema_version": "report-v2",
        "verification_profile": {
            "kind": "observed",
            "test_touch_share": _obs(0.5, sample_size=120, test_touch=60),
            "fix_with_test_pairing": {"kind": "observed", "population": 30, "with_test": 24},
        },
        "surface_profile": {
            "kind": "observed",
            "population": 120,
            "surface_commit_share": {
                "sample_size": 120,
                "values": {"backend": 0.8, "frontend": 0.1},
            },
        },
        "change_rhythm": {
            "kind": "observed",
            "burst_share_le_2d": _obs(0.85, sample_size=60),
            "long_gap_share_ge_30d": _obs(0.01, sample_size=60),
        },
        "role_profile": {
            "dimensions": {
                "work_type": {
                    "modify": _obs(0.8, denominator=100, numerator=80),
                    "create": _obs(0.2, denominator=100, numerator=20),
                }
            }
        },
        "coordination_profile": {"git": {"merge_commit_share": {"count": 40, "sample_size": 120}}},
    }


def _bullets(lines: list[str]) -> list[tuple[str, str]]:
    """(tendency line, the line under it) for every item."""

    return [(line, lines[i + 1]) for i, line in enumerate(lines) if line.startswith("- ")]


def _assert_item_sentences(pairs: list[tuple[str, str]]) -> None:
    assert pairs
    for bullet, question in pairs:
        assert TENDENCY.match(bullet), bullet
        assert question.startswith(QUESTION), question
        assert not any(label in bullet + question for label in OLD_LABELS), (bullet, question)


def test_a_tendency_reads_as_sentences_and_asks_what_to_confirm() -> None:
    lines = [line for line in _tendency_lines() if line.startswith(("- ", "  - "))]
    _assert_item_sentences([(a, b) for a, b in zip(lines[::2], lines[1::2], strict=True)])
    assert len(lines) == 2 * len(patterns.PATTERNS)


def test_a_trait_hypothesis_reads_as_sentences_and_asks_what_to_confirm() -> None:
    lines = hyp.hypothesis_lines(_hypothesis_report())
    pairs = _bullets([line for line in lines if line.startswith(("- ", "  - "))])
    keys = {hyp.HYPOTHESES[key].format(area="サーバー側の処理") for key in hyp.HYPOTHESES}
    assert len(pairs) >= 5 and all(any(b.startswith(f"- {k}") for k in keys) for b, _ in pairs)
    _assert_item_sentences(pairs)


def test_a_cross_project_hypothesis_reads_as_sentences() -> None:
    rows = [
        {
            "project": name,
            "production_commits": 30,
            "first_date": "2024-01-01",
            "last_date": "2025-03-01",
            "active_months": 8,
            "person_commits": 40,
        }
        for name in ("a", "b", "c", "d")
    ]
    data = {
        "cross_hypotheses": list(person.CROSS_HYPOTHESES),
        "cross_repo": {
            "projects_with_production_changes": 4,
            "pooled_production_commits": 120,
            "pooled_production_with_tests": 60,
            "sustained_projects": ["a"],
        },
        "projects": rows,
    }
    lines = person._cross_hypothesis_lines(data)
    _assert_item_sentences(_bullets([line for line in lines if line.startswith(("- ", "  - "))]))


@pytest.mark.parametrize(
    "text",
    [
        *patterns.thresholds_text().values(),
        *hyp.THRESHOLDS.values(),
        *person.CROSS_THRESHOLDS.values(),
    ],
)
def test_every_threshold_closes_with_a_time_clause_the_sentence_continues(text: str) -> None:
    assert text.endswith("とき"), text


@pytest.mark.parametrize("doc", ["README.md", "README.en.md"])
def test_the_sample_in_the_readme_is_a_line_of_the_real_format(doc: str) -> None:
    lines = (ROOT / doc).read_text(encoding="utf-8").splitlines()
    bullet = next(
        line for line in lines if "（根拠は、" in line and line.startswith("- 間を空けずに")
    )
    asked = lines[lines.index(bullet) + 1]
    assert TENDENCY.match(bullet), bullet
    assert patterns.thresholds_text()["steady_maintenance"] + "です。）" in bullet
    recorded = "2024-01〜2025-11 の 23 か月のうち 23 か月（100%）で変更、変更 58 件"
    assert f"（根拠は、{patterns.evidence_sentence('steady_maintenance', recorded)}" in bullet
    assert asked == QUESTION + patterns.QUESTIONS["steady_maintenance"]


@pytest.mark.parametrize("doc", ["README.md", "README.en.md", "docs/trait-profile.md"])
def test_the_old_question_label_is_gone_from_the_user_facing_docs(doc: str) -> None:
    assert "確かめる問い" not in (ROOT / doc).read_text(encoding="utf-8")


def test_not_observed_sentences_give_the_reason_as_a_sentence() -> None:
    for key, text in trait_tables.SENTENCES.items():
        if "{reason}" in text and key.endswith("_not_observed"):
            assert "理由は、{reason}です。" in text, key
    for reason, text in trait_tables.PLAIN_REASONS.items():
        assert text.endswith("ため"), (reason, text)
    assert "{reason}" in trait_tables.PLAIN_REASON_FALLBACK


def test_the_self_use_lines_and_the_scope_lines_are_sentences() -> None:
    for line in (
        self_view.USE_REVIEW,
        self_view.USE_CAREER,
        self_view.USE_INTERVIEW,
        self_view.USE_SHARE,
        self_view.CAREER_DRAFT,
        trait_tables.SECTION_TEXTS["record_scope"],
        trait_tables.SECTION_TEXTS["record_scope_paths"],
        trait_tables.SECTION_TEXTS["rhythm_period"],
    ):
        assert not re.match(r"^- [^。]{1,40}[:：] ", line), line


def test_a_period_in_parentheses_is_a_sentence_too() -> None:
    window = {"input_coverage": {"event_window": {"start": "2025-01-01", "end": "2025-11-19"}}}
    assert self_view._period(window) == "（記録の期間は 2025-01-01〜2025-11-19 です）"
    assert self_view._period({}) == ""


@pytest.mark.parametrize("level", ["minimal", "standard", "full"])
def test_the_usage_terms_are_sentences(level: str) -> None:
    lines = usage_terms_lines({"usage_terms": usage_terms_payload(level)})
    text = "\n".join(lines)
    assert f"- 開示レベルは {level} です。" in text
    assert ("出していない観測は、ありません。" in text) == (level == "full")
    assert "- 使ってよい使い方は、" in text and "です。" in text
    assert "- 使ってはいけない使い方は、" in text
    assert "（利用規範 2 条）、" in text and "です（docs/norms.md）。" in text
    assert not any(label in text for label in ("使ってよい使い方:", "使ってはいけない使い方（"))


def test_the_section_title_matches_the_question_label() -> None:
    assert trait_tables.HEADINGS["questions"] == "## 面談で確認したいこと"
    assert trait_tables.HEADINGS["align_questions"] == "## 面談で確認したい点"
    for doc in (
        "README.md",
        "README.en.md",
        "docs/usage.md",
        "docs/trait-profile.md",
        "docs/en/trait-profile.md",
    ):
        text = (ROOT / doc).read_text(encoding="utf-8")
        assert "面談で確かめたいこと" not in text, doc


# What 1.0.0a1 recorded for `_summary()`. person-v1 stores these strings and `grift verify`
# compares person-v1 as text, so they must not change: the Markdown closes them
# (`evidence_sentence`) and the record stays as it was.
RECORDED_EVIDENCE = {
    "area_with_tests": "本人の変更 100 件のうちサーバー側の処理が 60 件（60%）、そのうちテストも変えたものが 40 件（67%）",
    "docs_steward": "本人の変更 100 件のうち文書だけの変更が 35 件（35%）、文書を直した月が 6 か月",
    "sprint": "本番の変更 60 件のうち 40 件（67%）が、いちばん密な 30 日に集まっている",
    "steady_maintenance": "2024-01〜2025-11 の 23 か月のうち 20 か月（87%）で変更、変更 100 件",
    "integrator": "本人の commit 150 件のうち取り込み（merge）が 50 件（33%）",
}


# What the Markdown says for each of them (the recorded string, closed as a sentence).
CLOSED_EVIDENCE = {
    "area_with_tests": "本人の変更 100 件のうちサーバー側の処理が 60 件（60%）、そのうちテストも変えたものが 40 件（67%）です。",
    "docs_steward": "本人の変更 100 件のうち文書だけの変更が 35 件（35%）、文書を直した月が 6 か月です。",
    "sprint": "本番の変更 60 件のうち 40 件（67%）が、いちばん密な 30 日に集まっています。",
    "steady_maintenance": "2024-01〜2025-11 の 23 か月のうち 20 か月（87%）で変更があり、変更は 100 件です。",
    "integrator": "本人の commit 150 件のうち取り込み（merge）が 50 件（33%）です。",
}


def test_the_recorded_evidence_is_what_1_0_0a1_wrote() -> None:
    assert {item["key"]: item["evidence"] for item in evaluate(_summary())} == RECORDED_EVIDENCE


def test_the_markdown_closes_the_recorded_evidence_without_changing_it() -> None:
    found = evaluate(_summary())
    before = copy.deepcopy(found)
    text = "\n".join(patterns.pattern_lines(found, "### x"))
    assert found == before
    for key, recorded in RECORDED_EVIDENCE.items():
        assert patterns.evidence_sentence(key, recorded) == CLOSED_EVIDENCE[key]
        assert f"根拠は、{CLOSED_EVIDENCE[key]}" in text, key
    assert "です。です。" not in text and "ます。です。" not in text


# The names of the five production areas are part of the recorded evidence of area_with_tests.
RECORDED_AREA_NAMES = {
    "frontend": "画面",
    "backend": "サーバー側の処理",
    "data": "データベースの定義",
    "platform": "実行環境の設定",
    "observability": "監視とログ",
}


def test_the_area_names_in_the_recorded_evidence_are_what_1_0_0a1_wrote() -> None:
    assert set(RECORDED_AREA_NAMES) == set(patterns.PRODUCTION_AREAS)
    for area, name in RECORDED_AREA_NAMES.items():
        assert trait_tables.PLACE_NAMES[area] == name, area
        summary = {**_summary(), "area_commits": {area: 60}, "area_with_tests": {area: 40}}
        item = next(i for i in evaluate(summary) if i["key"] == "area_with_tests")
        assert item["evidence"] == (
            f"本人の変更 100 件のうち{name}が 60 件（60%）、そのうちテストも変えたものが 40 件（67%）"
        ), area


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _steady_repo(path: Path) -> Path:
    repo = init_repo(path)
    for month in range(14):
        year, number = 2024 + month // 12, month % 12 + 1
        for day in (3, 17):
            commit(
                repo,
                email="me@example.com",
                date=f"{year}-{number:02d}-{day:02d}",
                message=f"change {path.name} {month}-{day}",
                filename=f"src/{path.name}_{month}_{day}.py",
                name="Fixture Person",
            )
    return repo


def test_person_json_keeps_the_recorded_evidence_and_still_verifies(tmp_path: Path) -> None:
    repos = [_steady_repo(tmp_path / "alpha"), _steady_repo(tmp_path / "beta")]
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    argv = ["me", *map(str, repos), "--yes", "--email", "me@example.com"]
    code, _out, err = _run(
        [*argv, "--save-identity", str(identity), "--format", "both", "--out", str(out)]
        + ["--as-of", "2025-03-01"]
    )
    assert code == 0, err
    document = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert document["schema_version"] == "person-v1"
    recorded = [
        item["evidence"]
        for row in document["projects"]
        for item in row["patterns"]
        if item["key"] == "steady_maintenance"
    ]
    assert recorded == ["2024-01〜2025-02 の 14 か月のうち 14 か月（100%）で変更、変更 28 件"] * 2
    assert "変更があり、変更は 28 件です。" in (out / "me.md").read_text(encoding="utf-8")
    code, stdout, _err = _run(
        ["verify", str(out), "--identity", str(identity), "--repos", *map(str, repos)]
    )
    assert code == 0 and stdout.startswith("VERIFIED"), stdout


def _cross_person(pooled_with_tests: int | None, pooled: int) -> dict:
    return {
        "cross_hypotheses": [],
        "cross_repo": {
            "projects": 4,
            "projects_with_production_changes": 4,
            "pooled_production_commits": pooled,
            "pooled_production_with_tests": pooled_with_tests,
            "person_commits": 138,
            "first_date": "2024-01-05",
            "last_date": "2025-11-19",
            "main_languages": ["py", "go"],
        },
        "projects": [],
        "patterns_across": [],
        "window": {},
    }


def test_the_cross_record_lines_are_sentences() -> None:
    lines = person.cross_lines(_cross_person(50, 120))
    assert lines[2:6] == [
        "- 本番のコードを変えたプロジェクトは、4 件のうち 4 件です。",
        "- 変更は、合わせて 138 件です（2024-01〜2025-11）。",
        "- プロジェクトの主な言語は、py・go です。",
        "- 束ねた本番の変更のうち、テストも変えたものは、120 件のうち 50 件（42%）です。",
    ]
    short = person.cross_lines(_cross_person(None, 15))
    assert short[5] == (
        f"- 束ねた本番の変更は 15 件で、{person.MIN_POOLED} 件に満たないので割合は出していません。"
    )


@pytest.mark.parametrize("form", ["no support", "no window", "none recent", "some recent"])
def test_every_way_the_period_clause_is_joined_closes_cleanly(form: str) -> None:
    summary = _summary()
    support = {"first": "2024-01-05", "last": "2025-11-19", "n": 100}
    if form != "no support":
        summary["support"] = {"all": support}
    if form in ("none recent", "some recent"):
        summary["recent_window"] = {"since": "2024-11-20", "until": "2025-11-19"}
        support["recent"] = 0 if form == "none recent" else 36
    found = [item for item in evaluate(summary) if item["key"] == "steady_maintenance"]
    lines = patterns.pattern_lines(found, "### x")
    assert "。。" not in lines[2] and TENDENCY.match(lines[2]), lines[2]
    assert lines[3].startswith(QUESTION)


def test_no_string_of_the_tables_keeps_a_label_and_a_colon() -> None:
    for name in dir(trait_tables):
        value = getattr(trait_tables, name)
        texts = list(value.values()) if isinstance(value, dict) else [value]
        for text in texts:
            if isinstance(text, str):
                for label in OLD_LABELS:
                    assert label not in text, (name, label, text)


def _current_docs() -> list[Path]:
    """README and docs, except the files that describe an older version's output.

    Left out on purpose: the migration notes (they describe what a released version printed),
    and docs/design (the design records and the samples made at the time).
    """

    found = [ROOT / "README.md", ROOT / "README.en.md"]
    for folder in (ROOT / "docs", ROOT / "docs" / "en", ROOT / "docs" / "adr"):
        found += [
            path for path in sorted(folder.glob("*.md")) if not path.name.startswith("migration-v")
        ]
    return found


@pytest.mark.parametrize(
    "path", _current_docs(), ids=lambda path: path.relative_to(ROOT).as_posix()
)
def test_the_previous_wording_is_gone_from_every_current_doc(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    for old in ("確かめる問い", "面談で確かめたいこと", "面談で確かめたい点"):
        assert old not in text, (path.name, old)
