"""Detailed person report rendering (single deduplicated boilerplate) and `--from` adapter."""

from __future__ import annotations

from typing import Any

from tep_core.feedback_sheet import render_feedback_sheet
from tep_core.person import MIN_POOLED, cross_lines, vertical_lines
from tep_core.person_render import (
    SMALL_REPO_THRESHOLD,
    _period_text,
    _row_tests_compact,
    _row_top_areas,
    _shallow_notice_line,
    _shallow_set,
    _split_projects,
)
from tep_core.self_view import HEADING_USE, USE_CAREER, USE_INTERVIEW, USE_REVIEW, USE_SHARE
from tep_core.trait_profile import not_shown_reason, place_counts
from tep_core.trait_sections import actor_section
from tep_core.trait_tables import HEADINGS, LIMIT_NOTES, SECTION_TEXTS
from tep_core.usage_terms import LEVEL_SECTIONS, shown_sections, usage_terms_lines
from tep_core.v2_constants import SELECTIVITY_NOTICE_JA


def _demote_lines(lines: list[str], project: str) -> list[str]:
    body = lines[1:] if lines and lines[0].startswith("# ") else lines
    return [f"## {project}", *[("#" + line if line.startswith("#") else line) for line in body]]


def _shared_detail_boilerplate(
    person: dict[str, Any],
    actor_reports: list[tuple[str, dict[str, Any]]] | None,
) -> list[str]:
    """Document-level boilerplate emitted once at the end of detail mode."""
    prov = person.get("provenance") or {}
    first_report = actor_reports[0][1] if actor_reports else None
    lines: list[str] = [
        HEADING_USE,
        "",
        USE_REVIEW,
        USE_CAREER,
        USE_INTERVIEW,
        USE_SHARE,
        "",
        HEADINGS["unseen"],
        "",
        f"- {SECTION_TEXTS['unseen_always']}",
        f"- {SELECTIVITY_NOTICE_JA}",
        "",
        HEADINGS["limits"],
        "",
        *(
            f"- {LIMIT_NOTES[key]}"
            for key in ("places", "rhythm", "p90", "tests", "own_work", "verify")
        ),
        "",
    ]
    if isinstance(first_report, dict):
        lines.extend(usage_terms_lines(first_report))
        level = str((first_report.get("usage_terms") or {}).get("disclosure_level") or "full")
        if level == "full":
            lines.append(
                "- 開示レベルが `full` のため、JSON（`--format json`）には全観測が残ります。"
            )
        else:
            lines.append(
                f"- 開示レベルが `{level}` のため、非開示の観測は JSON でも "
                "`not_observed`（`withheld_by_disclosure_level`）へ置換されます。"
            )
        lines.append("")
    lines += [
        "## 再現情報（全体共通）",
        f"- 定義版: {prov.get('definition_version') or '—'}",
        "- 受け取った人は、JSON とリポジトリから `grift verify` で計算し直せます。",
        "",
    ]
    return lines


def _small_projects_table(small_rows: list[dict[str, Any]]) -> list[str]:
    lines = [
        f"## 小規模プロジェクト一覧（変更 {SMALL_REPO_THRESHOLD} 件未満: {len(small_rows)} 件）",
        "",
        "変更件数が 20 件未満のため個別セクション展開を省略しています（個別展開は `--include-small-details`）。",
        "",
        "| プロジェクト | 主な言語 | 本人変更 / 全体 | 主な作業領域 | 期間 | テスト併修(単独) |",
        "|---|---|---:|---|---|---|",
    ]
    for row in small_rows:
        area_str, _star = _row_top_areas(row, None, limit=2)
        lines.append(
            f"| {row.get('project')} | {row.get('main_language') or '—'} | "
            f"{int(row.get('person_commits') or 0)} / {int(row.get('project_commits') or 0)} | "
            f"{area_str} | {_period_text(row.get('first_date'), row.get('last_date'))} | "
            f"{_row_tests_compact(row)} |"
        )
    lines.append("")
    return lines


