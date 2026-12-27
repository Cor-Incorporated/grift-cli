"""What each observed number suggests about how a person works (0.9.7, ADR-0005).

The person-facing summary described the record ("設定ファイルが 185 件のうち 79 件")
but stopped before saying what that suggests, so the person could not use it on a
resume or in an interview.  This table adds that step as **hypotheses**:

- each hypothesis reads exactly one observation and names its number and population;
- the threshold that triggers it is published here as a reading aid, not a validated
  cut-off (the 117-repository study validated repositories, not people);
- strength is ``弱い`` below 100 in the population and ``中くらい`` from 100; nothing is
  ``強い``, because no threshold has been validated against people;
- every hypothesis carries the question that would confirm or refute it;
- hypotheses are never combined, ordered by merit, or folded into a type name
  (ADR-0002 T4 stays): a single combined target is what gets gamed (ADR-0004).

No LLM is involved: the same JSON always yields the same lines.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from tep_core.trait_tables import PLACE_NAMES

MIN_N = 20
MEDIUM_N = 100
DEEP_AREAS = ("frontend", "backend", "data", "platform", "observability")
NAMED_AREAS = (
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

THRESHOLDS: dict[str, str] = {
    "tests_with_changes": "本番コード変更に対する同一コミットでのテスト更新比率 ≥ 30%（本番変更 ≥ 20 件）",
    "tests_apart": "本番コード変更に対する同一コミットでのテスト更新比率 ≤ 5%（本番変更 ≥ 20 件）",
    "fix_with_tests": "修正コミットのうちテスト併修比率 ≥ 50%（修正コミット ≥ 20 件）",
    "broad_areas": "構成比 ≥ 20% の作業領域が 3 区分以上（母数 ≥ 20）",
    "deep_area": "単一作業領域（画面・サーバー側の処理・データ・基盤・監視）の構成比 ≥ 70%（母数 ≥ 20）",
    "steady_flow": "2 日以内の間隔 ≥ 80% かつ 30 日以上の間隔 ≤ 2%（間隔 ≥ 20 回）",
    "focus_and_pause": "2 日以内の間隔 ≥ 60% かつ 30 日以上の間隔 ≥ 5%（間隔 ≥ 20 回）",
    "maintainer": "既存ファイル改修コミット比率 ≥ 70%（母数 ≥ 20）",
    "builder": "新規ファイル追加コミット比率 ≥ 40%（母数 ≥ 20）",
    "integrator": "マージコミット比率 ≥ 1/3 かつ 20 回以上",
}

HYPOTHESES: dict[str, str] = {
    "tests_with_changes": "[単一観測] 同一コミットでのテスト更新（比率 ≥ 30%）",
    "tests_apart": "[単一観測] 同一コミットでのテスト更新が低比率（比率 ≤ 5%：テスト分離更新または別手段での検証）",
    "fix_with_tests": "[単一観測] 不具合修正コミットでのテスト併修（比率 ≥ 50%）",
    "broad_areas": "[単一観測] 複数作業領域への横断変更（構成比 20% 以上が 3 区分以上）",
    "deep_area": "[単一観測] {area}領域への集中変更（単一区分構成比 ≥ 70%）",
    "steady_flow": "[単一観測] 高頻度・短間隔の変更更新（2 日以内 ≥ 80%・30 日以上 ≤ 2%）",
    "focus_and_pause": "[単一観測] 集中更新と間隔の混在（2 日以内 ≥ 60%・30 日以上 ≥ 5%）",
    "maintainer": "[単一観測] 既存ファイル改修中心の変更（改修比率 ≥ 70%）",
    "builder": "[単一観測] 新規ファイル追加の多い変更（追加比率 ≥ 40%）",
    "integrator": "[単一観測] マージ統合中心の履歴（マージ比率 ≥ 1/3 かつ 20 回以上）",
}

QUESTIONS: dict[str, str] = {
    "tests_with_changes": "テスト先行（TDD 等）と実装後追加の使い分け方針、および対象とするテスト粒度",
    "tests_apart": "別コミットでのテスト追加有無、または自動テスト以外の検証手段（手動 QA・型検査・監視等）",
    "fix_with_tests": "不具合修正時に追加する回帰テストの粒度・適用基準",
    "broad_areas": "担当領域間の比重と、設計・技術選定を主導した領域の範囲",
    "deep_area": "{area}領域における技術選定・設計判断の裁量範囲",
    "steady_flow": "コミット粒度・PR 分割の運用基準（チームルール由来か個人運用か）",
    "focus_and_pause": "更新間隔が空いた期間の背景（別リポジトリ作業・設計フェーズ・非コード業務等）",
    "maintainer": "既存コード保守・改善における技術的負債対応やリファクタリングの進め方",
    "builder": "新規作成したモジュール・機能の設計責務と、その後の運用・保守体制",
    "integrator": "マージ前のレビュー確認基準とリリース判定における権限範囲",
}

HEADING = "## この記録から推定される特性（仮説）"
INTRO = "単一観測値と固定閾値から機械抽出した特性仮説と確認観点の一覧（合算・単一指標化なし / 閾値定義: docs/trait-profile.md）。"


def _value(node: Any) -> Decimal | None:
    if not isinstance(node, dict) or node.get("kind") not in (None, "observed"):
        return None
    value = node.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return Decimal(str(value))


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _percent(share: Decimal) -> str:
    return str((share * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _strength(n: int) -> str:
    return f"中（n={n}, n>=100）" if n >= MEDIUM_N else f"低（n={n}, n<100）"


def _item(key: str, basis: str, n: int, **names: str) -> dict[str, Any]:
    return {
        "key": key,
        "label": HYPOTHESES[key].format(**names),
        "basis": basis,
        "n": n,
        "threshold": THRESHOLDS[key],
        "question": QUESTIONS[key].format(**names),
    }


def _line_from_item(item: dict[str, Any]) -> list[str]:
    return [
        f"- {item['label']}",
        f"  - 根拠: {item['basis']}",
        f"  - 統計確度: {_strength(int(item['n']))} / 判定条件: {item['threshold']}",
        f"  - 確認観点: {item['question']}",
    ]


def _tests_items(report: dict[str, Any]) -> list[dict[str, Any]]:
    profile = report.get("verification_profile") or {}
    if profile.get("kind") != "observed":
        return []
    co = profile.get("production_test_cochange") or {}
    prod_n = _int(co.get("population"))
    if prod_n is None:
        prod_n = _int(co.get("sample_size"))
    co_count = _int(co.get("cochanged"))
    test_only = _int(co.get("test_only"))
    if test_only is None:
        test_only = _int((profile.get("test_only_commit_count") or {}).get("value"))
    only_note = f" / 単独テスト変更 {test_only} 件" if test_only is not None else ""
    items: list[dict[str, Any]] = []
    if co.get("kind") == "observed" and prod_n is not None and prod_n >= MIN_N:
        share = Decimal(co_count) / Decimal(prod_n) if co_count is not None else _value(co)
        if share is not None:
            shown_co = co_count if co_count is not None else round(share * prod_n)
            basis = (
                f"同一コミットでのテスト更新 {shown_co}/{prod_n} 件（{_percent(share)}%）"
                f"{only_note}"
            )
            if share >= Decimal("0.30"):
                items.append(_item("tests_with_changes", basis, prod_n))
            elif share <= Decimal("0.05"):
                items.append(_item("tests_apart", basis, prod_n))
    pairing = profile.get("fix_with_test_pairing") or {}
    fixes = _int(pairing.get("sample_size"))
    if fixes is None:
        fixes = _int(pairing.get("population"))
    with_test = _int(pairing.get("with_test"))
    if pairing.get("kind") == "observed" and fixes and fixes >= MIN_N and with_test is not None:
        share = Decimal(with_test) / Decimal(fixes)
        if share >= Decimal("0.5"):
            basis = f"修正コミットのうちテスト併修 {with_test}/{fixes} 件（{_percent(share)}%）"
            items.append(_item("fix_with_tests", basis, fixes))
    return items


def _areas_items(report: dict[str, Any]) -> list[dict[str, Any]]:
    profile = report.get("surface_profile") or {}
    shares = (profile.get("surface_commit_share") or {}).get("values") or {}
    n = _int((profile.get("surface_commit_share") or {}).get("sample_size")) or _int(
        profile.get("population")
    )
    if profile.get("kind") != "observed" or n is None or n < MIN_N:
        return []
    values = {area: Decimal(str(shares.get(area) or 0)) for area in NAMED_AREAS}
    deep = [area for area in DEEP_AREAS if values[area] >= Decimal("0.70")]
    if deep:
        area = deep[0]
        basis = f"{PLACE_NAMES[area]}に触れた変更 {_percent(values[area])}%（n={n} 件）"
        return [_item("deep_area", basis, n, area=PLACE_NAMES[area])]
    broad = [area for area in NAMED_AREAS if values[area] >= Decimal("0.20")]
    if len(broad) >= 3:
        names = "・".join(f"{PLACE_NAMES[area]} {_percent(values[area])}%" for area in broad)
        return [_item("broad_areas", f"{names}（n={n} 件）", n)]
    return []


def _rhythm_items(report: dict[str, Any]) -> list[dict[str, Any]]:
    rhythm = report.get("change_rhythm") or {}
    burst, long = rhythm.get("burst_share_le_2d") or {}, rhythm.get("long_gap_share_ge_30d") or {}
    b, g, n = _value(burst), _value(long), _int(burst.get("sample_size"))
    if rhythm.get("kind") != "observed" or b is None or g is None or n is None or n < MIN_N:
        return []
    basis = f"間隔 {n} 回のうち 2 日以内 {_percent(b)}%、30 日以上 {_percent(g)}%"
    if b >= Decimal("0.80") and g <= Decimal("0.02"):
        return [_item("steady_flow", basis, n)]
    if b >= Decimal("0.60") and g >= Decimal("0.05"):
        return [_item("focus_and_pause", basis, n)]
    return []


def _work_items(report: dict[str, Any]) -> list[dict[str, Any]]:
    work = (((report.get("role_profile") or {}).get("dimensions") or {}).get("work_type")) or {}
    modify, create = work.get("modify") or {}, work.get("create") or {}
    n = _int(modify.get("denominator"))
    if n is None or n < MIN_N:
        return []
    m, c = _value(modify), _value(create)
    if m is not None and m >= Decimal("0.70"):
        basis = f"既存ファイル改修 {modify.get('numerator')}/{n} 件（{_percent(m)}%）"
        return [_item("maintainer", basis, n)]
    if c is not None and c >= Decimal("0.40"):
        basis = f"新規ファイル追加 {create.get('numerator')}/{n} 件（{_percent(c)}%）"
        return [_item("builder", basis, n)]
    return []


def _integration_items(report: dict[str, Any]) -> list[dict[str, Any]]:
    """A share of the person's own commits, not a count.

    A count of 20 merges fired for 11 of 15 sampled OSS contributors (2026-12-06),
    so it could not tell maintainers apart. Merges that make up a third or more of
    the person's commits picked 2 of the 13 distinct people.
    """
    git = (report.get("coordination_profile") or {}).get("git") or {}
    share = git.get("merge_commit_share") or {}
    merges, n = _int(share.get("count")), _int(share.get("sample_size"))
    if merges is None or n is None or merges < 20 or merges * 3 < n:
        return []
    basis = f"マージコミット {merges}/{n} 件（{_percent(Decimal(merges) / Decimal(n))}%）"
    return [_item("integrator", basis, n)]


def extract_hypotheses(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Structured hypotheses for one person's report, in a fixed axis order (not by merit)."""

    return [
        *_tests_items(report),
        *_areas_items(report),
        *_rhythm_items(report),
        *_work_items(report),
        *_integration_items(report),
    ]


