"""How a person's work looks, from the timeline (ADR-0007).

A pattern combines two or three observations from `tep_core.timeline` that
together describe a way of working ("サーバー側の処理を、テストと一緒に変えてきた").
Every pattern names all the numbers it used, its thresholds and a question that
would confirm or refute it. A person can show several patterns or none; patterns
are never ordered by merit, summed, or turned into a name for the person.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from tep_core.trait_tables import PLACE_NAMES

PRODUCTION_AREAS = ("frontend", "backend", "data", "platform", "observability")


@dataclass(frozen=True)
class Thresholds:
    area_min: int = 20
    area_share: Decimal = Decimal("0.4")
    # Chosen when a test file also counted as server-side code: 0.3 fired for 122 of 238
    # person-repo pairs (51%) in 29 public repositories of four languages (2026-12-06),
    # 0.4 for 98 (41%). With one place per file (2026-12-07) 0.3 fires for 79 (33%) and
    # 0.4 for 58 (24%); the threshold stays 0.4.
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

# Structured observation labels (factsheet style, 1.0.2a1):
# avoids conversational hedging ("〜傾向が見られます", "〜のように見えます") and
# avoids person-typing suffixes ("〜型", ADR-0002 T4).
PATTERNS: dict[str, str] = {
    "area_with_tests": "[複合観測] {area}における同一コミットでのテスト併修",
    "docs_steward": "[複合観測] 継続的な文書整備",
    "sprint": "[複合観測] 短期集中の本番変更",
    "steady_maintenance": "[複合観測] 長期・定期的な継続保守",
    "integrator": "[複合観測] 変更統合（merge）中心の関与",
}
# Structured historical tag when none of the supporting changes fall in the recent
# window (ADR-0008 R3).
PAST_PATTERNS: dict[str, str] = {
    key: f"{label}（過去期間の記録 / 直近1年該当なし）" for key, label in PATTERNS.items()
}
# Short names for the lines that say a tendency cannot be judged in the chosen period.
PATTERN_NAMES: dict[str, str] = {
    "area_with_tests": "領域をテストと一緒に変えること",
    "docs_steward": "文書の手入れ",
    "sprint": "期間を区切った実装",
    "steady_maintenance": "定期的な手入れ",
    "integrator": "変更の統合",
}
# The shortest period, in days, in which a tendency can show at all.
MIN_PERIOD_DAYS: dict[str, int] = {"sprint": 30, "docs_steward": 90, "steady_maintenance": 365}
# Which part of the timeline supports each tendency (`summary["support"]`).
SUPPORT_OF: dict[str, str] = {
    "docs_steward": "docs_only",
    "sprint": "sprint_window",
    "steady_maintenance": "all",
    "integrator": "merges",
}
# Neutral confirmation viewpoints (renamed from interview-style questions in 1.0.2a1).
QUESTIONS: dict[str, str] = {
    "area_with_tests": "{area}におけるテスト粒度の選定基準と、自動テストで担保している品質範囲",
    "docs_steward": "ドキュメント更新を発生させるトリガーと、設計・仕様管理における運用方針",
    "sprint": "短期集中期間におけるタスクのスコープ・裁量範囲と、リリース前後の検証プロセス",
    "steady_maintenance": "長期保守の中で優先していた品質維持・リファクタリングの方針",
    "integrator": (
        "マージ前の確認プロセスとリリース判断の裁量範囲（レビュー内容は git 履歴に残らない）"
    ),
}


def thresholds_text(t: Thresholds = DEFAULT) -> dict[str, str]:
    return {
        "area_with_tests": (
            f"対象領域の変更 ≥ {t.area_min} 件かつ本人変更比率 ≥ {_pct(t.area_share)}%、"
            f"同領域内のテスト併修比率 ≥ {_pct(t.area_test_share)}%"
        ),
        "docs_steward": (
            f"文書のみ変更 ≥ {t.docs_min} 件かつ本人変更比率 ≥ {_pct(t.docs_share)}%、"
            f"更新月数 ≥ {t.docs_months} か月"
        ),
        "sprint": (
            f"本番変更 ≥ {t.sprint_min} 件かつ最密 30 日間の集中比率 ≥ {_pct(t.sprint_share)}%"
        ),
        "steady_maintenance": (
            f"変更 ≥ {t.steady_min} 件、期間 ≥ {t.steady_span_months} か月、"
            f"活動月比率 ≥ {_pct(t.steady_active_share)}%"
        ),
        "integrator": (
            f"マージコミット ≥ {t.merge_min} 回かつ本人コミット比率 ≥ 1/3"
        ),
    }


def _pct(value: Decimal) -> str:
    return str((value * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _share(part: int, whole: int) -> str:
    return _pct(Decimal(part) / Decimal(whole)) if whole else "0"


def evaluate(
    summary: dict[str, Any],
    t: Thresholds = DEFAULT,
    *,
    integration_visible: bool = True,
    period_days: int | None = None,
) -> list[dict[str, Any]]:
    """Patterns the timeline shows, in a fixed order (not by merit).

    `integration_visible` is False for a project whose way of taking changes in leaves
    no merge commit (ADR-0008 R6); the integrator tendency is then not judged. A
    tendency the period is too short for (`period_days`) is not judged either; the
    summary says so instead.
    """

    commits = int(summary.get("commits") or 0)
    if not commits:
        return []
    found = [
        *_area_items(summary, commits, t),
        *_docs_items(summary, commits, t),
        *_sprint_items(summary, t),
        *_steady_items(summary, commits, t),
        *(_integrator_items(summary, commits, t) if integration_visible else []),
    ]
    blocked = set(undecidable(period_days))
    return [_with_support(item, summary) for item in found if item["key"] not in blocked]


def _area_items(summary: dict[str, Any], commits: int, t: Thresholds) -> list[dict[str, Any]]:
    found = []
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
    return found


def _docs_items(summary: dict[str, Any], commits: int, t: Thresholds) -> list[dict[str, Any]]:
    docs, months = int(summary.get("docs_only_commits") or 0), int(summary.get("docs_months") or 0)
    if not (docs >= t.docs_min and Decimal(docs) >= t.docs_share * commits and months >= t.docs_months):
        return []
    evidence = (
        f"本人の変更 {commits} 件のうち文書だけの変更が {docs} 件（{_share(docs, commits)}%）、"
        f"文書を直した月が {months} か月"
    )
    return [{"key": "docs_steward", "evidence": evidence, "n": docs}]


def _sprint_items(summary: dict[str, Any], t: Thresholds) -> list[dict[str, Any]]:
    production = int(summary.get("production_commits") or 0)
    densest = int(summary.get("densest_30d_production") or 0)
    if not (production >= t.sprint_min and Decimal(densest) >= t.sprint_share * production):
        return []
    evidence = (
        f"本番の変更 {production} 件のうち {densest} 件（{_share(densest, production)}%）が、"
        "いちばん密な 30 日に集まっている"
    )
    return [{"key": "sprint", "evidence": evidence, "n": production}]


def _steady_items(summary: dict[str, Any], commits: int, t: Thresholds) -> list[dict[str, Any]]:
    span, active = int(summary.get("span_months") or 0), int(summary.get("active_months") or 0)
    if not (
        commits >= t.steady_min
        and span >= t.steady_span_months
        and Decimal(active) >= t.steady_active_share * span
    ):
        return []
    evidence = (
        f"{summary.get('first_day', '')[:7]}〜{summary.get('last_day', '')[:7]} の "
        f"{span} か月のうち {active} か月（{_share(active, span)}%）で変更、変更 {commits} 件"
    )
    return [{"key": "steady_maintenance", "evidence": evidence, "n": commits}]


def _integrator_items(summary: dict[str, Any], commits: int, t: Thresholds) -> list[dict[str, Any]]:
    merges = int(summary.get("merge_commits") or 0)
    if not (merges >= t.merge_min and Decimal(merges) >= t.merge_share * (commits + merges)):
        return []
    evidence = (
        f"本人の commit {commits + merges} 件のうち取り込み（merge）が {merges} 件"
        f"（{_share(merges, commits + merges)}%）"
    )
    return [{"key": "integrator", "evidence": evidence, "n": commits + merges}]


def _with_support(item: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
    support = summary.get("support") or {}
    if item["key"] == "area_with_tests":
        entry = (support.get("area_with_tests") or {}).get(item.get("area", ""))
    else:
        entry = support.get(SUPPORT_OF[item["key"]])
    if not entry:
        return item
    out = {**item, "support": dict(entry)}
    if summary.get("recent_window"):
        out["recent_window"] = dict(summary["recent_window"])
    return out


def period_reasons(period_days: int | None) -> list[tuple[str, str]]:
    """(tendency, why it cannot be judged) for a period too short to show it."""

    return [
        (key, f"この期間（{period_days} 日）では判断できません（{MIN_PERIOD_DAYS[key]} 日以上の期間が要ります）")
        for key in undecidable(period_days)
    ]


def undecidable(period_days: int | None) -> list[str]:
    """Tendencies the chosen period is too short to show (ADR-0008 R3), fixed order."""

    if period_days is None:
        return []
    return [key for key, days in MIN_PERIOD_DAYS.items() if period_days < days]


def _recent_label(window: dict[str, Any]) -> tuple[str, str]:
    since, until = window["since"], window["until"]
    days = (date.fromisoformat(until) - date.fromisoformat(since)).days + 1
    short = "直近1年" if days in (365, 366) else f"直近{days}日"
    return short, f"{short}（{since}〜{until}）"


def _sentence(item: dict[str, Any], area: str) -> tuple[str, str]:
    """The structured label and the period/recency detail clause."""

    base = PATTERNS[item["key"]].format(area=area)
    support, window = item.get("support"), item.get("recent_window")
    if not support or not support.get("first"):
        return base, ""
    period = f"対象期間: {support['first']}〜{support['last']}"
    if not window or "recent" not in support:
        return base, period
    short, full_label = _recent_label(window)
    recent, n = int(support["recent"]), int(support["n"])
    if recent == 0:
        return (
            f"{base}（過去期間の記録 / {short}該当なし）",
            f"{period} / {full_label}: 0/{n} 件（0%）",
        )
    return (
        base,
        f"{period} / {full_label}: {recent}/{n} 件（{_share(recent, n)}%）",
    )


def evidence_sentence(key: str, evidence: str) -> str:
    """Compact factual evidence string rendered from person-v1's recorded evidence."""
    return evidence


