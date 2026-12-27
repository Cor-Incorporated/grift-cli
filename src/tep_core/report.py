"""Markdown rendering. Units required. No grade vocabulary. No person scorecards."""

from __future__ import annotations

from typing import Any

from tep_core.cochange import MIN_POPULATION_FOR_RATE
from tep_core.usage_terms import NORMS_URL

# P0-d-2: first-party merges are not narrated as upstream_sync.
_ORIGIN_ORDER = (
    "tenant_unique",
    "tenant_merge_or_sync",
    "upstream_sync",
    "inherited_upstream",
    "unresolved",
    "ambiguous_origin",
    "tenant_derivative",
    "external_upstream_contribution",
    "template_inherited",
    "generated_or_vendor",
    "bot",
)

_DISPLAY_NAME = {
    "tenant_merge_or_sync": "merge commits (PR flow)",
}

# Inline one-line glosses (ja / en) per origin class — keep short so the
# value stays scannable; full definitions live in docs/metrics-guide.
_ORIGIN_GLOSS = {
    "tenant_unique": "本人の独自コミット / this person's original commits",
    "tenant_merge_or_sync": "PRマージ経由 / merged via PR flow",
    "upstream_sync": "上流の取り込み / pulls from upstream",
    "inherited_upstream": "fork由来の他人のコミット / other people's commits from the forked history",
    "tenant_derivative": "親リポ由来の改変コミット / commits derived from the parent repo",
    "external_upstream_contribution": "上流へ還流したコミット / commits contributed back upstream",
    "template_inherited": "テンプレート由来のコミット / template-derived commits",
    "generated_or_vendor": "生成・ベンダー成果物のみのコミット / commits touching only generated or vendored files",
    "ambiguous_origin": "作者情報が欠損したコミット / commits with missing author info",
    "unresolved": "identityに一致しなかったコミット / commits not matched by the identity",
    "bot": "自動化アカウントのコミット / automation-account commits",
}

_SKIP_NOT_OBSERVED = frozenset({"upstream_sync", "tenant_merge_or_sync"})


def _fmt_obs(obs: dict[str, Any], *, fallback: str = "not observed") -> str:
    if obs.get("kind") == "not_observed":
        return f"not observed ({obs.get('reason', 'unspecified')})"
    value = obs.get("value")
    unit = obs.get("unit", "")
    sample = obs.get("sample_size")
    if sample is not None:
        return f"{value} {unit} (n={sample} days)"
    return f"{value} {unit}".strip() if unit else fallback


def shared_block(report: dict[str, Any]) -> list[str]:
    """P1a: 3-5 line copy-pasteable summary. Numbers+units+n+definition version
    only. No absolute paths, no grade vocabulary. One-line reader's-guide
    pointer included (P1g)."""
    prov = report["provenance"]
    scope = prov.get("analysis_scope")
    lines = [
        f"- tool: {prov['tool_name']} {prov['tool_version']} (method {prov.get('method_name') or 'TEP'}, definition {prov['definition_version']})",
        f"- scope: {scope} (analyzed at commit `{prov['analyzed_commit_sha'][:12]}`)",
    ]
    tests = report.get("test_frameworks") or {}
    if tests.get("kind") == "observed":
        cochange = (report.get("test_cochange") or {}).get("all_time") or {}
        if cochange.get("kind") == "observed":
            if cochange.get("narrate_rate", True):
                lines.append(
                    f"- test co-change: {cochange['value']} ratio ({cochange['cochanged']} of {cochange['population']} commits)"
                )
            else:
                lines.append(
                    f"- test co-change: not narrated (insufficient_population; {cochange['cochanged']} of {cochange['population']} commits)"
                )
    activity = report.get("activity") or {}
    tenant = activity.get("tenant_commits") or {}
    if tenant.get("kind") == "observed" and scope == "tenant":
        lines.append(f"- tenant commits: {tenant['value']} commits")
    lines.append(f"- 読み方: 本レポートは証拠であり判定ではない（利用規範: {NORMS_URL}）")
    lines.append(f"- Reading: this report is evidence, not a verdict (see {NORMS_URL})")
    return lines