def _timeline_tests_items(timeline: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    prod_n = _int(timeline.get("production_commits"))
    co_count = _int(timeline.get("production_with_tests"))
    test_only = _int(timeline.get("test_only_commits"))
    only_note = f" / 単独テスト変更 {test_only} 件" if test_only is not None else ""
    if prod_n is not None and prod_n >= MIN_N and co_count is not None:
        share = Decimal(co_count) / Decimal(prod_n)
        basis = (
            f"同一コミットでのテスト更新 {co_count}/{prod_n} 件（{_percent(share)}%）{only_note}"
        )
        if share >= Decimal("0.30"):
            items.append(_item("tests_with_changes", basis, prod_n))
        elif share <= Decimal("0.05"):
            items.append(_item("tests_apart", basis, prod_n))
    fixes = _int(timeline.get("fix_commits"))
    with_test = _int(timeline.get("fix_with_tests"))
    if fixes is not None and fixes >= MIN_N and with_test is not None:
        share = Decimal(with_test) / Decimal(fixes)
        if share >= Decimal("0.5"):
            basis = f"修正コミットのうちテスト併修 {with_test}/{fixes} 件（{_percent(share)}%）"
            items.append(_item("fix_with_tests", basis, fixes))
    return items


def _timeline_areas_items(timeline: dict[str, Any]) -> list[dict[str, Any]]:
    n = _int(timeline.get("commits"))
    counts = timeline.get("area_commits")
    if n is None or n < MIN_N or not isinstance(counts, dict):
        return []
    values = {area: Decimal(int(counts.get(area) or 0)) / Decimal(n) for area in NAMED_AREAS}
    deep = [area for area in DEEP_AREAS if values[area] >= Decimal("0.70")]
    if deep:
        area = deep[0]
        basis = f"{PLACE_NAMES[area]}に触れた変更 {_percent(values[area])}%（n={n} 件）"
        return [_item("deep_area", basis, n, area=PLACE_NAMES[area])]
    broad = [area for area in NAMED_AREAS if values[area] >= Decimal("0.20")]
    if len(broad) >= 3:
        names = "・".join(f"{PLACE_NAMES[area]} {_percent(values[area])}%" for area in broad)
        return [_item("broad_areas", f"{names}（n={n} 件）", n)]
    return []


def _timeline_rhythm_items(
    timeline: dict[str, Any], report: dict[str, Any] | None
) -> list[dict[str, Any]]:
    intervals = timeline.get("commit_intervals")
    if isinstance(intervals, dict):
        n = _int(intervals.get("gaps"))
        le_2d = _int(intervals.get("le_2d"))
        ge_30d = _int(intervals.get("ge_30d"))
        if n is None or n < MIN_N or le_2d is None or ge_30d is None:
            return []
        b = Decimal(le_2d) / Decimal(n)
        g = Decimal(ge_30d) / Decimal(n)
        basis = f"間隔 {n} 回のうち 2 日以内 {_percent(b)}%、30 日以上 {_percent(g)}%"
        if b >= Decimal("0.80") and g <= Decimal("0.02"):
            return [_item("steady_flow", basis, n)]
        if b >= Decimal("0.60") and g >= Decimal("0.05"):
            return [_item("focus_and_pause", basis, n)]
        return []
    return _rhythm_items(report) if isinstance(report, dict) else []


def _timeline_work_items(
    row: dict[str, Any], timeline: dict[str, Any], report: dict[str, Any] | None
) -> list[dict[str, Any]]:
    gran = row.get("change_granularity") or timeline.get("change_granularity")
    mode = gran.get("file_change_mode") if isinstance(gran, dict) else None
    if isinstance(mode, dict) and mode.get("kind") == "observed":
        n = _int(mode.get("denominator"))
        mod_cnt = _int(mode.get("modify_existing_commits"))
        new_cnt = _int(mode.get("new_file_commits"))
        if n is None or n < MIN_N:
            return []
        if mod_cnt is not None:
            m = Decimal(mod_cnt) / Decimal(n)
            if m >= Decimal("0.70"):
                basis = f"既存ファイル改修 {mod_cnt}/{n} 件（{_percent(m)}%）"
                return [_item("maintainer", basis, n)]
        if new_cnt is not None:
            c = Decimal(new_cnt) / Decimal(n)
            if c >= Decimal("0.40"):
                basis = f"新規ファイル追加 {new_cnt}/{n} 件（{_percent(c)}%）"
                return [_item("builder", basis, n)]
        return []
    return _work_items(report) if isinstance(report, dict) else []


def _timeline_integration_items(
    row: dict[str, Any], timeline: dict[str, Any]
) -> list[dict[str, Any]]:
    style = row.get("integration_style")
    if style in {"linear", "squash_on_forge", "no_changes"}:
        return []
    commits = _int(timeline.get("commits"))
    merges = _int(timeline.get("merge_commits"))
    if commits is None or merges is None:
        return []
    n = commits + merges
    if merges < 20 or merges * 3 < n:
        return []
    basis = f"マージコミット {merges}/{n} 件（{_percent(Decimal(merges) / Decimal(n))}%）"
    return [_item("integrator", basis, n)]


def extract_timeline_hypotheses(
    row: dict[str, Any], *, report: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Single-repo hypotheses derived from the same `person-v1` timeline population
    as the factsheet header, overview, and project table (preventing denominator drift)."""

    timeline = row.get("timeline")
    if not isinstance(timeline, dict) or not timeline.get("commits"):
        return extract_hypotheses(report) if isinstance(report, dict) else []
    return [
        *_timeline_tests_items(timeline),
        *_timeline_areas_items(timeline),
        *_timeline_rhythm_items(timeline, report),
        *_timeline_work_items(row, timeline, report),
        *_timeline_integration_items(row, timeline),
    ]


def hypothesis_lines(report: dict[str, Any]) -> list[str]:
    """The hypotheses for one person's report, in a fixed axis order (not by merit)."""

    items = extract_hypotheses(report)
    if not items:
        return []
    lines: list[str] = []
    for item in items:
        lines.extend(_line_from_item(item))
    return [HEADING, "", INTRO, "", *lines, ""]


__all__ = [
    "HEADING",
    "HYPOTHESES",
    "QUESTIONS",
    "THRESHOLDS",
    "extract_hypotheses",
    "extract_timeline_hypotheses",
    "hypothesis_lines",
]
