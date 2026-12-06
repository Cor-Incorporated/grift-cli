"""The person across repositories (横軸) and within each project (縦軸) — ADR-0006.

Inputs are only what grift already computes: the person's actor report-v2 for each
repository, the repository's own report-v2 (used for project-wide counts, never for
other people's names), and the first/last dates of the person's commits. The
output `person-v1` holds counts and the values derived from them, so the same
inputs always give the same document.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from tep_core.patterns import evaluate, pattern_lines
from tep_core.trait_tables import PLACE_NAMES

PERSON_SCHEMA_VERSION = "person-v1"
MIN_POOLED = 20
PRODUCTION_AREAS = ("frontend", "backend", "data", "platform", "observability")
AREAS = (
    "frontend",
    "backend",
    "data",
    "platform",
    "observability",
    "ci_cd",
    "config",
    "docs",
    "test",
)

CROSS_THRESHOLDS: dict[str, str] = {
    "many_projects": "本番のコードを変えたプロジェクトが 4 つ以上",
    "tests_across_projects": (
        "束ねて本番の変更が 20 件以上、そのうちテストも変えた割合が 30% 以上、"
        "本番のコードを変えたプロジェクトが 2 つ以上"
    ),
    "long_tenure": "1 つのプロジェクトで、最初と最後の変更が 365 日以上離れ、変更した月が 6 か月以上",
}
CROSS_HYPOTHESES: dict[str, str] = {
    "many_projects": "複数のプロジェクトに入って、本番のコードを変えてきた傾向が推定されます。",
    "tests_across_projects": "プロジェクトが変わっても、テストを伴う変更を続けている傾向が推定されます。",
    "long_tenure": "1 つのプロジェクトに長く関わり続けた経験があると推定されます。",
}
CROSS_QUESTIONS: dict[str, str] = {
    "many_projects": "初めてのプロジェクトに入るとき、最初に何を読んで、どこから手を付けましたか。",
    "tests_across_projects": "プロジェクトごとにテストの書き方が違うとき、どう合わせていましたか。",
    "long_tenure": "長く関わったプロジェクトで、自分の役割はどう変わりましたか。",
}


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _observed_value(node: Any) -> Any:
    if isinstance(node, dict) and node.get("kind") in (None, "observed"):
        return node.get("value")
    return None


def _percent(numerator: int, denominator: int) -> str:
    return str(
        (Decimal(numerator) * 100 / Decimal(denominator)).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )


def _counts(report: dict[str, Any]) -> dict[str, int]:
    values = ((report.get("surface_profile") or {}).get("surface_commit_counts") or {}).get(
        "values"
    ) or {}
    return {area: _int(values.get(area)) or 0 for area in AREAS}


def _project_commits(repo_report: dict[str, Any]) -> int:
    actors = (repo_report.get("actor_directory") or {}).get("actors") or []
    return sum(_int(actor.get("commit_count_nonmerge")) or 0 for actor in actors)


def _main_language(repo_report: dict[str, Any]) -> str | None:
    composition = _observed_value(
        (repo_report.get("context_profile") or {}).get("language_composition")
    )
    if not isinstance(composition, dict) or not composition:
        return None
    return sorted(composition.items(), key=lambda item: (-float(item[1]), item[0]))[0][0]


def vertical_row(
    name: str,
    actor_report: dict[str, Any],
    repo_report: dict[str, Any],
    timeline: dict[str, Any],
) -> dict[str, Any]:
    """One project as seen from the person (縦軸). Counts only; no other person appears."""

    mine, theirs = _counts(actor_report), _counts(repo_report)
    areas = [
        {"area": area, "person": mine[area], "project": theirs[area]}
        for area in AREAS
        if mine[area] > 0
    ]
    areas.sort(key=lambda row: (-row["person"], AREAS.index(row["area"])))
    cochange = (actor_report.get("test_cochange") or {}).get("all_time") or {}
    production = _int(cochange.get("population")) if cochange.get("kind") == "observed" else None
    if production is None:
        production = sum(mine[area] for area in PRODUCTION_AREAS)
    return {
        "project": name,
        "analyzed_commit_sha": (actor_report.get("provenance") or {}).get("analyzed_commit_sha"),
        "main_language": _main_language(repo_report),
        "person_commits": _int(
            _observed_value((actor_report.get("activity") or {}).get("tenant_commits"))
        )
        or 0,
        "project_commits": _project_commits(repo_report),
        "areas": areas,
        "production_commits": production,
        "production_with_tests": _int(cochange.get("cochanged"))
        if cochange.get("kind") == "observed"
        else None,
        "first_date": timeline.get("first_day"),
        "last_date": timeline.get("last_day"),
        "active_months": timeline.get("active_months"),
        "timeline": timeline,
        "patterns": evaluate(timeline),
    }


def _days_between(first: str | None, last: str | None) -> int | None:
    if not first or not last:
        return None
    from datetime import date

    return (date.fromisoformat(last[:10]) - date.fromisoformat(first[:10])).days


def cross_repo(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The person across the repositories they chose (横軸)."""

    with_production = [row["project"] for row in rows if row["production_commits"] > 0]
    pooled_production = sum(
        row["production_commits"] for row in rows if row["production_with_tests"] is not None
    )
    pooled_tests = sum(row["production_with_tests"] or 0 for row in rows)
    firsts = sorted(row["first_date"] for row in rows if row["first_date"])
    lasts = sorted(row["last_date"] for row in rows if row["last_date"])
    longest = max(
        (_days_between(row["first_date"], row["last_date"]) or 0 for row in rows), default=0
    )
    sustained = [
        row["project"]
        for row in rows
        if (_days_between(row["first_date"], row["last_date"]) or 0) >= 365
        and (row.get("active_months") or 0) >= 6
    ]
    return {
        "projects": len(rows),
        "projects_with_production_changes": len(with_production),
        "person_commits": sum(row["person_commits"] for row in rows),
        "first_date": firsts[0] if firsts else None,
        "last_date": lasts[-1] if lasts else None,
        "longest_project_span_days": longest,
        "sustained_projects": sustained,
        "pooled_production_commits": pooled_production,
        "pooled_production_with_tests": pooled_tests if pooled_production >= MIN_POOLED else None,
        "main_languages": sorted({row["main_language"] for row in rows if row["main_language"]}),
    }