def render_markdown(report: dict[str, Any], *, detail: bool = True) -> str:
    """Render any report kind. ``detail=False`` keeps only the person-facing
    summary of a consented actor report (0.9.7, A2); every other kind ignores it."""

    schema = report.get("schema_version")
    if schema == "report-v2":
        from tep_core.report_v2 import render_evidence_markdown

        return render_evidence_markdown(report, detail=detail)
    if schema == "project-v1":
        from tep_core.report_v2 import render_project_markdown

        return render_project_markdown(report)
    if schema == "alignment-v1":
        from tep_core.report_v2 import render_alignment_markdown

        return render_alignment_markdown(report)
    prov = report["provenance"]
    identity = report["identity"]
    lineage = report["lineage"]
    origin = report["origin"]
    activity = report["activity"]
    core = report["core_activity_period"]
    tests = report["test_frameworks"]
    repo = report.get("repository") or {}

    lines: list[str] = [
        "# TEP analysis",
        "",
        "## Shared block (copy-pasteable)",
        *shared_block(report),
        "",
        "## Provenance",
        f"- method: {prov.get('method_name') or 'TEP'}",
        f"- tool: {prov['tool_name']} {prov['tool_version']}",
        f"- definition version: {prov['definition_version']}",
        f"- analyzed commit SHA: `{prov['analyzed_commit_sha']}`",
        f"- analyzed at: {prov['analyzed_at']}",
        "",
        "## Repository",
        f"- name: {repo.get('name') or 'unknown'}",
        f"- remote: {repo.get('remote') or 'none'}",
        "",
        "## Lineage",
        f"- is_fork: {str(lineage['is_fork']).lower()}",
        f"- parent: {lineage['parent'] or 'none'}",
        f"- has_upstream_lineage: {str(lineage['has_upstream_lineage']).lower()}",
        "",
        "## Identity",
        (
            f"- pending_attribution: {str(identity['pending_attribution']).lower()} "
            f"({identity['actor_count']} configured actors)"
        ),
        "",
        "## Origin (commits)",
    ]
    for name in _ORIGIN_ORDER:
        obs = origin.get(name)
        if not obs:
            continue
        if obs.get("kind") == "not_observed" and name in _SKIP_NOT_OBSERVED:
            continue
        if (
            name == "inherited_upstream"
            and not lineage.get("has_upstream_lineage")
            and obs.get("kind") == "observed"
            and obs.get("value") == 0
        ):
            continue
        label = _DISPLAY_NAME.get(name, name)
        gloss = _ORIGIN_GLOSS.get(name, "")
        suffix = f" — {gloss}" if gloss else ""
        lines.append(f"- {label}: {_fmt_obs(obs)}{suffix}")
    lines += [
        "",
        "## Activity (tenant_unique commits)",
        f"- tenant commits: {_fmt_obs(activity['tenant_commits'])} — identityに一致した人のコミット数 / commits by identity-matched people",
        f"- active days: {_fmt_obs(activity['active_days'])} — コミットした一意な日数 / unique days with commits",
        f"- commits per active day: {_fmt_obs(activity['commits_per_active_day'])} — 1活動日あたりの密度 / per-active-day density",
        (
            "- commits per active day (median): "
            f"{_fmt_obs(activity['commits_per_active_day_median'])} — 中央値（日ごとの偏りに強い）/ median (robust to daily spikes)"
        ),
        f"- active days (13 weeks): {_fmt_obs(activity['active_days_13w'])} — 直近13週の活動日数 / active days in the last 13 weeks",
        *(f"- limitation: {note}" for note in report.get("limitations") or []),
        "",
        "## Core activity period",
    ]
    if core.get("kind") == "not_observed":
        lines.append(f"- not observed ({core.get('reason')})")
    else:
        share_pct = round(float(core["share"]) * 100, 1)
        lines.append(
            f"- {core['start']} to {core['end']} "
            f"({share_pct} percent of tenant_unique commits; {core['unit']}; "
            f"definition {core['definition_version']})"
        )
        if activity["commits_per_active_day_median"].get("sample_size", 99) < 5:
            lines.append("- comparison narrative omitted: median sample size is below 5 days")
    lines += ["", "## Test frameworks"]
    if tests.get("kind") == "not_observed":
        lines.append(f"- not observed ({tests.get('reason')})")
    else:
        names = ", ".join(tests.get("names") or []) or "none named"
        lines.append(
            f"- observed: {names} (boolean {tests.get('value')})"
            " — 検出されたテスト基盤 / detected test substrate"
        )
    lines += [
        "",
        "## Test co-change",
        f"- {_fmt_metric_block(report.get('test_cochange'))} — 本番変更のうち同コミットでテストも変更した割合 / share of production changes paired with tests in the same commit",
    ]
    interp = report.get("interpretation") or {}
    lines += _fmt_interp_line("co-change", interp.get("test_cochange"))
    lines += [
        "",
        "## Rework",
        *_fmt_rework_lines(report.get("rework")),
    ]
    lines += _fmt_interp_line("corrective rework", interp.get("corrective_rework"))
    lines += [
        "",
        "## Survival (tau=180 days)",
        f"- {_fmt_metric_block(report.get('survival'))} — 6ヶ月後も残っている行の割合（1.0に近い=残り続けている）/ share of lines still present after 6 months (near 1.0 = keeps living)",
    ]
    lines += ["", *(_fmt_context_lines(report.get("context_profile")))]
    lines += ["", *readers_guide_lines()]
    lines.append("")
    return "\n".join(lines)


