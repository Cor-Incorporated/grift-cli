"""Compact factsheet summary, table, CSV, and detail helpers for `person-v1` (v1.1.1).

Pure functions from `person-v1` (and optional per-project `report-v2` actor reports)
to Markdown or CSV. Never mutates JSON or `grift verify` recomputation contracts.
Follows the TEP norms: no scores, grades, rankings, or comparison vocabulary.
"""

from __future__ import annotations

import csv
import io
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from tep_core.feedback_sheet import render_feedback_sheet
from tep_core.patterns import (
    PAST_PATTERNS,
    PATTERNS,
    QUESTIONS as PATTERN_QUESTIONS,
    thresholds_text as pattern_thresholds_text,
)
from tep_core.person import (
    CROSS_HYPOTHESES,
    CROSS_QUESTIONS,
    CROSS_THRESHOLDS,
    MIN_POOLED,
    _cross_basis,
)
from tep_core.reference import REFERENCE_VERSION, load_distributions
from tep_core.trait_evidence import recorded_shallow
from tep_core.trait_hypotheses import extract_timeline_hypotheses
from tep_core.trait_profile import not_shown_reason, place_counts
from tep_core.trait_tables import PLACE_NAMES
from tep_core.usage_terms import NORMS_URL
from tep_core.workflow import STYLE_NAMES

SMALL_REPO_THRESHOLD = 20
DEFAULT_SUMMARY_TOP = 5
MAX_SUMMARY_TRAITS = 6
MAX_SUMMARY_QUESTIONS = 3

# Public corpus (v2026.11, 117 repos, repo-level scope):
# Group A (public OSS with verification culture, n=18) median test_cochange = 0.2379
# verbatim from `corpus/DISCRIMINANT-v2026.11.md`.
_CORPUS_TOTAL_REPOS = 117
_CORPUS_GROUP_A_MEDIAN = 0.2379
_CORPUS_GROUP_A_N = 18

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
_SHORT_STYLE_NAMES: dict[str, str] = {
    "merge_commits": "merge",
    "squash_on_forge": "squash",
    "linear": "linear",
    "no_changes": "—",
}
_NON_SUBSTANTIVE_AREAS = frozenset({"test", "other", "generated_vendor"})

_FUNNEL_LABELS: tuple[tuple[str, str], ...] = (
    ("merge_commits", "merge"),
    ("vendor_generated", "生成物・vendor"),
    ("fork_or_template", "fork・テンプレート由来"),
    ("bot_commits", "bot"),
    ("dup_patches", "リポ間重複差分"),
    ("out_of_window", "期間外"),
    ("empty_no_files", "ファイル変更なし等"),
    ("shallow_excluded", "浅い clone 対象外"),
)


