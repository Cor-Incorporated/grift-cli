"""Blind Pilot feedback sheet renderer for `grift me --feedback-sheet` (1.0.2a1).

Appends a deterministic, structured self-review checklist to the end of `grift me`
Markdown output so a participating engineer can annotate each observation during a
pilot study (composite tendencies, single-observation trait hypotheses, and
cross-repository hypotheses). Never written to JSON; `grift verify` is unaffected.
"""

from __future__ import annotations

from typing import Any

from tep_core.patterns import PATTERNS
from tep_core.person import CROSS_HYPOTHESES
from tep_core.trait_hypotheses import hypothesis_lines
from tep_core.trait_tables import PLACE_NAMES

CHOICE_LINE = "- 判定: [ ] 実態と合致 / [ ] 一部違和感 / [ ] チームのGit運用ルール由来"
NOTE_LINE = "- 自由記述（補足・背景・違和感の具体例）: "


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


def _observed_items(
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
) -> list[tuple[str, str]]:
    """Collect deterministic feedback targets from person-v1 and actor reports."""
    items: list[tuple[str, str]] = []
    projects = person.get("projects") or []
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
        if not isinstance(proj, dict):
            continue
        pname = str(proj.get("project") or "project")
        items.append(
            (
                f"プロジェクト観測 ({pname})",
                "コミット数・期間・テスト併修・単独テスト変更・変更粒度の集計",
            )
        )
        for pat in proj.get("patterns") or []:
            if isinstance(pat, dict):
                label = _pat_label(pat)
                if label:
                    items.append((f"傾向 ({pname})", label))
        actor_report = report_by_project.get(pname)
        if actor_report is not None:
            for hyp_label in _fired_hypotheses(actor_report):
                items.append((f"特性仮説 ({pname})", hyp_label))

    items.append(("全般所感", "レポート全体の表現の分かりやすさ・誤読リスク・不足している観点"))
    return items


def render_feedback_sheet(
    person: dict[str, Any],
    *,
    actor_reports: list[tuple[str, dict[str, Any]]] | None = None,
) -> str:
    """Render the Blind Pilot feedback sheet as Markdown."""
    lines = [
        "## 実地フィードバック記入欄（Blind Pilot 予備調査）",
        "- 目的: 各観測結果がご自身の開発実態・チームの運用とどの程度一致しているかを記録するためのチェックシートです。",
        "- 本記入欄は Markdown 出力のみに付加され、JSON および `grift verify` の検算対象には含まれません。",
        "",
    ]
    for idx, (category, target) in enumerate(
        _observed_items(person, actor_reports=actor_reports), 1
    ):
        lines += [
            f"### {idx}. {category}: {target}",
            CHOICE_LINE,
            NOTE_LINE,
            "",
        ]
    return "\n".join(lines).rstrip("\n") + "\n"


__all__ = ["CHOICE_LINE", "NOTE_LINE", "render_feedback_sheet"]
