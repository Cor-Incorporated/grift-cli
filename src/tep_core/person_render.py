"""Compact summary, table, CSV, and deduplicated detail renderers for `person-v1` (v1.1.0).

Pure functions from `person-v1` (and optional per-project `report-v2` actor reports)
to Markdown or CSV. Never mutates JSON or `grift verify` recomputation contracts.
Follows `docs/norms.md`: no scores, grades, rankings, or comparison vocabulary.
"""

from __future__ import annotations

import csv
import io
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from tep_core.feedback_sheet import render_feedback_sheet
from tep_core.patterns import PATTERNS, PAST_PATTERNS
from tep_core.person import (
    CROSS_HYPOTHESES,
    MIN_POOLED,
    cross_lines,
    vertical_lines,
)
from tep_core.self_view import HEADING_USE, USE_CAREER, USE_INTERVIEW, USE_REVIEW, USE_SHARE
from tep_core.trait_evidence import recorded_shallow
from tep_core.trait_profile import not_shown_reason, place_counts
from tep_core.trait_sections import actor_section
from tep_core.trait_tables import HEADINGS, LIMIT_NOTES, PLACE_NAMES, SECTION_TEXTS
from tep_core.usage_terms import LEVEL_SECTIONS, shown_sections, usage_terms_lines
from tep_core.v2_constants import SELECTIVITY_NOTICE_JA
from tep_core.workflow import STYLE_NAMES

SMALL_REPO_THRESHOLD = 20
DEFAULT_SUMMARY_TOP = 5

_SHORT_PLACE_NAMES: dict[str, str] = {
    "docs": "文書",
    "backend": "サーバー処理",
    "frontend": "画面",
    "data": "DB定義",
    "platform": "実行環境",
    "observability": "監視・ログ",
    "ci_cd": "CI/CD",
    "config": "設定",
    "test": "テスト",
    "generated_vendor": "自動生成",
    "other": "分類外",
}
_NON_SUBSTANTIVE_AREAS = frozenset({"test", "other", "generated_vendor"})