def render_person_detail(
    canonical_id: str,
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
    include_small_details: bool = False,
    feedback_sheet: bool = False,
    feedback_all: bool = False,
    extra_shallow: list[str] | None = None,
) -> str:
    """Detailed report with document-level deduplicated boilerplate and small-repo collapsing."""
    rows = [r for r in (person.get("projects") or []) if isinstance(r, dict)]
    report_by_project = {
        str(name): rep for name, rep in (actor_reports or []) if isinstance(rep, dict)
    }
    shallow_names = _shallow_set(actor_reports, extra_shallow)
    major, small, shallow_rows = _split_projects(rows, shallow_names)

    lines: list[str] = [f"# `{canonical_id}` の詳細記録（{len(rows)} つのプロジェクト）", ""]
    if len(rows) >= 2:
        lines += cross_lines(person)
    vertical_person = (
        {**person, "projects": major}
        if (not include_small_details and len(rows) >= 2 and major)
        else person
    )
    lines += vertical_lines(vertical_person)

    if shallow_rows:
        lines += [
            "## 浅い clone による除外注記",
            "",
            _shallow_notice_line([str(r.get("project") or "") for r in shallow_rows]),
            "",
        ]

    expand_rows = [*major, *small] if (include_small_details or len(rows) == 1) else major
    for row in expand_rows:
        pname = str(row.get("project") or "")
        report = report_by_project.get(pname)
        if report is None:
            continue
        visible = set(shown_sections((report.get("usage_terms") or {}).get("disclosure_level")))
        view = {**report, **{name: {} for name in LEVEL_SECTIONS["full"] if name not in visible}}
        if not_shown_reason(view) == "shallow_history":
            continue
        sec_lines = actor_section(view, include_boilerplate=False)
        lines += [*_demote_lines(sec_lines, pname), ""]

    if small and not include_small_details and len(rows) >= 2:
        lines += _small_projects_table(small)

    lines += _shared_detail_boilerplate(person, actor_reports)

    if feedback_sheet:
        lines += [
            render_feedback_sheet(
                person,
                actor_reports=actor_reports,
                include_all=feedback_all,
            ).rstrip("\n"),
            "",
        ]

    return "\n".join(lines).rstrip("\n") + "\n"


def person_from_actor_report(report: dict[str, Any]) -> dict[str, Any]:
    """Build a minimal `person-v1` view when `--from` is given a single `report-v2` actor JSON."""
    prov = report.get("provenance") or {}
    subj = report.get("subject") or {}
    cid = str(subj.get("canonical_id") or "actor")
    repo_name = str((report.get("repository") or {}).get("name") or "repository")
    n, counts = place_counts(report.get("surface_profile") or {})
    areas = [
        {"area": k, "person": v, "project": v}
        for k, v in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        if v > 0
    ]
    ver = report.get("verification_profile") or {}
    ptc = ver.get("production_test_cochange") or {}
    prod = int(ptc.get("population") or 0) if ptc.get("kind") == "observed" else 0
    tested = int(ptc.get("cochanged") or 0) if ptc.get("kind") == "observed" else None
    t_only = ver.get("test_only_commits") or {}
    only = int(t_only.get("value") or 0) if t_only.get("kind") == "observed" else 0
    commits = int(n or 0)
    row = {
        "project": repo_name,
        "analyzed_commit_sha": prov.get("analyzed_commit_sha"),
        "main_language": None,
        "person_commits": commits,
        "project_commits": commits,
        "areas": areas,
        "production_commits": prod,
        "production_with_tests": tested,
        "test_only_commits": only,
        "change_granularity": report.get("change_granularity"),
        "first_date": None,
        "last_date": prov.get("observation_date"),
        "active_months": None,
        "integration_style": None,
        "timeline": {},
        "patterns": [],
    }
    return {
        "schema_version": "person-v1",
        "subject": {"canonical_id": cid},
        "provenance": prov,
        "scope": {"mode": "this", "projects_counted": 1},
        "window": {},
        "projects": [row],
        "cross_repo": {
            "projects": 1,
            "projects_with_production_changes": 1 if prod > 0 else 0,
            "person_commits": commits,
            "first_date": None,
            "last_date": prov.get("observation_date"),
            "longest_project_span_days": 0,
            "sustained_projects": [],
            "pooled_production_commits": prod,
            "pooled_production_with_tests": tested if prod >= MIN_POOLED else None,
            "main_languages": [],
        },
        "cross_hypotheses": [],
        "timeline_across": {},
        "patterns_across": [],
    }


__all__ = [
    "person_from_actor_report",
    "render_person_detail",
]
