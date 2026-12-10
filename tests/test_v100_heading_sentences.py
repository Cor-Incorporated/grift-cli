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

import re
from pathlib import Path

import pytest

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
        assert not re.match(r"^- [^、。（]{1,30}: ", line), line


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
    for doc in (
        "README.md",
        "README.en.md",
        "docs/usage.md",
        "docs/trait-profile.md",
        "docs/en/trait-profile.md",
    ):
        text = (ROOT / doc).read_text(encoding="utf-8")
        assert "面談で確かめたいこと" not in text, doc