def cross_hypotheses(summary: dict[str, Any]) -> list[str]:
    """Keys of the cross-repository hypotheses that apply, in a fixed order."""

    keys: list[str] = []
    # Calibrated on 93 people who wrote in 3+ of 9 public Python repositories
    # (2026-12-06): 3+ projects fired for 68 (73%); 4+ fires for 30 (32%).
    if summary["projects_with_production_changes"] >= 4:
        keys.append("many_projects")
    pooled, tested = summary["pooled_production_commits"], summary["pooled_production_with_tests"]
    if (
        tested is not None
        and pooled >= MIN_POOLED
        and tested * 10 >= pooled * 3
        and summary["projects_with_production_changes"] >= 2
    ):
        keys.append("tests_across_projects")
    # Same population: a 365-day span alone fired for 51 (55%); with 6+ active
    # months it fires for 23 (24%).
    if summary["sustained_projects"]:
        keys.append("long_tenure")
    return keys


def build_person(
    canonical_id: str,
    rows: list[dict[str, Any]],
    *,
    tool_version: str,
    definition_version: str,
    identity_digest: str | None,
    inputs: dict[str, Any] | None = None,
    pooled_timeline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    summary = cross_repo(rows)
    pooled = dict(pooled_timeline or {})
    return {
        "schema_version": PERSON_SCHEMA_VERSION,
        "subject": {"canonical_id": canonical_id},
        "provenance": {
            "tool_version": tool_version,
            "definition_version": definition_version,
            "identity_digest": identity_digest,
            "inputs": dict(inputs or {}),
        },
        "projects": rows,
        "cross_repo": summary,
        "cross_hypotheses": cross_hypotheses(summary),
        "timeline_across": pooled,
        "patterns_across": evaluate(pooled) if len(rows) >= 2 else [],
    }


def _area_text(row: dict[str, Any]) -> str:
    parts = [
        f"{PLACE_NAMES.get(area['area'], area['area'])} {area['person']} / {area['project']}"
        for area in row["areas"][:3]
    ]
    return "・".join(parts) or "—"


def _period(row: dict[str, Any]) -> str:
    if not row["first_date"]:
        return "—"
    return f"{row['first_date'][:7]}〜{row['last_date'][:7]}"


def _tests(row: dict[str, Any]) -> str:
    total, tested = row["production_commits"], row["production_with_tests"]
    if tested is None or not total:
        return "—"
    return f"{_percent(tested, total)}%（{total} 件のうち {tested} 件）"


def vertical_lines(person: dict[str, Any]) -> list[str]:
    lines = [
        "## プロジェクトごとの関わり方（縦軸）",
        "",
        "担った領域は「あなたの変更 / プロジェクト全体の変更」の件数です。ほかの人の名前や値は出しません。",
        "",
        "| プロジェクト | 主な言語 | あなたの変更 / 全体 | 担った領域（あなた / 全体） | 期間 | 本番の変更にテストも添えた割合 |",
        "|---|---|---:|---|---|---|",
    ]
    for row in person["projects"]:
        lines.append(
            f"| {row['project']} | {row['main_language'] or '—'} | "
            f"{row['person_commits']} / {row['project_commits']} | {_area_text(row)} | "
            f"{_period(row)} | {_tests(row)} |"
        )
    lines.append("")
    for row in person["projects"]:
        lines += pattern_lines(row.get("patterns") or [], f"### {row['project']} で見られる傾向")
    return lines


def cross_lines(person: dict[str, Any]) -> list[str]:
    summary = person["cross_repo"]
    lines = [
        "## プロジェクトをまたいだ記録（横軸）",
        "",
        f"- 本番のコードを変えたプロジェクト: {summary['projects']} 件のうち "
        f"{summary['projects_with_production_changes']} 件",
        f"- 変更の合計: {summary['person_commits']} 件"
        + (
            f"（{summary['first_date'][:7]}〜{summary['last_date'][:7]}）"
            if summary["first_date"]
            else ""
        ),
    ]
    if summary["main_languages"]:
        lines.append(f"- プロジェクトの主な言語: {'・'.join(summary['main_languages'])}")
    tested = summary["pooled_production_with_tests"]
    if tested is not None:
        pooled = summary["pooled_production_commits"]
        lines.append(
            f"- 束ねた本番の変更のうち、テストも変えたもの: {pooled} 件のうち {tested} 件"
            f"（{_percent(tested, pooled)}%）"
        )
    else:
        lines.append(
            f"- 束ねた本番の変更は {summary['pooled_production_commits']} 件で、"
            f"{MIN_POOLED} 件に満たないので割合は出していません"
        )
    keys = person["cross_hypotheses"]
    if keys:
        lines += ["", "### プロジェクトをまたいで推定される特性（仮説）", ""]
        for key in keys:
            basis, n = _cross_basis(key, person)
            strength = "中くらい" if n >= 100 else "弱い"
            lines += [
                f"- {CROSS_HYPOTHESES[key]}（根拠: {basis}。確からしさ: {strength}。"
                f"目安: {CROSS_THRESHOLDS[key]}）",
                f"  - 確かめる問い: {CROSS_QUESTIONS[key]}",
            ]
    across = person.get("patterns_across") or []
    if across:
        lines += ["", *pattern_lines(across, "### プロジェクトをまたいで見られる傾向")]
    return [*lines, ""]


def _cross_basis(key: str, person: dict[str, Any]) -> tuple[str, int]:
    """The evidence sentence and the population that sets the strength (ADR-0005)."""

    summary = person["cross_repo"]
    rows = person["projects"]
    pooled = summary["pooled_production_commits"]
    if key == "many_projects":
        names = "・".join(row["project"] for row in rows if row["production_commits"] > 0)
        return (
            f"本番のコードを変えたプロジェクトが {summary['projects_with_production_changes']} 件"
            f"（{names}）、本番の変更は合わせて {pooled} 件",
            pooled,
        )
    if key == "tests_across_projects":
        tested = summary["pooled_production_with_tests"] or 0
        return (f"束ねた本番の変更 {pooled} 件のうち {tested} 件（{_percent(tested, pooled)}%）", pooled)
    sustained = [row for row in rows if row["project"] in summary["sustained_projects"]]
    longest = max(
        sustained, key=lambda row: _days_between(row["first_date"], row["last_date"]) or 0
    )
    days = _days_between(longest["first_date"], longest["last_date"])
    return (
        f"{longest['project']} で {longest['first_date']}〜{longest['last_date']}"
        f"（{days} 日、変更した月 {longest['active_months']} か月、"
        f"変更 {longest['person_commits']} 件）",
        longest["person_commits"],
    )


__all__ = [
    "CROSS_HYPOTHESES",
    "CROSS_QUESTIONS",
    "CROSS_THRESHOLDS",
    "PERSON_SCHEMA_VERSION",
    "build_person",
    "cross_hypotheses",
    "cross_lines",
    "cross_repo",
    "vertical_lines",
    "vertical_row",
]
