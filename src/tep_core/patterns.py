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

# Tendencies, not verdicts: each sentence says how the record looks ("〜のように見えます",
# "〜の傾向が見られます") and the numbers that make it look so.
PATTERNS: dict[str, str] = {
    "area_with_tests": "{area}を、テストと一緒に変えてきた傾向が見られます。",
    "docs_steward": "文書を、こまめに整えてきたように見えます。",
    "sprint": "期間を区切って、一気に実装まで持っていく傾向が見られます。",
    "steady_maintenance": "間を空けずに、定期的に手入れを続けてきたように見えます。",
    "integrator": "変更を統合して、リリースに向けて進める役割を担っていたように見えます。",
}
# The same tendencies when none of their supporting changes falls in the recent window
# (ADR-0008 R3): the record shows them, but not as how the person works now.
PAST_PATTERNS: dict[str, str] = {
    "area_with_tests": "{area}を、テストと一緒に変えていた時期があったように見えます。",
    "docs_steward": "文書を、こまめに整えていた時期があったように見えます。",
    "sprint": "期間を区切って、一気に実装まで持っていった時期があったように見えます。",
    "steady_maintenance": "間を空けずに、定期的に手入れを続けていた時期があったように見えます。",
    "integrator": "変更を統合して、リリースに向けて進める役割を担っていた時期があったように見えます。",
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
            f"そのうちテストも変えた割合が {_pct(t.area_test_share)}% 以上のとき"
        ),
        "docs_steward": (
            f"文書だけの変更が {t.docs_min} 件以上で本人の変更の {_pct(t.docs_share)}% 以上、"
            f"文書を直した月が {t.docs_months} か月以上のとき"
        ),
        "sprint": (
            f"本番の変更が {t.sprint_min} 件以上で、その {_pct(t.sprint_share)}% 以上が"
            "いちばん密な 30 日に集まっているとき"
        ),
        "steady_maintenance": (
            f"変更が {t.steady_min} 件以上、最初と最後が {t.steady_span_months} か月以上離れ、"
            f"その間の月の {_pct(t.steady_active_share)}% 以上で変更しているとき"
        ),
        "integrator": (
            f"取り込み（merge）が {t.merge_min} 回以上で、本人の commit の 3 分の 1 以上のとき"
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


def _recent_label(window: dict[str, Any]) -> str:
    since, until = window["since"], window["until"]
    days = (date.fromisoformat(until) - date.fromisoformat(since)).days + 1
    name = "直近 1 年" if days in (365, 366) else f"直近 {days} 日"
    return f"{name}（{since}〜{until}）"


def _sentence(item: dict[str, Any], area: str) -> tuple[str, str]:
    """The sentence and the clause on when its support happened."""

    support, window = item.get("support"), item.get("recent_window")
    if not support or not support.get("first"):
        return PATTERNS[item["key"]].format(area=area), ""
    period = f"根拠になった変更は {support['first']}〜{support['last']}"
    if not window or "recent" not in support:
        return PATTERNS[item["key"]].format(area=area), f"{period}。"
    label, recent, n = _recent_label(window), int(support["recent"]), int(support["n"])
    if recent == 0:
        return (
            PAST_PATTERNS[item["key"]].format(area=area),
            f"{label}には、根拠になる変更がありません。{period}。",
        )
    return (
        PATTERNS[item["key"]].format(area=area),
        f"{period}、そのうち{label}に {recent} 件（{_share(recent, n)}%）。",
    )


def evidence_sentence(key: str, evidence: str) -> str:
    """The recorded evidence closed as a sentence, for the Markdown only.

    `evidence` is stored as it is in person-v1, and `grift verify` compares person-v1 as
    text, so the stored string must stay what 1.0.0a1 wrote; the closing is added here.
    """

    if key == "sprint" and evidence.endswith("集まっている"):
        return f"{evidence.removesuffix('集まっている')}集まっています。"
    head, middle, count = evidence.rpartition("で変更、変更 ")
    if key == "steady_maintenance" and middle:
        return f"{head}で変更があり、変更は {count}です。"
    return f"{evidence}です。"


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
        strength = "中くらい" if item["n"] >= 100 else "弱い"
        sentence, when = _sentence(item, area)
        lines += [
            f"- {sentence}（根拠は、{evidence_sentence(item['key'], item['evidence'])}{when}"
            f"確からしさは、{strength}です。目安は、{texts[item['key']]}です。）",
            f"  - 確認したいこと: {QUESTIONS[item['key']].format(area=area)}",
        ]
    for key, reason in cannot_judge or []:
        lines.append(f"- {PATTERN_NAMES[key]}は、{reason}。")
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