def pattern_lines(
    found: list[dict[str, Any]],
    heading: str,
    t: Thresholds = DEFAULT,
    *,
    cannot_judge: list[tuple[str, str]] | None = None,
) -> list[str]:
    if not found and not cannot_judge:
        return []
    texts = thresholds_text(t)
    lines = [heading, ""]
    for item in found:
        area = PLACE_NAMES.get(item.get("area", ""), item.get("area", ""))
        n = int(item["n"])
        strength = f"中（n={n}, n>=100）" if n >= 100 else f"低（n={n}, n<100）"
        label, when = _sentence(item, area)
        basis = evidence_sentence(item["key"], item["evidence"])
        if when:
            basis = f"{basis} / {when}"
        lines += [
            f"- {label}",
            f"  - 根拠: {basis}",
            f"  - 統計確度: {strength} / 判定条件: {texts[item['key']]}",
            f"  - 確認観点: {QUESTIONS[item['key']].format(area=area)}",
        ]
    for key, reason in cannot_judge or []:
        lines.append(f"- [未判定] {PATTERN_NAMES[key]}: {reason}")
    return [*lines, ""]


__all__ = [
    "DEFAULT",
    "MIN_PERIOD_DAYS",
    "PAST_PATTERNS",
    "PATTERNS",
    "PATTERN_NAMES",
    "PRODUCTION_AREAS",
    "QUESTIONS",
    "Thresholds",
    "evaluate",
    "evidence_sentence",
    "pattern_lines",
    "period_reasons",
    "thresholds_text",
    "undecidable",
]
