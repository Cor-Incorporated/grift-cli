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

from tep_core.patterns import evaluate, pattern_lines, period_reasons
from tep_core.workflow import STYLE_NAMES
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
    "many_projects": "本番コード変更を含むプロジェクト ≥ 4 件",
    "tests_across_projects": (
        "合算本番変更 ≥ 20 件、同一コミットでのテスト併修比率 ≥ 30%、"
        "本番コード変更プロジェクト ≥ 2 件"
    ),
    "long_tenure": (
        "単一プロジェクトでの期間 ≥ 365 日かつ活動月 ≥ 6 か月"
    ),
}
CROSS_HYPOTHESES: dict[str, str] = {
    "many_projects": "[横断観測] 複数プロジェクトでの本番コード変更（対象プロジェクト ≥ 4 件）",
    "tests_across_projects": "[横断観測] プロジェクト横断での同一コミット・テスト併修（合算比率 ≥ 30%）",
    "long_tenure": "[横断観測] 単一プロジェクトへの長期継続関与（期間 ≥ 365 日・活動月 ≥ 6 か月）",
}
CROSS_QUESTIONS: dict[str, str] = {
    "many_projects": "新規プロジェクト参画時のコードベース把握手順と初期着手の進め方",
    "tests_across_projects": "プロジェクトごとのテスト規約・基盤差異に対する適応方針",
    "long_tenure": "長期関与したプロジェクトにおける責務・役割の変遷",
}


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


def _main_language(repo_report: dict[str, Any]) -> str | None:
    composition = _observed_value(
        (repo_report.get("context_profile") or {}).get("language_composition")
    )
    if not isinstance(composition, dict) or not composition:
        return None
    return sorted(composition.items(), key=lambda item: (-float(item[1]), item[0]))[0][0]


def vertical_row(
    name: str,
    person: dict[str, Any],
    project: dict[str, Any],
    actor_report: dict[str, Any],
    repo_report: dict[str, Any],
    integration_style: str | None = None,
    period_days: int | None = None,
) -> dict[str, Any]:
    """One project as seen from the person (縦軸). Counts only; no other person appears.

    `person` and `project` are timeline summaries cut to the same window (ADR-0008 R3):
    the person's changes, and every human's changes in the project. The table, the
    tendencies and the totals therefore count the same commits.
    """

    mine = person.get("area_commits") or {}
    theirs = project.get("area_commits") or {}
    areas = [
        {"area": area, "person": int(mine.get(area) or 0), "project": int(theirs.get(area) or 0)}
        for area in AREAS
        if int(mine.get(area) or 0) > 0
    ]
    areas.sort(key=lambda row: (-row["person"], AREAS.index(row["area"])))
    return {
        "project": name,
        "analyzed_commit_sha": (actor_report.get("provenance") or {}).get("analyzed_commit_sha"),
        "main_language": _main_language(repo_report),
        "person_commits": int(person.get("commits") or 0),
        "project_commits": int(project.get("commits") or 0),
        "areas": areas,
        "production_commits": int(person.get("production_commits") or 0),
        "production_with_tests": int(person.get("production_with_tests") or 0)
        if person.get("commits")
        else None,
        "test_only_commits": int(person.get("test_only_commits") or 0),
        "change_granularity": person.get("change_granularity"),
        "first_date": person.get("first_day"),
        "last_date": person.get("last_day"),
        "active_months": person.get("active_months"),
        "integration_style": integration_style,
        "timeline": person,
        "patterns": evaluate(
            person,
            integration_visible=_integration_visible(integration_style),
            period_days=period_days,
        ),
    }


def _integration_visible(style: str | None) -> bool:
    return style in (None, "merge_commits")


