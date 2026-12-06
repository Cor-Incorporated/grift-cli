"""The decile bands written in docs/metrics-guide.md match how the CLI counts.

Until 0.9.7 the guide labelled the band (0.1089, 0.1613] as decile 5 and
GitHub CLI 0.37 as decile 8, while `_decile_from_bounds` puts them in deciles
6 and 9. The guide and the code are two places for one fact, so this test
reads the guide and asks the code; a one-sided change fails with both values.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from tep_core.reference import _decile_from_bounds, load_distributions

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "metrics-guide.md"
ROW = re.compile(r"^\| 第(\d+)(?:-(\d+))?十分位[^|]*\| ([0-9.]+) を超え ([0-9.]+) 以下 \|")
SECTIONS = {
    "### 分布の目安（v2026.11・n=68・repo スコープ）": "test_cochange",
    "### 分布の目安（v2026.11・n=101・repo スコープ）": "corrective_rework",
}


def _bands() -> list[tuple[str, int, int, float, float]]:
    rows: list[tuple[str, int, int, float, float]] = []
    metric = None
    for line in GUIDE.read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            metric = SECTIONS.get(line.strip())
        match = ROW.match(line)
        if match and metric:
            low, high = int(match.group(1)), int(match.group(2) or match.group(1))
            rows.append((metric, low, high, float(match.group(3)), float(match.group(4))))
    return rows


def _decile(metric: str, value: float) -> int:
    block = load_distributions("v2026.11")["metrics"][metric]
    return _decile_from_bounds(block, value)


def test_every_band_row_matches_the_code() -> None:
    rows = _bands()
    assert {row[0] for row in rows} == set(SECTIONS.values()), rows
    mismatches = []
    for metric, low, high, above, upper in rows:
        just_above = float(Decimal(str(above)) + Decimal("0.0001"))
        observed = (_decile(metric, just_above), _decile(metric, upper))
        if observed != (low, high):
            mismatches.append(f"{metric} ({above}, {upper}]: guide {low}-{high}, code {observed}")
    assert not mismatches, mismatches


def test_worked_examples_match_the_code() -> None:
    text = GUIDE.read_text(encoding="utf-8")
    examples = [
        (float(value), int(decile))
        for value, decile in re.findall(r"GitHub CLI ([0-9.]+)（第(\d+)十分位相当）", text)
    ]
    examples += [
        (float(value), int(decile))
        for value, decile in re.findall(
            r"click の test co-change ([0-9.]+) は.*?\*\*第(\d+)十分位\*\*", text
        )
    ]
    assert len(examples) == 2, examples
    for value, decile in examples:
        assert _decile("test_cochange", value) == decile, (value, decile)