def _fmt_langs(value: Any) -> str:
    """Shares as human-readable percents; empty-safe (#50)."""
    if not isinstance(value, dict) or not value:
        return "not observed"
    top = list(value.items())[:3]
    return ", ".join(f"{name} {share * 100:.0f}%" for name, share in top) or "not observed"


def _fmt_turnover(node: Any) -> str:
    node = _node(node)
    if node.get("kind") != "observed":
        return f"not observed ({node.get('reason', 'missing')})"
    rows = node.get("value")
    if not isinstance(rows, dict) or not all(isinstance(row, dict) for row in rows.values()):
        return "not observed (malformed)"
    return "; ".join(
        f"{year}: joined {row.get('joined')}, last_active {row.get('last_active', row.get('left'))}"
        for year, row in sorted(rows.items())
    ) or "not observed (no_human_commits)"


def _is_count(value: Any) -> bool:
    """True for a whole, non-negative number (bool is an int in Python and is not a count)."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _node(value: Any) -> dict[str, Any]:
    """The value if it is an object, else an empty one: a hand-edited report.json holds any JSON."""
    return value if isinstance(value, dict) else {}


def _fmt_tag_frequency(ctx: dict[str, Any]) -> str:
    """The annualized tag count with the count and span it divides (#50).

    The span in days is the rate's denominator, and a rate whose denominator is
    below MIN_POPULATION_FOR_RATE is not shown (CONTRIBUTING.md §7): 3 tags over
    1 day printed as 1095.75 tags/year. Such a span shows the counts only.
    report.json keeps the annualized value; only this Markdown row withholds it.
    """
    node = _node(ctx.get("release_cadence"))
    if node.get("kind") != "observed":
        return f"not observed ({node.get('reason', 'missing')})"
    if node.get("value") is None:
        return "not observed (zero_activity_span)"
    scale = _node(ctx.get("scale"))
    tags = _node(scale.get("tags"))
    span = _node(scale.get("active_span_days"))
    # Every report grift writes carries both next to release_cadence, but
    # `grift report <file>` re-renders whatever report.json it is given. Without
    # the span the rate cannot be checked against the minimum, so it is not shown.
    if tags.get("kind") == span.get("kind") == "observed":
        count, days = tags.get("value"), span.get("value")
        # A hand-edited report.json can carry any JSON value here: only counts are a basis.
        if _is_count(count) and _is_count(days):
            if days < MIN_POPULATION_FOR_RATE:
                return (
                    f"{count} tags over {days} days "
                    f"(not annualized: span < {MIN_POPULATION_FOR_RATE} days)"
                )
            unit = node.get("unit", "tags/year")
            return f"{node['value']} {unit} ({count} tags / {days} days × 365.25)"
    return "not annualized (no tag count or active_span_days in this report)"


def _fmt_context_lines(ctx: dict[str, Any] | None) -> list[str]:
    if not ctx or ctx.get("kind") != "observed":
        if ctx and ctx.get("kind") == "not_observed":
            return ["## Context profile", f"- not observed ({ctx.get('reason')})"]
        return []

    def val(key: str) -> Any:
        node = ctx.get(key) or {}
        return node.get("value")

    lines = [
        "## Context profile (observational; not a ranking)",
        (
            f"- collaboration: {val('collaboration_class')} "
            f"({val('resolved_human_actors')} resolved human actors; "
            f"top actor share {val('top_actor_share')} ratio)"
            " — 協働のかたち / shape of collaboration"
        ),
        (
            f"- lifecycle: {val('lifecycle_stage')} "
            f"(active_days_180d {val('active_days_180d')} days = 直近180日で人がコミットした日数 / unique days with human commits in the last 180 days; "
            f"days_since_last_human_commit {val('days_since_last_human_commit')} = 最終コミットからの日数 / days since the last human commit; "
            f"repo age {val('repo_age_days')} days)"
        ),
        (
            f"- actor_turnover (actors/year): {_fmt_turnover(ctx.get('actor_turnover'))}"
            " — 初回活動年・最終活動年の人数（離脱ではない）/ first/last observed activity years, not departures"
        ),
        (
            f"- tag frequency (release_cadence): {_fmt_tag_frequency(ctx)}"
            " — ローカルタグ数を最初から最後の人間活動スパンで年換算 / local tags annualized over first-to-last human activity, not published releases"
        ),
        f"- process: pr_flow_share {val('pr_flow_share')} ratio (PRマージ経由 / via PR merges); conventional subjects {val('conventional_commit_share')} ratio (定型件名 / conventional subjects)",
        f"- languages (touch-share): {_fmt_langs(val('language_composition'))} — 言語構成（接触比率）/ language mix by path touches",
    ]
    return lines


def readers_guide_lines() -> list[str]:
    """P1g: fixed reader's guide appended to every report.md (data-layer
    template, no LLM). Golden snapshots and vocab gates pin the wording."""
    return [
        "## この数値でしてはいけない判断 / Decisions these numbers must NOT be used for",
        "- このレポートは「観測できた証拠」であり、書かれていないことは「無かったこと」を意味しません / This report is observed evidence; what is not written does not mean it did not happen",
        "- 分布位置は同スコープ・同文脈の repo 間の位置であり、優劣の等級ではありません / Distribution positions are locations among same-scope, same-context repositories — not grades",
        f"- 単独の数値での合否判断・他者との比較表の作成は TEP 非準拠です（利用規範: {NORMS_URL}） / Standalone pass/fail decisions and person-to-person comparison tables are non-compliant with the TEP norms (see {NORMS_URL})",
        "- 観測には限界があります（各指標の limit 欄を参照してください） / Observations have limits (see each metric's limit notes)",
    ]


def _fmt_metric_block(obs: dict[str, Any] | None) -> str:
    if not obs:
        return "not observed (missing)"
    if obs.get("kind") == "not_observed":
        return f"not observed ({obs.get('reason')})"
    if "all_time" in obs:
        block = obs["all_time"]
        if block.get("kind") == "not_observed":
            return f"all-time not observed ({block.get('reason')})"
        rate = block.get("value")
        pop = block.get("population")
        unit = block.get("unit", "ratio")
        narrate = block.get("narrate_rate", True)
        if not narrate:
            return (
                "all-time not narrated (insufficient_population; "
                f"{pop}コミット中{block.get('cochanged')}件)"
            )
        return f"all-time {rate} {unit} (population {pop} commits)"
    if "corrective_rework_rate" in obs:
        return _fmt_rework_lines(obs)[0].lstrip("- ")
    if "survival_index" in obs:
        return (
            f"survival index {obs['survival_index']} {obs.get('unit')} "
            f"(tau {obs.get('tau_days')} days; {obs.get('files_sampled')} files; "
            f"{obs.get('lines_sampled')} lines)"
        )
    return "observed"


def _fmt_rework_lines(obs: dict[str, Any] | None) -> list[str]:
    if not obs:
        return ["- not observed (missing)"]
    if obs.get("kind") == "not_observed":
        return [f"- not observed ({obs.get('reason')})"]
    corr = obs.get("corrective_rework_rate") or {}
    touch = obs.get("path_retouch_rate") or {}
    window = obs.get("window_days")
    lines: list[str] = []
    if corr.get("kind") == "observed":
        if corr.get("narrate_rate", True):
            lines.append(
                f"- corrective rework (observational, subject-convention dependent; "
                f"not an evidence claim): {corr.get('value')} {corr.get('unit')} "
                f"({corr.get('corrective_commits')} of {corr.get('population')} "
                f"commits; {window} day window) — 作った直後の手直し傾向。バグ数でも品質でもない / tendency of immediate rework; not a bug count, not quality"
            )
            lines.append(
                "- limit: corrective rework is fresh-work stability "
                "(recent paths needing an immediate fix/revert); "
                "it is not a bug count"
            )
        else:
            lines.append(
                "- corrective rework (observational, subject-convention dependent; "
                "not an evidence claim): not narrated (insufficient_population; "
                f"{corr.get('population')}コミット中{corr.get('corrective_commits')}件)"
            )
            lines.append(
                "- limit: corrective rework is fresh-work stability "
                "(recent paths needing an immediate fix/revert); "
                "it is not a bug count"
            )
    touch_pop = touch.get("population")
    if isinstance(touch_pop, int) and touch_pop < 20:
        lines.append(
            "- path retouch (observational, not an evidence claim): "
            "not narrated (insufficient_population; "
            f"{touch_pop}コミット中{touch.get('retouch_commits')}件)"
        )
    else:
        lines.append(
            "- path retouch (observational, not an evidence claim): "
            f"{touch.get('value')} {touch.get('unit')} "
            f"({touch.get('retouch_commits')} of {touch.get('population')} commits)"
            " — 同じファイルを21日窓で再び触れた割合 / share re-touching the same files within 21 days"
        )
    return lines or ["- observed"]


def _fmt_interp_line(label: str, obs: dict[str, Any] | None) -> list[str]:
    if not obs or obs.get("kind") != "observed":
        return []
    return [
        f"- {label} {obs.get('value')} ({obs.get('analysis_scope')} scope) — "
        f"reference corpus {obs.get('reference_version')} (n={obs.get('n')}) "
        f"decile {obs.get('decile')}"
    ]