def _integration_reason(style: str | None) -> list[tuple[str, str]]:
    if _integration_visible(style) or style == "no_changes":
        return []
    return [
        (
            "integrator",
            f"取り込みが git に残らない進め方（{STYLE_NAMES.get(str(style), style)}）の"
            "プロジェクトなので、判断できません",
        )
    ]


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
    window: dict[str, Any] | None = None,
    scope: dict[str, Any] | None = None,
    funnel: dict[str, Any] | None = None,
    rework_pooled: dict[str, Any] | None = None,
) -> dict[str, Any]:
    summary = cross_repo(rows)
    pooled = dict(pooled_timeline or {})
    doc: dict[str, Any] = {
        "schema_version": PERSON_SCHEMA_VERSION,
        "subject": {"canonical_id": canonical_id},
        "provenance": {
            "tool_version": tool_version,
            "definition_version": definition_version,
            "identity_digest": identity_digest,
            "inputs": dict(inputs or {}),
        },
        "scope": dict(scope or {}),
        "window": dict(window or {}),
        "projects": rows,
        "cross_repo": summary,
        "cross_hypotheses": cross_hypotheses(summary),
        "timeline_across": pooled,
        "patterns_across": evaluate(
            pooled,
            integration_visible=all(_integration_visible(row.get("integration_style")) for row in rows),
            period_days=(window or {}).get("period_days"),
        )
        if len(rows) >= 2
        else [],
    }
    if funnel is not None:
        doc["funnel"] = dict(funnel)
    if rework_pooled is not None:
        doc["rework_pooled"] = dict(rework_pooled)
    return doc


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
    if total < MIN_POOLED:
        return f"{tested}/{total} 件（n<20のため率非表示）"
    return f"{_percent(tested, total)}%（{tested}/{total} 件）"


def _test_only(row: dict[str, Any]) -> str:
    count = row.get("test_only_commits")
    if count is None:
        timeline = row.get("timeline") or {}
        count = timeline.get("test_only_commits")
    if count is None:
        return "—"
    return f"{int(count)} 件"


def _granularity_cell(row: dict[str, Any]) -> str:
    gran = row.get("change_granularity") or (row.get("timeline") or {}).get("change_granularity")
    if not isinstance(gran, dict) or gran.get("kind") != "observed":
        return "—"
    lc = gran.get("lines_changed") or {}
    fc = gran.get("files_changed") or {}
    if lc.get("kind") == "observed" and fc.get("kind") == "observed":
        return f"{lc['median']} 行（IQR {lc['iqr']}） / {fc['median']} 件"
    if fc.get("kind") == "observed":
        return f"— / {fc['median']} 件（IQR {fc['iqr']}）"
    pop = gran.get("population")
    if isinstance(pop, int) and pop < MIN_POOLED:
        return f"n={pop}（<20のため非表示）"
    return "—"


def _history_structure_note(rows: list[dict[str, Any]]) -> list[str]:
    non_merge = [
        row["project"]
        for row in rows
        if row.get("integration_style") in {"linear", "squash_on_forge"}
    ]
    if not non_merge:
        return []
    return [
        f"- 履歴構造注記: 対象（{'・'.join(non_merge)}）は linear / squash 履歴構造のため、"
        "Git 上に merge commit が構造上残りません。「変更統合（integrator）」の観測項目は未判定"
        "（該当なしではない）として扱います。"
    ]


def vertical_lines(person: dict[str, Any]) -> list[str]:
    lines = [
        "## プロジェクトごとの関わり方（縦軸）",
        "",
        "担った領域は「本人変更 / プロジェクト全体変更」の件数。他者の氏名・個別数値は出力対象外。",
        "",
        "| プロジェクト | 主な言語 | 本人変更 / 全体 | 担った領域（本人 / 全体） | 期間 | テスト併修（同一コミット） | 単独テスト変更 | 変更粒度（行数/ファイル数 中央値） | 履歴構造（取り込み方） |",
        "|---|---|---:|---|---|---|---|---|---|",
    ]
    for row in person["projects"]:
        lines.append(
            f"| {row['project']} | {row['main_language'] or '—'} | "
            f"{row['person_commits']} / {row['project_commits']} | {_area_text(row)} | "
            f"{_period(row)} | {_tests(row)} | {_test_only(row)} | "
            f"{_granularity_cell(row)} | "
            f"{STYLE_NAMES.get(str(row.get('integration_style')), '—')} |"
        )
    notes = [
        "- テスト集計注記: 「テスト併修（同一コミット）」は本番ファイルとテストファイルを同一コミットで"
        "更新した件数（cochanged / population）。実装とテストを別コミットに分ける開発運用では低値"
        "または 0% となるため、「単独テスト変更（test_only 件数）」と併読すること。"
        f"母数 {MIN_POOLED} 未満の項目は割合を算出せず件数のみ表示。",
        *_history_structure_note(person["projects"]),
    ]
    lines += ["", *notes, "", *window_lines(person.get("window") or {}), ""]
    lines += cue_lines(person)
    window = person.get("window") or {}
    for row in person["projects"]:
        lines += pattern_lines(
            row.get("patterns") or [],
            f"### {row['project']} で見られる傾向",
            cannot_judge=period_reasons(window.get("period_days"))
            + _integration_reason(row.get("integration_style")),
        )
    return lines