def _pct_int(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        return 0
    return int(
        (Decimal(numerator) * 100 / Decimal(denominator)).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )


def _fmt_int(value: int) -> str:
    return f"{int(value):,}"


def _period_text(first: str | None, last: str | None) -> str:
    if not first or not last:
        return "—"
    return f"{str(first)[:7]}〜{str(last)[:7]}"


def _pattern_label(pat: dict[str, Any]) -> str:
    key = str(pat.get("key") or "")
    area = PLACE_NAMES.get(str(pat.get("area") or ""), str(pat.get("area") or ""))
    table = PAST_PATTERNS if pat.get("recent_status") == "past_only" else PATTERNS
    tmpl = table.get(key)
    return tmpl.format(area=area) if tmpl else key


def _shallow_set(
    actor_reports: list[tuple[str, dict[str, Any]]] | None,
    extra_shallow: list[str] | None = None,
) -> set[str]:
    names: set[str] = set(extra_shallow or [])
    for name, report in actor_reports or []:
        if not isinstance(report, dict):
            continue
        prov = report.get("provenance")
        view = report.get("self_view")
        if (isinstance(prov, dict) and recorded_shallow(prov)) or (
            isinstance(view, dict) and not_shown_reason(view) == "shallow_history"
        ):
            names.add(str(name))
    return names


def _other_is_heavy(row: dict[str, Any], report: dict[str, Any] | None) -> bool:
    """True when unclassified (`other`) files are prominent for this project."""
    if not isinstance(report, dict):
        return False
    n, counts = place_counts(report.get("surface_profile") or {})
    if not n or not counts:
        return False
    other_c = counts.get("other", 0)
    if other_c <= 0:
        return False
    substantive_max = max(
        (c for name, c in counts.items() if name not in _NON_SUBSTANTIVE_AREAS),
        default=0,
    )
    return other_c >= substantive_max or other_c * 3 >= n


def _row_top_areas(
    row: dict[str, Any],
    report: dict[str, Any] | None = None,
    *,
    limit: int = 2,
    short: bool = True,
) -> tuple[str, bool]:
    """Top substantive work areas (excluding `other`/`test`), plus `*` when `other` is heavy."""
    commits = int(row.get("person_commits") or 0)
    names = _SHORT_PLACE_NAMES if short else PLACE_NAMES
    areas = [
        area
        for area in (row.get("areas") or [])
        if str(area.get("area") or "") not in _NON_SUBSTANTIVE_AREAS
        and int(area.get("person") or 0) > 0
    ]
    heavy_other = _other_is_heavy(row, report)
    if not areas:
        if heavy_other:
            return "分類外中心*", True
        return "—", False
    parts: list[str] = []
    for area in areas[:limit]:
        key = str(area.get("area") or "")
        label = names.get(key, key)
        cnt = int(area.get("person") or 0)
        if commits >= SMALL_REPO_THRESHOLD:
            parts.append(f"{label}({_pct_int(cnt, commits)}%)")
        else:
            parts.append(f"{label}({cnt}件)")
    text = ", ".join(parts)
    if heavy_other:
        text += "*"
    return text, heavy_other


def _row_tests_compact(row: dict[str, Any]) -> str:
    prod = int(row.get("production_commits") or 0)
    tested = row.get("production_with_tests")
    only = int(row.get("test_only_commits") or 0)
    if tested is None or prod <= 0:
        return f"単独 {only}件" if only > 0 else "未検出"
    if prod < MIN_POOLED:
        base = f"{int(tested)}/{prod}件"
    else:
        base = f"{_pct_int(int(tested), prod)}%"
    return f"{base} ({only}件)" if only > 0 else base


def _pooled_top_areas(rows: list[dict[str, Any]], *, limit: int = 3) -> list[tuple[str, int]]:
    totals: dict[str, int] = {}
    for row in rows:
        for area in row.get("areas") or []:
            key = str(area.get("area") or "")
            if key in _NON_SUBSTANTIVE_AREAS:
                continue
            totals[key] = totals.get(key, 0) + int(area.get("person") or 0)
    return sorted(totals.items(), key=lambda item: (-item[1], item[0]))[:limit]


def _total_test_only(rows: list[dict[str, Any]]) -> int:
    return sum(int(row.get("test_only_commits") or 0) for row in rows)


def _split_projects(
    rows: list[dict[str, Any]], shallow_names: set[str]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Partition into (major >=20 non-shallow, small <20 non-shallow, shallow)."""
    major: list[dict[str, Any]] = []
    small: list[dict[str, Any]] = []
    shallow: list[dict[str, Any]] = []
    for row in rows:
        name = str(row.get("project") or "")
        if name in shallow_names:
            shallow.append(row)
        elif int(row.get("person_commits") or 0) >= SMALL_REPO_THRESHOLD:
            major.append(row)
        else:
            small.append(row)
    major.sort(key=lambda r: (-int(r.get("person_commits") or 0), str(r.get("project") or "")))
    small.sort(key=lambda r: (-int(r.get("person_commits") or 0), str(r.get("project") or "")))
    shallow.sort(key=lambda r: str(r.get("project") or ""))
    return major, small, shallow


def _shallow_notice_line(shallow_names: list[str]) -> str:
    joined = ", ".join(shallow_names)
    return f"- 浅い clone のため集計対象外: {joined}（`git fetch --unshallow` で解消）"


def _minimal_caution_lines() -> list[str]:
    return [
        "## 読み方の注意",
        "- 本サマリは Git 履歴の観測集計であり、点数・優劣・合否の判定ではありません。",
        "- 未観測や 0 件は実績がないことを意味しません（非公開業務・設計・口頭レビュー等は履歴に写りません）。",
        "- 選択的開示の前提・利用規範・共有条件の詳細は `docs/norms.md` を参照してください。",
    ]


def _next_steps_lines() -> list[str]:
    return [
        "── 次のステップ ──────────────────────────────────────────────",
        "・全プロジェクトを表やファイルに出す : grift output                 （CSV/JSON/詳細MD: `grift output --help`）",
        "・機密を除いた統計を研究分布へ送る   : grift contribute --dry-run   （送信前に中身を確認。コード・パス・メール・実名は含みません。提供は `grift contribute`）",
    ]


def render_person_summary(
    canonical_id: str,
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
    top_n: int = DEFAULT_SUMMARY_TOP,
    skipped_count: int = 0,
    extra_shallow: list[str] | None = None,
    feedback_sheet: bool = False,
    feedback_all: bool = False,
) -> str:
    """Compact terminal-first summary (~35-65 lines) for `grift me` default output."""
    rows = [r for r in (person.get("projects") or []) if isinstance(r, dict)]
    report_by_project = {
        str(name): rep for name, rep in (actor_reports or []) if isinstance(rep, dict)
    }
    shallow_names = _shallow_set(actor_reports, extra_shallow)
    major, small, shallow_rows = _split_projects(rows, shallow_names)
    active_rows = [*major, *small]
    summary = person.get("cross_repo") or {}
    prov = person.get("provenance") or {}
    def_ver = prov.get("definition_version") or "—"

    total_repos = len(active_rows) if active_rows else len(rows)
    total_commits = sum(int(r.get("person_commits") or 0) for r in (active_rows or rows))
    period = _period_text(summary.get("first_date"), summary.get("last_date"))

    lines: list[str] = [
        f"# {canonical_id} の観測サマリ（対象: {total_repos} リポジトリ / 総変更: {_fmt_int(total_commits)} 件 / {period}）"
    ]
    sub_notes: list[str] = []
    if len(rows) >= 2:
        if major:
            folded: list[str] = []
            if small:
                folded.append(f"小規模 {len(small)} 件")
            if shallow_rows:
                folded.append(f"浅い clone {len(shallow_rows)} 件")
            if skipped_count:
                folded.append(f"スキップ {skipped_count} 件")
            tail = f"（{'・'.join(folded)}は折りたたみ）" if folded else ""
            sub_notes.append(
                f"変更 {SMALL_REPO_THRESHOLD} 件以上の主要 {len(major)} リポジトリを中心に集計{tail}"
            )
        elif shallow_rows or skipped_count:
            extra_parts = []
            if shallow_rows:
                extra_parts.append(f"浅い clone {len(shallow_rows)} 件")
            if skipped_count:
                extra_parts.append(f"スキップ {skipped_count} 件")
            sub_notes.append("・".join(extra_parts))
    sub_notes.append(f"定義版: {def_ver}")
    lines.append(f"  ※{' / '.join(sub_notes)}")
    lines.append("")

    # Section 1: Cross-repository tendencies & characteristics
    if len(rows) >= 2:
        lines.append("## 1. プロジェクト横断で見られる傾向・特性")
        patterns_src = person.get("patterns_across") or []
    else:
        lines.append("## 1. 観測された傾向・特性")
        patterns_src = (rows[0].get("patterns") or []) if rows else []

    fired_any = False
    for pat in patterns_src:
        if isinstance(pat, dict):
            lines.append(f"- {_pattern_label(pat)}")
            fired_any = True

    total_test_only = _total_test_only(active_rows or rows)
    pooled_prod = int(summary.get("pooled_production_commits") or 0)
    pooled_tested = summary.get("pooled_production_with_tests")
    test_rate_str = (
        f"合算テスト併修率 {_pct_int(int(pooled_tested), pooled_prod)}%（{int(pooled_tested):,}/{pooled_prod:,} 件・単独テスト {total_test_only:,} 件）"
        if pooled_tested is not None and pooled_prod >= MIN_POOLED
        else f"合算本番変更 {pooled_prod} 件（単独テスト {total_test_only} 件）"
    )

    if len(rows) >= 2:
        for key in person.get("cross_hypotheses") or []:
            label = CROSS_HYPOTHESES.get(str(key), str(key))
            if key == "tests_across_projects":
                lines.append(f"- {label} / {test_rate_str}")
            else:
                lines.append(f"- {label}")
            fired_any = True

    if not fired_any:
        lines.append(f"- 横断での定型傾向は閾値未満です（{test_rate_str}）。")
    elif "tests_across_projects" not in (person.get("cross_hypotheses") or []):
        lines.append(f"- 検証の集計: {test_rate_str}")

    top_areas = _pooled_top_areas(active_rows or rows, limit=3)
    if top_areas:
        area_text = "、".join(
            f"{_SHORT_PLACE_NAMES.get(k, k)}（{_fmt_int(v)}件）" for k, v in top_areas
        )
        lines.append(f"- 主な作業領域（上位 3 つ）: {area_text}")
    lines.append("")

    # Section 2: Key project excerpts
    ordered = [*major, *small]
    shown_rows = ordered[: max(1, top_n)] if ordered else []
    if len(ordered) > len(shown_rows):
        lines.append(
            f"## 2. 主要プロジェクト抜粋（上位 {len(shown_rows)} 件 / 全一覧は `grift output`）"
        )
    else:
        lines.append("## 2. 対象プロジェクト一覧")

    any_other_star = False
    if shown_rows:
        lines += [
            "| リポジトリ | 変更数 | 主な作業領域（上位2つ） | テスト併修(単独) | 期間 |",
            "|---|---:|---|---|---|",
        ]
        for row in shown_rows:
            pname = str(row.get("project") or "")
            area_str, has_star = _row_top_areas(row, report_by_project.get(pname), limit=2)
            any_other_star = any_other_star or has_star
            lines.append(
                f"| {pname} | {_fmt_int(int(row.get('person_commits') or 0))} | "
                f"{area_str} | {_row_tests_compact(row)} | "
                f"{_period_text(row.get('first_date'), row.get('last_date'))} |"
            )
    else:
        lines.append("（集計可能な通常履歴のプロジェクトがありません）")

    shown_names = {str(r.get("project") or "") for r in shown_rows}
    rem_major = [r for r in major if str(r.get("project") or "") not in shown_names]
    rem_small = [r for r in small if str(r.get("project") or "") not in shown_names]
    if rem_major or rem_small:
        rem_commits = sum(int(r.get("person_commits") or 0) for r in (*rem_major, *rem_small))
        parts: list[str] = []
        if rem_major:
            parts.append(f"主要 {len(rem_major)} 件")
        if rem_small:
            parts.append(f"小規模（{SMALL_REPO_THRESHOLD}件未満）{len(rem_small)} 件")
        lines.append(f"- ... ほか{'・'.join(parts)}（計 {_fmt_int(rem_commits)} 件の変更）")
    if any_other_star:
        lines.append("- `*` は分類規則外のファイルを含む変更が多いプロジェクトを示します。")
    if shallow_rows:
        lines.append(_shallow_notice_line([str(r.get("project") or "") for r in shallow_rows]))
    lines.append("")

    # Minimal caution & next steps
    lines.extend(_minimal_caution_lines())
    lines.append("")
    lines.extend(_next_steps_lines())

    if feedback_sheet:
        lines += [
            "",
            render_feedback_sheet(
                person,
                actor_reports=actor_reports,
                include_all=feedback_all,
            ).rstrip("\n"),
        ]

    return "\n".join(lines).rstrip("\n") + "\n"


def render_person_table(
    canonical_id: str,
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
    extra_shallow: list[str] | None = None,
) -> str:
    """Full comparison table across all targeted projects (`grift output --style table`)."""
    rows = [r for r in (person.get("projects") or []) if isinstance(r, dict)]
    report_by_project = {
        str(name): rep for name, rep in (actor_reports or []) if isinstance(rep, dict)
    }
    shallow_names = _shallow_set(actor_reports, extra_shallow)
    major, small, shallow_rows = _split_projects(rows, shallow_names)
    ordered = [*major, *small]
    summary = person.get("cross_repo") or {}
    prov = person.get("provenance") or {}
    period = _period_text(summary.get("first_date"), summary.get("last_date"))
    total_commits = sum(int(r.get("person_commits") or 0) for r in ordered)

    lines: list[str] = [
        f"# {canonical_id} のプロジェクト一覧表（対象: {len(ordered)} リポジトリ / 総変更: {_fmt_int(total_commits)} 件 / {period}）",
        f"  ※主要（{SMALL_REPO_THRESHOLD}件以上）{len(major)} 件・小規模（{SMALL_REPO_THRESHOLD}件未満）{len(small)} 件 / 定義版: {prov.get('definition_version') or '—'}",
        "",
        "| プロジェクト | 区分 | 主な言語 | 本人変更 / 全体 | 主な作業領域（上位2つ） | テスト併修（同一コミット） | 単独テスト変更 | 期間 | 履歴構造 |",
        "|---|---|---|---:|---|---|---:|---|---|",
    ]
    any_other_star = False
    for row in ordered:
        pname = str(row.get("project") or "")
        commits = int(row.get("person_commits") or 0)
        tier = "主要" if commits >= SMALL_REPO_THRESHOLD else "小規模"
        area_str, has_star = _row_top_areas(row, report_by_project.get(pname), limit=2)
        any_other_star = any_other_star or has_star
        prod = int(row.get("production_commits") or 0)
        tested = row.get("production_with_tests")
        if tested is None or prod <= 0:
            test_cell = "—"
        elif prod < MIN_POOLED:
            test_cell = f"{int(tested)}/{prod} 件（n<20）"
        else:
            test_cell = f"{_pct_int(int(tested), prod)}%（{int(tested)}/{prod} 件）"
        only = int(row.get("test_only_commits") or 0)
        style = STYLE_NAMES.get(str(row.get("integration_style")), "—")
        lines.append(
            f"| {pname} | {tier} | {row.get('main_language') or '—'} | "
            f"{commits} / {int(row.get('project_commits') or 0)} | {area_str} | "
            f"{test_cell} | {only} 件 | "
            f"{_period_text(row.get('first_date'), row.get('last_date'))} | {style} |"
        )
    lines.append("")
    if any_other_star:
        lines.append("- `*` は分類規則外のファイルを含む変更が多いプロジェクトを示します。")
    if shallow_rows:
        lines.append(_shallow_notice_line([str(r.get("project") or "") for r in shallow_rows]))
    lines.append(
        "- テスト集計注記: 「テスト併修（同一コミット）」は本番変更とテスト更新を同一コミットで行った割合です。"
        "別コミットでテストを追加する運用では「単独テスト変更」と併読してください。"
    )
    lines.append("")
    lines.extend(_minimal_caution_lines())
    return "\n".join(lines).rstrip("\n") + "\n"


def render_person_csv(
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
    extra_shallow: list[str] | None = None,
) -> str:
    """Export all targeted projects as UTF-8 CSV (`grift output --format csv`)."""
    rows = [r for r in (person.get("projects") or []) if isinstance(r, dict)]
    report_by_project = {
        str(name): rep for name, rep in (actor_reports or []) if isinstance(rep, dict)
    }
    shallow_names = _shallow_set(actor_reports, extra_shallow)
    major, small, shallow_rows = _split_projects(rows, shallow_names)

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "project",
            "tier",
            "main_language",
            "person_commits",
            "project_commits",
            "production_commits",
            "production_with_tests",
            "test_cochange_pct",
            "test_only_commits",
            "top_areas",
            "first_date",
            "last_date",
            "active_months",
            "integration_style",
            "shallow",
        ]
    )
    for row in (*major, *small, *shallow_rows):
        pname = str(row.get("project") or "")
        is_shallow = pname in shallow_names
        commits = int(row.get("person_commits") or 0)
        tier = (
            "shallow" if is_shallow else ("major" if commits >= SMALL_REPO_THRESHOLD else "small")
        )
        prod = int(row.get("production_commits") or 0)
        tested = row.get("production_with_tests")
        pct = (
            str(_pct_int(int(tested), prod)) if (tested is not None and prod >= MIN_POOLED) else ""
        )
        area_str, _star = _row_top_areas(row, report_by_project.get(pname), limit=2)
        writer.writerow(
            [
                pname,
                tier,
                row.get("main_language") or "",
                commits,
                int(row.get("project_commits") or 0),
                prod,
                "" if tested is None else int(tested),
                pct,
                int(row.get("test_only_commits") or 0),
                area_str,
                row.get("first_date") or "",
                row.get("last_date") or "",
                "" if row.get("active_months") is None else int(row.get("active_months")),
                row.get("integration_style") or "",
                "true" if is_shallow else "false",
            ]
        )
    return buf.getvalue()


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
    "DEFAULT_SUMMARY_TOP",
    "SMALL_REPO_THRESHOLD",
    "person_from_actor_report",
    "render_person_csv",
    "render_person_detail",
    "render_person_summary",
    "render_person_table",
]
