"""How a person's work looks, from the timeline (ADR-0007).

A pattern combines two or three observations from `tep_core.timeline` that
together describe a way of working ("サーバー側の処理を、テストと一緒に変えてきた").
Every pattern names all the numbers it used, its thresholds and a question that
would confirm or refute it. A person can show several patterns or none; patterns
are never ordered by merit, summed, or turned into a name for the person.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from tep_core.trait_tables import PLACE_NAMES

PRODUCTION_AREAS = ("frontend", "backend", "data", "platform", "observability")


@dataclass(frozen=True)
class Thresholds:
    area_min: int = 20
    area_share: Decimal = Decimal("0.4")
    # 0.3 fired for 122 of 238 person-repo pairs (51%) in 30 public repositories of four
    # languages (2026-12-06); 0.4 fires for 98 (41%).
    area_test_share: Decimal = Decimal("0.4")
    docs_min: int = 5
    docs_share: Decimal = Decimal("0.3")
    docs_months: int = 3
    sprint_min: int = 20
    sprint_share: Decimal = Decimal("0.5")
    steady_span_months: int = 12
    steady_active_share: Decimal = Decimal("0.5")
    steady_min: int = 20
    merge_min: int = 20
    merge_share: Decimal = Decimal(1) / Decimal(3)
    extra: dict[str, Any] = field(default_factory=dict)


DEFAULT = Thresholds()

# Tendencies, not verdicts: each sentence says how the record looks ("〜のように見えます",
# "〜の傾向が見られます") and the numbers that make it look so.
PATTERNS: dict[str, str] = {
    "area_with_tests": "{area}を、テストと一緒に変えてきた傾向が見られます。",
    "docs_steward": "文書を、こまめに整えてきたように見えます。",
    "sprint": "期間を区切って、一気に実装まで持っていく傾向が見られます。",
    "steady_maintenance": "間を空けずに、定期的に手入れを続けてきたように見えます。",
    "integrator": "変更を統合して、リリースに向けて進める役割を担っていたように見えます。",
}
QUESTIONS: dict[str, str] = {
    "area_with_tests": "{area}のテストは、どの単位で、どんな失敗を防ぐために書いていましたか。",
    "docs_steward": "文書を直すきっかけは、何に気付いたときでしたか。",
    "sprint": "集中して進めた時期に、何をどこまで任されていましたか。",
    "steady_maintenance": "手入れを続ける中で、優先して直したのはどんなことでしたか。",
    "integrator": (
        "統合する前に、何をどう確かめていましたか。リリースの判断はどこまで任されていましたか"
        "（レビューの中身は git に残りません）。"
    ),
}


def thresholds_text(t: Thresholds = DEFAULT) -> dict[str, str]:
    return {
        "area_with_tests": (
            f"その領域の変更が {t.area_min} 件以上で本人の変更の {_pct(t.area_share)}% 以上、"
            f"そのうちテストも変えた割合が {_pct(t.area_test_share)}% 以上"
        ),
        "docs_steward": (
            f"文書だけの変更が {t.docs_min} 件以上で本人の変更の {_pct(t.docs_share)}% 以上、"
            f"文書を直した月が {t.docs_months} か月以上"
        ),
        "sprint": (
            f"本番の変更が {t.sprint_min} 件以上で、その {_pct(t.sprint_share)}% 以上が"
            "いちばん密な 30 日に集まっている"
        ),
        "steady_maintenance": (
            f"変更が {t.steady_min} 件以上、最初と最後が {t.steady_span_months} か月以上離れ、"
            f"その間の月の {_pct(t.steady_active_share)}% 以上で変更している"
        ),
        "integrator": (
            f"取り込み（merge）が {t.merge_min} 回以上で、本人の commit の 3 分の 1 以上"
        ),
    }


def _pct(value: Decimal) -> str:
    return str((value * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _share(part: int, whole: int) -> str:
    return _pct(Decimal(part) / Decimal(whole)) if whole else "0"


def evaluate(summary: dict[str, Any], t: Thresholds = DEFAULT) -> list[dict[str, Any]]:
    """Patterns the timeline shows, in a fixed order (not by merit)."""

    commits = int(summary.get("commits") or 0)
    if not commits:
        return []
    found: list[dict[str, Any]] = []
    areas, tested = summary.get("area_commits") or {}, summary.get("area_with_tests") or {}
    for area in PRODUCTION_AREAS:
        count, with_tests = int(areas.get(area) or 0), int(tested.get(area) or 0)
        if (
            count >= t.area_min
            and Decimal(count) >= t.area_share * commits
            and Decimal(with_tests) >= t.area_test_share * count
        ):
            name = PLACE_NAMES.get(area, area)
            found.append(
                {
                    "key": "area_with_tests",
                    "area": area,
                    "evidence": (
                        f"本人の変更 {commits} 件のうち{name}が {count} 件（{_share(count, commits)}%）、"
                        f"そのうちテストも変えたものが {with_tests} 件（{_share(with_tests, count)}%）"
                    ),
                    "n": count,
                }
            )
    docs, months = int(summary.get("docs_only_commits") or 0), int(summary.get("docs_months") or 0)
    if docs >= t.docs_min and Decimal(docs) >= t.docs_share * commits and months >= t.docs_months:
        found.append(
            {
                "key": "docs_steward",
                "evidence": (
                    f"本人の変更 {commits} 件のうち文書だけの変更が {docs} 件（{_share(docs, commits)}%）、"
                    f"文書を直した月が {months} か月"
                ),
                "n": docs,
            }
        )
    production = int(summary.get("production_commits") or 0)
    densest = int(summary.get("densest_30d_production") or 0)
    if production >= t.sprint_min and Decimal(densest) >= t.sprint_share * production:
        found.append(
            {
                "key": "sprint",
                "evidence": (
                    f"本番の変更 {production} 件のうち {densest} 件（{_share(densest, production)}%）が、"
                    "いちばん密な 30 日に集まっている"
                ),
                "n": production,
            }
        )
    span, active = int(summary.get("span_months") or 0), int(summary.get("active_months") or 0)
    if (
        commits >= t.steady_min
        and span >= t.steady_span_months
        and Decimal(active) >= t.steady_active_share * span
    ):
        found.append(
            {
                "key": "steady_maintenance",
                "evidence": (
                    f"{summary.get('first_day', '')[:7]}〜{summary.get('last_day', '')[:7]} の "
                    f"{span} か月のうち {active} か月（{_share(active, span)}%）で変更、変更 {commits} 件"
                ),
                "n": commits,
            }
        )
    merges = int(summary.get("merge_commits") or 0)
    if merges >= t.merge_min and Decimal(merges) >= t.merge_share * (commits + merges):
        found.append(
            {
                "key": "integrator",
                "evidence": (
                    f"本人の commit {commits + merges} 件のうち取り込み（merge）が {merges} 件"
                    f"（{_share(merges, commits + merges)}%）"
                ),
                "n": commits + merges,
            }
        )
    return found


def pattern_lines(found: list[dict[str, Any]], heading: str, t: Thresholds = DEFAULT) -> list[str]:
    if not found:
        return []
    texts = thresholds_text(t)
    lines = [heading, ""]
    for item in found:
        area = PLACE_NAMES.get(item.get("area", ""), item.get("area", ""))
        strength = "中くらい" if item["n"] >= 100 else "弱い"
        lines += [
            f"- {PATTERNS[item['key']].format(area=area)}（根拠: {item['evidence']}。"
            f"確からしさ: {strength}。目安: {texts[item['key']]}）",
            f"  - 確かめる問い: {QUESTIONS[item['key']].format(area=area)}",
        ]
    return [*lines, ""]


__all__ = [
    "DEFAULT",
    "PATTERNS",
    "PRODUCTION_AREAS",
    "QUESTIONS",
    "Thresholds",
    "evaluate",
    "pattern_lines",
    "thresholds_text",
]