def _cross_integration_reason(person: dict[str, Any]) -> list[tuple[str, str]]:
    rows = person.get("projects") or []
    if all(_integration_visible(row.get("integration_style")) for row in rows):
        return []
    return [
        (
            "integrator",
            "取り込みが git に残らない進め方のプロジェクトを含むので、プロジェクトをまたいでは"
            "判断できません",
        )
    ]


def cue_lines(person: dict[str, Any]) -> list[str]:
    """Signs that some counted changes may be someone else's (ADR-0008 R5); cues to
    check, never verdicts."""

    lines: list[str] = []
    for row in person.get("projects") or []:
        cue = row.get("copy_checks") or {}
        name = row["project"]
        if cue.get("same_patch_as_others"):
            against = "、".join(
                part
                for part, used in (
                    ("ほかのプロジェクト", cue.get("compared_with_projects")),
                    ("--parent-repo", cue.get("compared_with_parent")),
                )
                if used
            )
            lines.append(
                f"- {name}: あなたの変更のうち {cue['same_patch_as_others']} 件が、ほかの人の変更と"
                f"同じ差分でした（比べた相手は、{against}です）。この件数は表と傾向から外しています"
                "（下の各プロジェクトの節には含まれます）。"
            )
        if cue.get("authored_before_root"):
            lines.append(
                f"- {name}: この repo の最初の変更（{cue.get('first_root_day')}）より前の日付の変更が"
                f" {cue['authored_before_root']} 件あります。ほかの履歴から持ち込んだ変更かもしれません。"
            )
        if cue.get("bulk_root_files"):
            lines.append(
                f"- {name}: 最初の変更で {cue['bulk_root_files']} 個のファイルをまとめて足しています。"
                "ほかから持ち込んだコードかもしれません（自分のプロジェクトのひな形でも起きます）。"
            )
    if not lines:
        return []
    return ["### 確かめてほしい点", "", *lines, ""]


def window_lines(window: dict[str, Any]) -> list[str]:
    """What the table and the tendencies count (ADR-0008 R3), in one or two sentences."""

    mode = window.get("mode")
    if mode == "period":
        return [
            f"表と傾向は、{window['since_day']}〜{window['anchor_day']} の変更だけで数えています"
            "（期間の指定）。下の各プロジェクトの節（grift actor の記録）は、始まりの日を"
            "持たないので、その日までの全履歴で数えています。"
        ]
    if mode == "recent":
        days = window.get("recent_days")
        name = "直近1年" if days == 365 else f"直近{days}日"
        return [
            f"傾向は全期間の変更で判定し、{name}（{window['recent_since']}〜{window['anchor_day']}）"
            "に該当する根拠件数・割合を併記。"
            f"{name}に該当がない傾向には「（過去期間の記録 / {name}該当なし）」を付記。"
        ]
    if mode == "all":
        return [f"表と傾向は、{window['anchor_day']} までの全期間の変更で集計。"]
    return []


