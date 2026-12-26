"""Blind Pilot feedback sheet renderer for `grift me --feedback-sheet` (1.0.2a1; capped in 1.1.0).

Appends a deterministic, structured self-review checklist to Markdown output so a
participating engineer can annotate key observations during a pilot study
(cross-repository tendencies/hypotheses, top-3 projects' key observations, and
overall notes). Capped at 15 items by default so multi-repo runs stay human-answerable;
pass `include_all=True` (`--feedback-all`) to emit every item.
Never written to JSON; `grift verify` is unaffected.
"""

from __future__ import annotations

from typing import Any

from tep_core.patterns import PATTERNS
from tep_core.person import CROSS_HYPOTHESES
from tep_core.trait_hypotheses import hypothesis_lines
from tep_core.trait_tables import PLACE_NAMES

CHOICE_LINE = "- 判定: [ ] 実態と合致 / [ ] 一部違和感 / [ ] チームのGit運用ルール由来"
NOTE_LINE = "- 自由記述（補足・背景・違和感の具体例）: "
DEFAULT_MAX_ITEMS = 15
TOP_PROJECTS_LIMIT = 3


def _pat_label(pat: dict[str, Any]) -> str:
    key = str(pat.get("key") or "")
    area = PLACE_NAMES.get(str(pat.get("area") or ""), str(pat.get("area") or ""))
    tmpl = PATTERNS.get(key)
    return tmpl.format(area=area) if tmpl else key


def _fired_hypotheses(report: dict[str, Any]) -> list[str]:
    """Extract the exact fired `[単一観測]` labels emitted for an actor report."""
    labels: list[str] = []
    for line in hypothesis_lines(report):
        if line.startswith("- [単一観測] "):
            labels.append(line[2:])
    return labels


def _project_items(
    proj: dict[str, Any],
    report_by_project: dict[str, dict[str, Any]],
    *,
    per_kind_limit: int | None = None,
) -> list[tuple[str, str]]:
    pname = str(proj.get("project") or "project")
    items: list[tuple[str, str]] = [
        (
            f"プロジェクト観測 ({pname})",
            "コミット数・期間・テスト併修・単独テスト変更・変更粒度の集計",
        )
    ]
    pats: list[tuple[str, str]] = []
    for pat in proj.get("patterns") or []:
        if isinstance(pat, dict):
            label = _pat_label(pat)
            if label:
                pats.append((f"傾向 ({pname})", label))
    items.extend(pats[:per_kind_limit] if per_kind_limit is not None else pats)

    actor_report = report_by_project.get(pname)
    if actor_report is not None:
        hyps = [(f"特性仮説 ({pname})", hyp_label) for hyp_label in _fired_hypotheses(actor_report)]
        items.extend(hyps[:per_kind_limit] if per_kind_limit is not None else hyps)
    return items


def _all_observed_items(
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
) -> list[tuple[str, str]]:
    """Collect every feedback target from person-v1 and actor reports."""
    items: list[tuple[str, str]] = []
    projects = [p for p in (person.get("projects") or []) if isinstance(p, dict)]
    report_by_project: dict[str, dict[str, Any]] = {
        str(name): report for name, report in (actor_reports or []) if isinstance(report, dict)
    }

    if len(projects) >= 2:
        for idx, pat in enumerate(person.get("patterns_across") or [], 1):
            if isinstance(pat, dict):
                items.append((f"横断傾向 {idx}", _pat_label(pat)))
        for idx, key in enumerate(person.get("cross_hypotheses") or [], 1):
            label = CROSS_HYPOTHESES.get(str(key), str(key))
            items.append((f"横断仮説 {idx}", label))

    for proj in projects:
        items.extend(_project_items(proj, report_by_project))

    items.append(("全般所感", "レポート全体の表現の分かりやすさ・誤読リスク・不足している観点"))
    return items


def _observed_items(
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
    include_all: bool = False,
    max_items: int = DEFAULT_MAX_ITEMS,
) -> tuple[list[tuple[str, str]], int]:
    """Select feedback targets, capped to keep multi-repo sheets answerable."""
    full_items = _all_observed_items(person, actor_reports=actor_reports)
    total = len(full_items)
    if include_all or total <= max_items:
        return full_items, total

    projects = [p for p in (person.get("projects") or []) if isinstance(p, dict)]
    report_by_project: dict[str, dict[str, Any]] = {
        str(name): report for name, report in (actor_reports or []) if isinstance(report, dict)
    }
    closing = ("全般所感", "レポート全体の表現の分かりやすさ・誤読リスク・不足している観点")
    budget = max(1, max_items - 1)
    selected: list[tuple[str, str]] = []

    if len(projects) >= 2:
        for idx, pat in enumerate(person.get("patterns_across") or [], 1):
            if isinstance(pat, dict) and len(selected) < budget:
                selected.append((f"横断傾向 {idx}", _pat_label(pat)))
        for idx, key in enumerate(person.get("cross_hypotheses") or [], 1):
            if len(selected) < budget:
                label = CROSS_HYPOTHESES.get(str(key), str(key))
                selected.append((f"横断仮説 {idx}", label))

    top_projects = sorted(
        enumerate(projects),
        key=lambda pair: (-int(pair[1].get("person_commits") or 0), pair[0]),
    )[:TOP_PROJECTS_LIMIT]
    for _orig_idx, proj in top_projects:
        if len(selected) >= budget:
            break
        for item in _project_items(proj, report_by_project, per_kind_limit=2):
            if len(selected) >= budget:
                break
            selected.append(item)

    selected.append(closing)
    return selected, total


def render_feedback_sheet(
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
    include_all: bool = False,
    max_items: int = DEFAULT_MAX_ITEMS,
) -> str:
    """Render the Blind Pilot feedback sheet as Markdown."""
    selected, total = _observed_items(
        person,
        actor_reports=actor_reports,
        include_all=include_all,
        max_items=max_items,
    )
    lines = [
        "## 実地フィードバック記入欄（Blind Pilot 予備調査）",
        "- 目的: 各観測結果がご自身の開発実態・チームの運用とどの程度一致しているかを記録するためのチェックシートです。",
        "- 本記入欄は Markdown 出力のみに付加され、JSON および `grift verify` の検算対象には含まれません。",
    ]
    if len(selected) < total:
        lines.append(
            f"- 抜粋表示: 全 {total} 項目から横断観測と上位 {TOP_PROJECTS_LIMIT} プロジェクトの主要項目 "
            f"{len(selected)} 件を抽出しています（全項目を出力する場合は `--feedback-all` を指定してください）。"
        )
    lines.append("")
    for idx, (category, target) in enumerate(selected, 1):
        lines += [
            f"### {idx}. {category}: {target}",
            CHOICE_LINE,
            NOTE_LINE,
            "",
        ]
    return "\n".join(lines).rstrip("\n") + "\n"


__all__ = ["CHOICE_LINE", "DEFAULT_MAX_ITEMS", "NOTE_LINE", "render_feedback_sheet"]