def _pct_int(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        return 0
    return int(
        (Decimal(numerator) * 100 / Decimal(denominator)).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )


def _ratio_pct_int(value: float) -> int:
    return int((Decimal(str(value)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _fmt_int(value: int) -> str:
    return f"{int(value):,}"


def _fmt_num(value: float | int) -> str:
    f = float(value)
    if f.is_integer():
        return f"{int(f):,}"
    return f"{f:.1f}"


def _period_text(first: str | None, last: str | None) -> str:
    if not first or not last:
        return "—"
    return f"{str(first)[:7]}〜{str(last)[:7]}"


def _compact_period(first: str | None, last: str | None) -> str:
    if not first or not last:
        return ""
    a, b = str(first)[2:7], str(last)[2:7]
    return a if a == b else f"{a}..{b}"


def _interpolate_decile_grid(deciles: list[float], fraction: float) -> float:
    """Linearly interpolate a quantile from `distributions.json`'s 10-point `q/9` grid."""
    if not deciles:
        return 0.0
    if len(deciles) == 1:
        return float(deciles[0])
    pos = fraction * (len(deciles) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(deciles) - 1)
    weight = pos - lo
    return float(deciles[lo]) + (float(deciles[hi]) - float(deciles[lo])) * weight


def _test_cochange_corpus_reference_line() -> str | None:
    """Repo-level public corpus benchmark line without comparison/ranking vocabulary."""
    dist = load_distributions(REFERENCE_VERSION)
    metric = (dist.get("metrics") or {}).get("test_cochange") or {}
    deciles = metric.get("deciles")
    n = metric.get("n")
    if not isinstance(deciles, list) or len(deciles) < 2 or not isinstance(n, int):
        return None
    sources = dist.get("sources") or {}
    total_repos = (
        sum(int(v) for v in sources.values() if isinstance(v, int))
        if isinstance(sources, dict) and sources
        else _CORPUS_TOTAL_REPOS
    )
    q1 = _ratio_pct_int(_interpolate_decile_grid(deciles, 0.25))
    med = _ratio_pct_int(_interpolate_decile_grid(deciles, 0.50))
    q3 = _ratio_pct_int(_interpolate_decile_grid(deciles, 0.75))
    group_a_med = _ratio_pct_int(_CORPUS_GROUP_A_MEDIAN)
    ver = str(dist.get("version") or REFERENCE_VERSION)
    return (
        f"  - 公開検証データ参考値（repo単位・{ver}・{total_repos}件中計測対象{n}件）: "
        f"全体中央値 {med}%（四分位範囲 {q1}〜{q3}%） / "
        f"検証文化のある公開OSS群（A群, n={_CORPUS_GROUP_A_N}）中央値 {group_a_med}%"
    )


def _pattern_label(pat: dict[str, Any]) -> str:
    key = str(pat.get("key") or "")
    area = PLACE_NAMES.get(str(pat.get("area") or ""), str(pat.get("area") or ""))
    table = PAST_PATTERNS if pat.get("recent_status") == "past_only" else PATTERNS
    tmpl = table.get(key)
    label = tmpl.format(area=area) if tmpl else key
    support = pat.get("support")
    window = pat.get("recent_window")
    if (
        isinstance(support, dict)
        and isinstance(window, dict)
        and "recent" in support
        and int(support.get("recent") or 0) == 0
        and "過去期間の記録" not in label
    ):
        label = f"{label}（過去期間の記録 / 直近1年該当なし）"
    return label


def _pattern_recency(pat: dict[str, Any]) -> str:
    support = pat.get("support")
    window = pat.get("recent_window")
    if not isinstance(support, dict):
        return ""
    if isinstance(window, dict) and "recent" in support and support.get("n"):
        recent = int(support["recent"])
        total = int(support["n"])
        return f"直近1年: {recent}/{total} 件（{_pct_int(recent, total)}%）"
    if support.get("first") and support.get("last"):
        return f"期間: {str(support['first'])[:7]}〜{str(support['last'])[:7]}"
    return ""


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
    """Leading substantive work areas (excluding `other`/`test`), plus `*` when `other` is heavy."""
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
        return f"単独{only}" if only > 0 else "—"
    if prod < MIN_POOLED:
        base = f"{int(tested)}/{prod}"
    else:
        base = f"{_pct_int(int(tested), prod)}%"
    return f"{base}(+{only})" if only > 0 else base


def _extract_granularity(row: dict[str, Any], report: dict[str, Any] | None = None) -> dict[str, Any] | None:
    gran = (
        row.get("change_granularity")
        or (row.get("timeline") or {}).get("change_granularity")
        or (report.get("change_granularity") if isinstance(report, dict) else None)
    )
    return gran if isinstance(gran, dict) and gran.get("kind") == "observed" else None


def _row_granularity_and_modify(row: dict[str, Any], report: dict[str, Any] | None = None) -> str:
    gran = _extract_granularity(row, report)
    if gran is None:
        return "—"
    lc = gran.get("lines_changed") or {}
    fc = gran.get("files_changed") or {}
    if lc.get("kind") == "observed" and fc.get("kind") == "observed":
        gran_part = f"{_fmt_num(lc['median'])}行・{_fmt_num(fc['median'])}file"
    elif fc.get("kind") == "observed":
        gran_part = f"{_fmt_num(fc['median'])}file"
    else:
        pop = gran.get("population")
        gran_part = f"n={pop}" if isinstance(pop, int) and pop < MIN_POOLED else "—"

    mode = gran.get("file_change_mode") or {}
    mod_part = ""
    if mode.get("kind") == "observed":
        denom = int(mode.get("denominator") or 0)
        mod_cnt = mode.get("modify_existing_commits")
        if denom > 0 and isinstance(mod_cnt, int):
            if denom >= MIN_POOLED:
                mod_part = f"改修{_pct_int(mod_cnt, denom)}%"
            else:
                mod_part = f"改修{mod_cnt}/{denom}"
    if gran_part != "—" and mod_part:
        return f"{gran_part} / {mod_part}"
    return gran_part if gran_part != "—" else (mod_part or "—")


def _row_granularity_table_cells(
    row: dict[str, Any], report: dict[str, Any] | None = None
) -> tuple[str, str]:
    """Detailed table cells: (granularity median/IQR, existing-modify / new-add rate)."""
    gran = _extract_granularity(row, report)
    if gran is None:
        return "—", "—"
    lc = gran.get("lines_changed") or {}
    fc = gran.get("files_changed") or {}
    if lc.get("kind") == "observed" and fc.get("kind") == "observed":
        gran_cell = (
            f"{_fmt_num(lc['median'])}行 (IQR {_fmt_num(lc['iqr'])}) / "
            f"{_fmt_num(fc['median'])}file (IQR {_fmt_num(fc['iqr'])})"
        )
    elif fc.get("kind") == "observed":
        gran_cell = f"{_fmt_num(fc['median'])}file (IQR {_fmt_num(fc['iqr'])})"
    else:
        pop = gran.get("population")
        gran_cell = f"n={pop}（n<{MIN_POOLED}）" if isinstance(pop, int) and pop < MIN_POOLED else "—"

    mode = gran.get("file_change_mode") or {}
    mode_cell = "—"
    if mode.get("kind") == "observed":
        denom = int(mode.get("denominator") or 0)
        mod_cnt = mode.get("modify_existing_commits")
        new_cnt = mode.get("new_file_commits")
        if denom > 0 and isinstance(mod_cnt, int) and isinstance(new_cnt, int):
            if denom >= MIN_POOLED:
                mode_cell = f"改修 {_pct_int(mod_cnt, denom)}% / 新規 {_pct_int(new_cnt, denom)}%"
            else:
                mode_cell = f"改修 {mod_cnt}/{denom} 件 / 新規 {new_cnt}/{denom} 件（n<{MIN_POOLED}）"
    return gran_cell, mode_cell


def _row_granularity_csv_values(
    row: dict[str, Any], report: dict[str, Any] | None = None
) -> list[str | int]:
    """CSV fields matching ADR-0007 (empty rate/median/IQR when n < 20)."""
    gran = _extract_granularity(row, report)
    if gran is None:
        return ["", "", "", "", "", "", "", "", ""]
    lc = gran.get("lines_changed") or {}
    fc = gran.get("files_changed") or {}
    lines_med = _fmt_num(lc["median"]) if lc.get("kind") == "observed" else ""
    lines_iqr = _fmt_num(lc["iqr"]) if lc.get("kind") == "observed" else ""
    files_med = _fmt_num(fc["median"]) if fc.get("kind") == "observed" else ""
    files_iqr = _fmt_num(fc["iqr"]) if fc.get("kind") == "observed" else ""

    mode = gran.get("file_change_mode") or {}
    denom_val: str | int = ""
    mod_val: str | int = ""
    mod_pct = ""
    new_val: str | int = ""
    new_pct = ""
    if mode.get("kind") == "observed":
        denom = int(mode.get("denominator") or 0)
        mod_cnt = mode.get("modify_existing_commits")
        new_cnt = mode.get("new_file_commits")
        denom_val = denom
        if isinstance(mod_cnt, int):
            mod_val = mod_cnt
            if denom >= MIN_POOLED:
                mod_pct = str(_pct_int(mod_cnt, denom))
        if isinstance(new_cnt, int):
            new_val = new_cnt
            if denom >= MIN_POOLED:
                new_pct = str(_pct_int(new_cnt, denom))
    return [
        lines_med,
        lines_iqr,
        files_med,
        files_iqr,
        denom_val,
        mod_val,
        mod_pct,
        new_val,
        new_pct,
    ]


def _pooled_top_areas(rows: list[dict[str, Any]], *, limit: int = 3) -> list[tuple[str, int]]:
    totals: dict[str, int] = {}
    for row in rows:
        for area in row.get("areas") or []:
            key = str(area.get("area") or "")
            if key in _NON_SUBSTANTIVE_AREAS:
                continue
            totals[key] = totals.get(key, 0) + int(area.get("person") or 0)
    return sorted(totals.items(), key=lambda item: (-item[1], item[0]))[:limit]


def _pooled_languages(rows: list[dict[str, Any]], *, limit: int = 5) -> list[str]:
    totals: dict[str, int] = {}
    for row in rows:
        lang = row.get("main_language")
        if lang:
            key = str(lang)
            totals[key] = totals.get(key, 0) + int(row.get("person_commits") or 0)
    ordered = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    return [lang for lang, _count in ordered[:limit]]


def _total_test_only(rows: list[dict[str, Any]]) -> int:
    return sum(int(row.get("test_only_commits") or 0) for row in rows)


def _pooled_test_counts(rows: list[dict[str, Any]]) -> tuple[int, int, int]:
    prod = sum(
        int(row.get("production_commits") or 0)
        for row in rows
        if row.get("production_with_tests") is not None
    )
    tested = sum(int(row.get("production_with_tests") or 0) for row in rows)
    only = _total_test_only(rows)
    return prod, tested, only


def _pooled_rework(
    person: dict[str, Any],
    active_rows: list[dict[str, Any]],
    report_by_project: dict[str, dict[str, Any]],
) -> tuple[int, int, int]:
    recorded = person.get("rework_pooled")
    if isinstance(recorded, dict) and isinstance(recorded.get("population"), int):
        return (
            int(recorded.get("population") or 0),
            int(recorded.get("corrective_commits") or 0),
            int(recorded.get("retouch_commits") or 0),
        )
    pop_total = 0
    corr_total = 0
    ret_total = 0
    for row in active_rows:
        rep = report_by_project.get(str(row.get("project") or ""))
        if not isinstance(rep, dict):
            continue
        rw = rep.get("rework")
        if not isinstance(rw, dict) or rw.get("kind") != "observed":
            continue
        corr = rw.get("corrective_rework_rate") or {}
        ret = rw.get("path_retouch_rate") or {}
        pop = corr.get("population")
        c_cnt = corr.get("corrective_commits")
        r_cnt = ret.get("retouch_commits")
        if (
            isinstance(pop, int)
            and not isinstance(pop, bool)
            and isinstance(c_cnt, int)
            and not isinstance(c_cnt, bool)
            and isinstance(r_cnt, int)
            and not isinstance(r_cnt, bool)
        ):
            pop_total += pop
            corr_total += c_cnt
            ret_total += r_cnt
    return pop_total, corr_total, ret_total


def _pooled_granularity(
    person: dict[str, Any],
    active_rows: list[dict[str, Any]],
    report_by_project: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    if len(active_rows) == 1:
        row = active_rows[0]
        rep = report_by_project.get(str(row.get("project") or ""))
        gran = (
            row.get("change_granularity")
            or (row.get("timeline") or {}).get("change_granularity")
            or (rep.get("change_granularity") if isinstance(rep, dict) else None)
        )
        return gran if isinstance(gran, dict) else None
    across = (person.get("timeline_across") or {}).get("change_granularity")
    if isinstance(across, dict):
        return across
    return None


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
        "- 本サマリは Git 履歴の観測集計であり、点数・合否の判定ではありません。",
        "- 未観測や 0 件は実績がないことを意味しません（非公開業務・設計・口頭レビュー等は履歴に写りません）。",
        f"- 選択的開示の前提・利用規範・共有条件の詳細は {NORMS_URL} を参照してください。",
    ]


def _next_steps_lines() -> list[str]:
    return [
        "── 次のステップ ──────────────────────────────────────────────",
        "・全プロジェクトを表やファイルに出す : grift output                 （CSV/JSON/詳細MD: `grift output --help`）",
        "・機密を除いた統計を研究データへ送る : grift contribute --dry-run   （送信前に中身を確認。コード・パス・メール・実名は含みません。提供は `grift contribute`）",
    ]


def _funnel_line(
    person: dict[str, Any],
    active_rows: list[dict[str, Any]],
    shallow_rows: list[dict[str, Any]],
) -> str:
    recorded = person.get("funnel")
    if isinstance(recorded, dict) and isinstance(recorded.get("raw_commits"), int):
        raw = int(recorded["raw_commits"])
        net = int(recorded.get("net_commits") or 0)
        parts = [
            f"{label} {_fmt_int(int(recorded[key]))} 件"
            for key, label in _FUNNEL_LABELS
            if int(recorded.get(key) or 0) > 0
        ]
    else:
        net = sum(int(r.get("person_commits") or 0) for r in active_rows)
        shallow_cnt = sum(int(r.get("person_commits") or 0) for r in shallow_rows)
        merges = sum(
            int((r.get("timeline") or {}).get("merge_commits") or 0)
            for r in (*active_rows, *shallow_rows)
        )
        dup = sum(
            int((r.get("copy_checks") or {}).get("same_patch_as_others") or 0)
            for r in (*active_rows, *shallow_rows)
        )
        raw = net + shallow_cnt + merges + dup
        fallback_counts = {
            "merge_commits": merges,
            "dup_patches": dup,
            "shallow_excluded": shallow_cnt,
        }
        parts = [
            f"{label} {_fmt_int(fallback_counts[key])} 件"
            for key, label in _FUNNEL_LABELS
            if fallback_counts.get(key, 0) > 0
        ]
    detail = f"除外: {' / '.join(parts)}" if parts else "除外なし"
    return f"集計内訳: 検出 {_fmt_int(raw)} commit → 本人実変更 {_fmt_int(net)} 件（{detail}）"


def _summary_header_lines(
    canonical_id: str,
    person: dict[str, Any],
    rows: list[dict[str, Any]],
    major: list[dict[str, Any]],
    small: list[dict[str, Any]],
    shallow_rows: list[dict[str, Any]],
    *,
    summary: dict[str, Any],
    def_ver: str,
    skipped_count: int,
) -> list[str]:
    active_rows = [*major, *small]
    total_repos = len(active_rows) if active_rows else len(rows)
    total_commits = sum(int(r.get("person_commits") or 0) for r in (active_rows or rows))
    period = _period_text(summary.get("first_date"), summary.get("last_date"))
    lines = [
        f"# {canonical_id} の観測サマリ（対象: {total_repos} リポジトリ / 実変更: {_fmt_int(total_commits)} 件 / {period}）",
        _funnel_line(person, active_rows, shallow_rows),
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
    return lines


def _summary_overview_lines(
    person: dict[str, Any],
    active_rows: list[dict[str, Any]],
    report_by_project: dict[str, dict[str, Any]],
) -> list[str]:
    lines = ["## 1. 開発実績・スタイルの要約"]
    net_commits = sum(int(r.get("person_commits") or 0) for r in active_rows)
    langs = _pooled_languages(active_rows, limit=5)
    areas = _pooled_top_areas(active_rows, limit=3)
    lang_str = "・".join(langs) if langs else "—"
    if areas:
        area_parts = [
            f"{_SHORT_PLACE_NAMES.get(k, k)}（{_fmt_int(v)}件・{_pct_int(v, net_commits)}%）"
            if net_commits >= SMALL_REPO_THRESHOLD
            else f"{_SHORT_PLACE_NAMES.get(k, k)}（{_fmt_int(v)}件）"
            for k, v in areas
        ]
        area_str = "、".join(area_parts)
    else:
        area_str = "分類規則外または未分類中心"
    lines.append(f"- 主な言語・作業領域: {lang_str} / {area_str}")

    prod, tested, only = _pooled_test_counts(active_rows)
    if prod >= MIN_POOLED:
        lines.append(
            f"- テストと検証: 同一コミット併修 {_pct_int(tested, prod)}%"
            f"（{_fmt_int(tested)}/{_fmt_int(prod)} 件）・単独テスト {_fmt_int(only)} 件"
        )
        ref_line = _test_cochange_corpus_reference_line()
        if ref_line:
            lines.append(ref_line)
    else:
        lines.append(
            f"- テストと検証: 本番変更 {_fmt_int(prod)} 件中 同一コミット併修 {_fmt_int(tested)} 件"
            f"（母数{MIN_POOLED}未満のため率非表示）・単独テスト {_fmt_int(only)} 件"
        )

    style_parts: list[str] = []
    gran = _pooled_granularity(person, active_rows, report_by_project)
    if isinstance(gran, dict) and gran.get("kind") == "observed":
        lc = gran.get("lines_changed") or {}
        fc = gran.get("files_changed") or {}
        if lc.get("kind") == "observed" and fc.get("kind") == "observed":
            style_parts.append(
                f"中央値 {_fmt_num(lc['median'])} 行（IQR {_fmt_num(lc['iqr'])}）・"
                f"{_fmt_num(fc['median'])} file（IQR {_fmt_num(fc['iqr'])}）"
            )
        elif fc.get("kind") == "observed":
            style_parts.append(f"中央値 {_fmt_num(fc['median'])} file（IQR {_fmt_num(fc['iqr'])}）")
        mode = gran.get("file_change_mode") or {}
        if mode.get("kind") == "observed":
            denom = int(mode.get("denominator") or 0)
            mod_cnt = mode.get("modify_existing_commits")
            new_cnt = mode.get("new_file_commits")
            if denom >= MIN_POOLED and isinstance(mod_cnt, int) and isinstance(new_cnt, int):
                style_parts.append(
                    f"既存改修 {_pct_int(mod_cnt, denom)}%・新規追加 {_pct_int(new_cnt, denom)}%"
                )
            elif denom > 0 and isinstance(mod_cnt, int) and isinstance(new_cnt, int):
                style_parts.append(f"既存改修 {mod_cnt}/{denom} 件・新規追加 {new_cnt}/{denom} 件")

    rw_pop, rw_corr, rw_ret = _pooled_rework(person, active_rows, report_by_project)
    if rw_pop >= MIN_POOLED:
        style_parts.append(
            f"21日内fix更新 {_pct_int(rw_corr, rw_pop)}%・再編集（磨き直し）{_pct_int(rw_ret, rw_pop)}%"
            f"（n={_fmt_int(rw_pop)}）"
        )
    if style_parts:
        lines.append(f"- 変更粒度・改修傾向: {' | '.join(style_parts)}")
    lines.append("")
    return lines


def _compact_cross_basis(key: str, person: dict[str, Any]) -> tuple[str, int]:
    """Summary-friendly cross-repo basis that avoids dumping 150+ project names on one line."""
    basis, n = _cross_basis(key, person)
    if key != "many_projects":
        return basis, n
    summary = person.get("cross_repo") or {}
    rows = [
        r
        for r in (person.get("projects") or [])
        if isinstance(r, dict) and int(r.get("production_commits") or 0) > 0
    ]
    if len(rows) <= 6:
        return basis, n
    rows.sort(key=lambda r: (-int(r.get("production_commits") or 0), str(r.get("project") or "")))
    head = "・".join(str(r.get("project") or "") for r in rows[:5])
    rest = len(rows) - 5
    pooled = int(summary.get("pooled_production_commits") or 0)
    return (
        f"本番コード変更プロジェクト {summary.get('projects_with_production_changes', len(rows))} 件"
        f"（{head} ほか {rest} 件） / 合算本番変更 {_fmt_int(pooled)} 件",
        n,
    )


def _collect_trait_entries(
    person: dict[str, Any],
    rows: list[dict[str, Any]],
    report_by_project: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Collect structured trait entries in deterministic fixed axis order."""
    entries: list[dict[str, Any]] = []
    pat_thresholds = pattern_thresholds_text()

    if len(rows) >= 2:
        for pat in person.get("patterns_across") or []:
            if not isinstance(pat, dict):
                continue
            key = str(pat.get("key") or "")
            area = PLACE_NAMES.get(str(pat.get("area") or ""), str(pat.get("area") or ""))
            entries.append(
                {
                    "label": _pattern_label(pat),
                    "basis": str(pat.get("evidence") or ""),
                    "n": int(pat.get("n") or 0),
                    "recency": _pattern_recency(pat),
                    "threshold": pat_thresholds.get(key, ""),
                    "question": PATTERN_QUESTIONS.get(key, "").format(area=area),
                }
            )
        for key in person.get("cross_hypotheses") or []:
            basis, n = _compact_cross_basis(str(key), person)
            entries.append(
                {
                    "label": CROSS_HYPOTHESES.get(str(key), str(key)),
                    "basis": basis,
                    "n": int(n),
                    "recency": "",
                    "threshold": CROSS_THRESHOLDS.get(str(key), ""),
                    "question": CROSS_QUESTIONS.get(str(key), ""),
                }
            )
        return entries

    if not rows:
        return entries

    row0 = rows[0]
    for pat in row0.get("patterns") or []:
        if not isinstance(pat, dict):
            continue
        key = str(pat.get("key") or "")
        area = PLACE_NAMES.get(str(pat.get("area") or ""), str(pat.get("area") or ""))
        entries.append(
            {
                "label": _pattern_label(pat),
                "basis": str(pat.get("evidence") or ""),
                "n": int(pat.get("n") or 0),
                "recency": _pattern_recency(pat),
                "threshold": pat_thresholds.get(key, ""),
                "question": PATTERN_QUESTIONS.get(key, "").format(area=area),
            }
        )
    rep0 = report_by_project.get(str(row0.get("project") or ""))
    for item in extract_timeline_hypotheses(row0, report=rep0):
        entries.append(
            {
                "label": str(item["label"]),
                "basis": str(item["basis"]),
                "n": int(item["n"]),
                "recency": "",
                "threshold": str(item["threshold"]),
                "question": str(item["question"]),
            }
        )
    return entries


def _summary_traits_lines(entries: list[dict[str, Any]]) -> list[str]:
    lines = ["## 2. 条件合致した行動特性（固定閾値による機械抽出）"]
    if not entries:
        lines.append(
            "- 固定閾値に合致する行動特性は検出されませんでした（母数・期間・履歴構造の条件未達を含みます）。"
        )
        lines.append("")
        return lines

    shown = entries[:MAX_SUMMARY_TRAITS]
    for entry in shown:
        n = int(entry["n"])
        conf = f"中（n={_fmt_int(n)}）" if n >= 100 else f"低（n={_fmt_int(n)}）"
        meta = [f"根拠: {entry['basis']}", f"確度: {conf}"]
        if entry.get("recency"):
            meta.append(str(entry["recency"]))
        if entry.get("threshold"):
            meta.append(f"基準: {entry['threshold']}")
        lines.append(f"- {entry['label']}")
        lines.append(f"  {' | '.join(meta)}")

    rest = len(entries) - len(shown)
    if rest > 0:
        lines.append(f"- ほか {rest} 件は `grift output --style detail` で確認できます。")
    lines.append("")
    return lines


def _summary_projects_lines(
    major: list[dict[str, Any]],
    small: list[dict[str, Any]],
    shallow_rows: list[dict[str, Any]],
    report_by_project: dict[str, dict[str, Any]],
    *,
    top_n: int,
) -> list[str]:
    ordered = [*major, *small]
    shown_rows = ordered[: max(1, top_n)] if ordered else []
    lines: list[str] = [
        f"## 3. 主要プロジェクト一覧（実変更の多い {len(shown_rows)} 件 / 全一覧は `grift output`）"
        if len(ordered) > len(shown_rows)
        else "## 3. 対象プロジェクト一覧"
    ]

    any_other_star = False
    if shown_rows:
        lines += [
            "| リポジトリ | 言語 | 実変更(期間) | 主要領域(2区分) | テスト併修(+単独) | 粒度中央値 / 既存改修 | 履歴構造 |",
            "|---|---|---|---|---|---|---|",
        ]
        for row in shown_rows:
            pname = str(row.get("project") or "")
            rep = report_by_project.get(pname)
            lang = str(row.get("main_language") or "—")
            commits_str = _fmt_int(int(row.get("person_commits") or 0))
            span = _compact_period(row.get("first_date"), row.get("last_date"))
            count_span = f"{commits_str} ({span})" if span else commits_str
            area_str, has_star = _row_top_areas(row, rep, limit=2)
            any_other_star = any_other_star or has_star
            test_str = _row_tests_compact(row)
            gran_mod = _row_granularity_and_modify(row, rep)
            style = _SHORT_STYLE_NAMES.get(str(row.get("integration_style") or ""), "—")
            lines.append(
                f"| {pname} | {lang} | {count_span} | {area_str} | "
                f"{test_str} | {gran_mod} | {style} |"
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
    return lines


def _summary_questions_lines(
    entries: list[dict[str, Any]],
    active_rows: list[dict[str, Any]],
) -> list[str]:
    lines = ["## 4. 面談・自己振り返りでの確認観点"]
    questions: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        q = str(entry.get("question") or "").strip()
        if q and q not in seen:
            seen.add(q)
            questions.append(q)
        if len(questions) >= MAX_SUMMARY_QUESTIONS:
            break

    if not questions:
        areas = _pooled_top_areas(active_rows, limit=1)
        if areas:
            top_area = _SHORT_PLACE_NAMES.get(areas[0][0], areas[0][0])
            questions.append(
                f"変更件数の多い領域（{top_area}）における設計・技術選定の関与範囲と裁量"
            )
        questions.append(
            "実装とテストのコミット分割方針、および自動テスト以外の検証手段（レビュー・手動確認・監視等）"
        )

    for q in questions[:MAX_SUMMARY_QUESTIONS]:
        lines.append(f"- {q}")
    lines.append("")
    return lines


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
    """Compact terminal-first factsheet (~40-60 lines) for `grift me` default output."""
    rows = [r for r in (person.get("projects") or []) if isinstance(r, dict)]
    report_by_project = {
        str(name): rep for name, rep in (actor_reports or []) if isinstance(rep, dict)
    }
    shallow_names = _shallow_set(actor_reports, extra_shallow)
    major, small, shallow_rows = _split_projects(rows, shallow_names)
    active_rows = [*major, *small]
    summary = person.get("cross_repo") or {}
    prov = person.get("provenance") or {}
    def_ver = str(prov.get("definition_version") or "—")

    trait_entries = _collect_trait_entries(person, rows, report_by_project)

    lines = _summary_header_lines(
        canonical_id,
        person,
        rows,
        major,
        small,
        shallow_rows,
        summary=summary,
        def_ver=def_ver,
        skipped_count=skipped_count,
    )
    lines.extend(_summary_overview_lines(person, active_rows or rows, report_by_project))
    lines.extend(_summary_traits_lines(trait_entries))
    lines.extend(
        _summary_projects_lines(major, small, shallow_rows, report_by_project, top_n=top_n)
    )
    lines.extend(_summary_questions_lines(trait_entries, active_rows or rows))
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


def render_person_headline(
    canonical_id: str,
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
    skipped_count: int = 0,
    extra_shallow: list[str] | None = None,
) -> str:
    """Concise ~15-line headline for interactive TTY `grift me` before the dig menu."""
    rows = [r for r in (person.get("projects") or []) if isinstance(r, dict)]
    report_by_project = {
        str(name): rep for name, rep in (actor_reports or []) if isinstance(rep, dict)
    }
    shallow_names = _shallow_set(actor_reports, extra_shallow)
    major, small, shallow_rows = _split_projects(rows, shallow_names)
    active_rows = [*major, *small]
    summary = person.get("cross_repo") or {}
    prov = person.get("provenance") or {}
    def_ver = str(prov.get("definition_version") or "—")

    lines = _summary_header_lines(
        canonical_id,
        person,
        rows,
        major,
        small,
        shallow_rows,
        summary=summary,
        def_ver=def_ver,
        skipped_count=skipped_count,
    )
    overview = _summary_overview_lines(person, active_rows or rows, report_by_project)
    # Strip the section heading from overview so the headline stays ~15 lines
    lines.extend(line for line in overview[1:] if line)
    lines.append("")

    trait_entries = _collect_trait_entries(person, rows, report_by_project)
    if trait_entries:
        labels = [str(entry["label"]) for entry in trait_entries[:MAX_SUMMARY_TRAITS]]
        rest = len(trait_entries) - len(labels)
        lines.append("条件合致した行動特性（根拠・基準は [1] または --full）:")
        for label in labels:
            lines.append(f"  - {label}")
        if rest > 0:
            lines.append(f"  - ... ほか {rest} 件")
    else:
        lines.append("条件合致した行動特性: 該当なし（母数・期間・履歴構造の条件未達を含む）")

    if shallow_rows:
        lines.append(_shallow_notice_line([str(r.get("project") or "") for r in shallow_rows]))
    return "\n".join(lines).rstrip("\n") + "\n"


def render_person_traits_and_questions(
    canonical_id: str,
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
    extra_shallow: list[str] | None = None,
) -> str:
    """Focused view for interactive menu [1]: trait evidence, thresholds, and questions."""
    rows = [r for r in (person.get("projects") or []) if isinstance(r, dict)]
    report_by_project = {
        str(name): rep for name, rep in (actor_reports or []) if isinstance(rep, dict)
    }
    shallow_names = _shallow_set(actor_reports, extra_shallow)
    major, small, _shallow_rows = _split_projects(rows, shallow_names)
    active_rows = [*major, *small]
    trait_entries = _collect_trait_entries(person, rows, report_by_project)

    lines: list[str] = [f"# {canonical_id} の行動特性と確認観点", ""]
    lines.extend(_summary_traits_lines(trait_entries))
    lines.extend(_summary_questions_lines(trait_entries, active_rows or rows))
    lines.extend(_minimal_caution_lines())
    return "\n".join(lines).rstrip("\n") + "\n"


def render_person_table(
    canonical_id: str,
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
    extra_shallow: list[str] | None = None,
) -> str:
    """Full project table across all targeted projects (`grift output --style table`)."""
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
        f"# {canonical_id} のプロジェクト一覧表（対象: {len(ordered)} リポジトリ / 実変更: {_fmt_int(total_commits)} 件 / {period}）",
        f"  ※主要（{SMALL_REPO_THRESHOLD}件以上）{len(major)} 件・小規模（{SMALL_REPO_THRESHOLD}件未満）{len(small)} 件 / 定義版: {prov.get('definition_version') or '—'}",
        "",
        "| プロジェクト | 区分 | 主な言語 | 本人変更 / 全体 | 主要領域（2区分） | テスト併修（同一コミット） | 単独テスト変更 | 変更粒度（中央値・IQR） | 既存改修 / 新規追加 | 期間 | 履歴構造 |",
        "|---|---|---|---:|---|---|---:|---|---|---|---|",
    ]
    any_other_star = False
    for row in ordered:
        pname = str(row.get("project") or "")
        rep = report_by_project.get(pname)
        commits = int(row.get("person_commits") or 0)
        tier = "主要" if commits >= SMALL_REPO_THRESHOLD else "小規模"
        area_str, has_star = _row_top_areas(row, rep, limit=2)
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
        gran_cell, mode_cell = _row_granularity_table_cells(row, rep)
        style = STYLE_NAMES.get(str(row.get("integration_style")), "—")
        lines.append(
            f"| {pname} | {tier} | {row.get('main_language') or '—'} | "
            f"{commits} / {int(row.get('project_commits') or 0)} | {area_str} | "
            f"{test_cell} | {only} 件 | {gran_cell} | {mode_cell} | "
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
            "lines_median",
            "lines_iqr",
            "files_median",
            "files_iqr",
            "file_mode_denominator",
            "modify_existing_commits",
            "modify_existing_pct",
            "new_file_commits",
            "new_file_pct",
        ]
    )
    for row in (*major, *small, *shallow_rows):
        pname = str(row.get("project") or "")
        rep = report_by_project.get(pname)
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
        area_str, _star = _row_top_areas(row, rep, limit=2)
        gran_csv = _row_granularity_csv_values(row, rep)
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
                *gran_csv,
            ]
        )
    return buf.getvalue()


__all__ = [
    "DEFAULT_SUMMARY_TOP",
    "SMALL_REPO_THRESHOLD",
    "render_person_csv",
    "render_person_headline",
    "render_person_summary",
    "render_person_table",
    "render_person_traits_and_questions",
]