def cross_lines(person: dict[str, Any]) -> list[str]:
    summary = person["cross_repo"]
    lines = [
        "## プロジェクトをまたいだ記録（横軸）",
        "",
        f"- 本番のコードを変えたプロジェクトは、{summary['projects']} 件のうち "
        f"{summary['projects_with_production_changes']} 件です。",
        f"- 変更は、合わせて {summary['person_commits']} 件です"
        + (
            f"（{summary['first_date'][:7]}〜{summary['last_date'][:7]}）"
            if summary["first_date"]
            else ""
        )
        + "。",
    ]
    if summary["main_languages"]:
        lines.append(f"- プロジェクトの主な言語は、{'・'.join(summary['main_languages'])} です。")
    tested = summary["pooled_production_with_tests"]
    if tested is not None:
        pooled = summary["pooled_production_commits"]
        lines.append(
            f"- 束ねた本番の変更のうち、テストも変えたものは、{pooled} 件のうち {tested} 件"
            f"（{_percent(tested, pooled)}%）です。"
        )
    else:
        lines.append(
            f"- 束ねた本番の変更は {summary['pooled_production_commits']} 件で、"
            f"{MIN_POOLED} 件に満たないので割合は出していません。"
        )
    lines += _cross_hypothesis_lines(person)
    across = person.get("patterns_across") or []
    window = person.get("window") or {}
    if across:
        lines += [
            "",
            *pattern_lines(
                across,
                "### プロジェクトをまたいで見られる傾向",
                cannot_judge=period_reasons(window.get("period_days")) + _cross_integration_reason(person),
            ),
        ]
    return [*lines, ""]


def _cross_hypothesis_lines(person: dict[str, Any]) -> list[str]:
    keys = person["cross_hypotheses"]
    if not keys:
        return []
    lines = ["", "### プロジェクトをまたいで推定される特性（仮説）", ""]
    for key in keys:
        basis, n = _cross_basis(key, person)
        strength = f"中（n={n}, n>=100）" if n >= 100 else f"低（n={n}, n<100）"
        lines += [
            f"- {CROSS_HYPOTHESES[key]}",
            f"  - 根拠: {basis}",
            f"  - 統計確度: {strength} / 判定条件: {CROSS_THRESHOLDS[key]}",
            f"  - 確認観点: {CROSS_QUESTIONS[key]}",
        ]
    return lines


def _cross_basis(key: str, person: dict[str, Any]) -> tuple[str, int]:
    """The evidence sentence and the population that sets the strength (ADR-0005)."""

    summary = person["cross_repo"]
    rows = person["projects"]
    pooled = summary["pooled_production_commits"]
    if key == "many_projects":
        names = "・".join(row["project"] for row in rows if row["production_commits"] > 0)
        return (
            f"本番コード変更プロジェクト {summary['projects_with_production_changes']} 件"
            f"（{names}） / 合算本番変更 {pooled} 件",
            pooled,
        )
    if key == "tests_across_projects":
        tested = summary["pooled_production_with_tests"] or 0
        return (
            f"合算本番変更のうち同一コミットでテスト併修 {tested}/{pooled} 件（{_percent(tested, pooled)}%）",
            pooled,
        )
    sustained = [row for row in rows if row["project"] in summary["sustained_projects"]]
    longest = min(
        sustained,
        key=lambda row: (
            -(_days_between(row["first_date"], row["last_date"]) or 0),
            -int(row.get("person_commits") or 0),
            str(row.get("project") or ""),
        ),
    )
    days = _days_between(longest["first_date"], longest["last_date"])
    if len(sustained) >= 2:
        return (
            f"該当 {len(sustained)} 件（最長: {longest['project']} "
            f"{longest['first_date']}〜{longest['last_date']} / "
            f"{days} 日・活動月 {longest['active_months']} か月・"
            f"変更 {longest['person_commits']} 件 ほか {len(sustained) - 1} 件）",
            longest["person_commits"],
        )
    return (
        f"{longest['project']}（{longest['first_date']}〜{longest['last_date']} / "
        f"{days} 日・活動月 {longest['active_months']} か月・変更 {longest['person_commits']} 件）",
        longest["person_commits"],
    )


__all__ = [
    "CROSS_HYPOTHESES",
    "CROSS_QUESTIONS",
    "CROSS_THRESHOLDS",
    "PERSON_SCHEMA_VERSION",
    "_cross_basis",
    "build_person",
    "cue_lines",
    "cross_hypotheses",
    "cross_lines",
    "cross_repo",
    "vertical_lines",
    "vertical_row",
    "window_lines",
]
