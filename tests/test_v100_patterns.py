"""Work patterns from the timeline (1.0.0 alpha, ADR-0007).

Falsification pairs:

- each pattern appears at its published threshold and not just below it;
- the wording passes the same vocabulary gates as every other template, and
  says how the record looks ("〜のように見えます", "〜の傾向が見られます");
- the timeline reads author timestamps, so a malformed timezone in a real
  history (pallets/werkzeug: "+518:00") cannot stop the analysis;
- the docs table and the code are one fact in two places.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

from tep_core import patterns
from tep_core.patterns import DEFAULT, evaluate
from tep_core.timeline import _utc_day, densest_window, summarize

ROOT = Path(__file__).resolve().parents[1]


def _summary(**values: object) -> dict:
    base = {
        "commits": 50,
        "first_day": "2024-01-01",
        "last_day": "2024-01-31",
        "active_months": 1,
        "span_months": 1,
        "production_commits": 0,
        "densest_30d_production": 0,
        "docs_only_commits": 0,
        "docs_months": 0,
        "area_commits": {},
        "area_with_tests": {},
        "merge_commits": 0,
    }
    base.update(values)
    return base


def _keys(summary: dict) -> set[str]:
    return {item["key"] for item in evaluate(summary)}


def test_area_with_tests_edges() -> None:
    at = _summary(area_commits={"backend": 20}, area_with_tests={"backend": 8})
    assert "area_with_tests" in _keys({**at, "commits": 50})
    assert "area_with_tests" not in _keys({**at, "area_with_tests": {"backend": 7}})
    assert "area_with_tests" not in _keys({**at, "commits": 51})  # 20 < 40% of 51
    assert "area_with_tests" not in _keys(
        _summary(area_commits={"backend": 19}, area_with_tests={"backend": 19}, commits=19)
    )


def test_docs_steward_edges() -> None:
    at = _summary(commits=10, docs_only_commits=5, docs_months=3)
    assert "docs_steward" in _keys(at)
    assert "docs_steward" not in _keys({**at, "docs_months": 2})
    assert "docs_steward" not in _keys({**at, "commits": 17})  # 5 < 30% of 17
    assert "docs_steward" not in _keys({**at, "docs_only_commits": 4, "commits": 8})


def test_sprint_edges() -> None:
    assert "sprint" in _keys(_summary(production_commits=20, densest_30d_production=10))
    assert "sprint" not in _keys(_summary(production_commits=20, densest_30d_production=9))
    assert "sprint" not in _keys(_summary(production_commits=19, densest_30d_production=19))


def test_steady_maintenance_edges() -> None:
    at = _summary(commits=20, span_months=12, active_months=6)
    assert "steady_maintenance" in _keys(at)
    assert "steady_maintenance" not in _keys({**at, "active_months": 5})
    assert "steady_maintenance" not in _keys({**at, "span_months": 11, "active_months": 11})
    assert "steady_maintenance" not in _keys({**at, "commits": 19})


def test_integrator_edges() -> None:
    assert "integrator" in _keys(_summary(commits=40, merge_commits=20))
    assert "integrator" not in _keys(_summary(commits=41, merge_commits=20))
    assert "integrator" not in _keys(_summary(commits=19, merge_commits=19))


def test_every_line_names_its_evidence() -> None:
    found = evaluate(_summary(production_commits=40, densest_30d_production=30))
    lines = patterns.pattern_lines(found, "### x")
    assert lines[0] == "### x"
    assert lines[2].startswith("- [複合観測] ")
    assert lines[3].startswith("  - 根拠: ")
    assert lines[4].startswith("  - 統計確度: ") and " / 判定条件: " in lines[4]
    assert lines[5].startswith("  - 確認観点: ")


def test_wording_reads_as_tendencies_and_passes_the_vocabulary_gates() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    sys.path.insert(0, str(ROOT / "tests"))
    from check_forbidden_vocab import violations
    from test_gloss_gates import NORMATIVE
    from test_v090_trait_tables import COMPARISON_WORDS, TYPE_WORDS

    for text in patterns.PATTERNS.values():
        assert text.startswith("[複合観測] "), text
        assert not text.endswith(("ように見えます。", "傾向が見られます。", "型")), text
    texts = [
        *patterns.PATTERNS.values(),
        *patterns.QUESTIONS.values(),
        *patterns.thresholds_text().values(),
    ]
    offenders = []
    for text in texts:
        offenders += [(text, hit) for hit in violations(text)]
        offenders += [(text, word) for word in NORMATIVE if word in text]
        offenders += [(text, word) for word in COMPARISON_WORDS + TYPE_WORDS if word in text]
    assert not offenders, offenders


def test_timeline_reads_timestamps_not_offsets() -> None:
    assert _utc_day("1315449530") == "2011-09-08"
    assert densest_window(["2024-01-01", "2024-01-30", "2024-01-31", "2024-03-01"]) == 2
    summary = summarize(
        [
            {
                "day": "2024-01-01",
                "production": True,
                "test": True,
                "docs_only": False,
                "fix": False,
                "areas": ["backend", "test"],
            },
            {
                "day": "2024-03-05",
                "production": False,
                "test": False,
                "docs_only": True,
                "fix": False,
                "areas": ["docs"],
            },
        ]
    )
    assert summary["span_months"] == 3 and summary["active_months"] == 2
    assert summary["area_with_tests"] == {"backend": 1, "test": 1}
    assert summary["docs_months"] == 1


@pytest.mark.parametrize("doc", ["docs/trait-profile.md", "docs/en/trait-profile.md"])
def test_documented_patterns_are_the_code(doc: str) -> None:
    rows: dict[str, tuple[str, str]] = {}
    inside = False
    for line in (ROOT / doc).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = "patterns.PATTERNS" in line
            continue
        if inside and line.startswith("| `"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            rows[cells[0].strip("`")] = (cells[1], cells[2])
    texts = patterns.thresholds_text(DEFAULT)
    expected = {key: (patterns.PATTERNS[key], texts[key]) for key in patterns.PATTERNS}
    diffs = {
        key: (rows.get(key), expected.get(key))
        for key in set(rows) | set(expected)
        if rows.get(key) != expected.get(key)
    }
    assert not diffs, (doc, "(docs, code)", diffs)


def test_default_area_threshold_is_the_calibrated_one() -> None:
    assert DEFAULT.area_test_share == Decimal("0.4")
