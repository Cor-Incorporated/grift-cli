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
    "tests_with_changes": "テストも一緒に変えた変更の割合が 30% 以上のとき",
    "tests_apart": "テストも一緒に変えた変更の割合が 5% 以下のとき",
    "fix_with_tests": "直しの変更のうちテストも変えたものが 50% 以上で、直しが 20 件以上のとき",
    "broad_areas": "20% 以上を占める区分が 3 つ以上のとき",
    "deep_area": "1 つの区分（画面・サーバー側の処理・データ・基盤・監視）が 70% 以上のとき",
    "steady_flow": "2 日以内の間隔が 80% 以上、30 日以上の間隔が 2% 以下のとき",
    "focus_and_pause": "2 日以内の間隔が 60% 以上、30 日以上の間隔が 5% 以上のとき",
    "maintainer": "すでにあるファイルに手を入れる変更が 70% 以上のとき",
    "builder": "新しいファイルを作る変更が 40% 以上のとき",
    "integrator": "取り込み（merge）が本人の commit の 3 分の 1 以上で、20 回以上のとき",
}

HYPOTHESES: dict[str, str] = {
    "tests_with_changes": "変更をテストで確かめながら進める傾向が推定されます。",
    "tests_apart": "テストを変更とは別にまとめて書くか、テスト以外の方法で確かめている可能性があります。",
    "fix_with_tests": "不具合を直すときに、再発を防ぐテストを添える傾向が推定されます。",
    "broad_areas": "複数の領域にまたがって仕事をする傾向が推定されます。",
    "deep_area": "{area}を深く担ってきた傾向が推定されます。",
    "steady_flow": "小さく刻んで、続けて変更を出す傾向が推定されます。",
    "focus_and_pause": "集中して進める時期と、離れる時期を繰り返す傾向が推定されます。",
    "maintainer": "すでにあるコードを保守・改善する仕事が中心だったと推定されます。",
    "builder": "新しいものを作る仕事が多かったと推定されます。",
    "integrator": "変更の取り込みやリリースを任されていた可能性があります。",
}

QUESTIONS: dict[str, str] = {
    "tests_with_changes": "テストを先に書くことと後から書くことは、どう使い分けていましたか。",
    "tests_apart": "テストを伴わない変更は、どうやって確かめていましたか。",
    "fix_with_tests": "直しに添えたテストで、再発を防げた例はありますか。",
    "broad_areas": "複数の領域のうち、どこを自分の得意な場所だと考えていますか。",
    "deep_area": "{area}で、自分が判断して決めたことは何ですか。",
    "steady_flow": "小さく分けて出すことで、レビューや確認はどう変わりましたか。",
    "focus_and_pause": "離れていた時期は、どんな仕事や事情の区切りでしたか。",
    "maintainer": "保守・改善で、いちばん手応えのあった変更は何ですか。",
    "builder": "新しく作ったもののうち、いまも使われているものはありますか。",
    "integrator": "取り込みやリリースの判断は、どこまで任されていましたか。",
}

HEADING = "## この記録から推定される特性（仮説）"
INTRO = (
    "それぞれ 1 つの数値から読める仮説で、面談や経歴の要約で確かめるための材料です。"
    "仮説どうしを合わせて 1 つの評価にはしません。境目の値は読むための目安です（docs/trait-profile.md）。"
)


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
    return "中くらい" if n >= MEDIUM_N else "弱い"


def _line(key: str, basis: str, n: int, **names: str) -> list[str]:
    return [
        f"- {HYPOTHESES[key].format(**names)}"
        f"（根拠は、{basis}確からしさは、{_strength(n)}です。目安は、{THRESHOLDS[key]}です。）",
        f"  - 確認したいこと: {QUESTIONS[key].format(**names)}",
    ]


def _tests(report: dict[str, Any]) -> list[str]:
    profile = report.get("verification_profile") or {}
    if profile.get("kind") != "observed":
        return []
    touch = profile.get("test_touch_share") or {}
    share, n = _value(touch), _int(touch.get("sample_size"))
    lines: list[str] = []
    if share is not None and n is not None and n >= MIN_N:
        basis = f"テストも一緒に変えた変更が {n} 件のうち {touch.get('test_touch')} 件（{_percent(share)}%）です。"
        if share >= Decimal("0.30"):
            lines += _line("tests_with_changes", basis, n)
        elif share <= Decimal("0.05"):
            lines += _line("tests_apart", basis, n)
    pairing = profile.get("fix_with_test_pairing") or {}
    fixes, with_test = _int(pairing.get("population")), _int(pairing.get("with_test"))
    if pairing.get("kind") == "observed" and fixes and fixes >= MIN_N and with_test is not None:
        share = Decimal(with_test) / Decimal(fixes)
        if share >= Decimal("0.5"):
            basis = f"直しの変更 {fixes} 件のうち、テストも変えたものが {with_test} 件（{_percent(share)}%）です。"
            lines += _line("fix_with_tests", basis, fixes)
    return lines


def _areas(report: dict[str, Any]) -> list[str]:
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
        basis = f"{PLACE_NAMES[area]}に触れた変更が {n} 件のうち {_percent(values[area])}% です。"
        return _line("deep_area", basis, n, area=PLACE_NAMES[area])
    broad = [area for area in NAMED_AREAS if values[area] >= Decimal("0.20")]
    if len(broad) >= 3:
        names = "・".join(f"{PLACE_NAMES[area]} {_percent(values[area])}%" for area in broad)
        return _line("broad_areas", f"{n} 件のうち、{names} です。", n)
    return []


def _rhythm(report: dict[str, Any]) -> list[str]:
    rhythm = report.get("change_rhythm") or {}
    burst, long = rhythm.get("burst_share_le_2d") or {}, rhythm.get("long_gap_share_ge_30d") or {}
    b, g, n = _value(burst), _value(long), _int(burst.get("sample_size"))
    if rhythm.get("kind") != "observed" or b is None or g is None or n is None or n < MIN_N:
        return []
    basis = f"間隔 {n} 回のうち、2 日以内が {_percent(b)}%、30 日以上が {_percent(g)}% です。"
    if b >= Decimal("0.80") and g <= Decimal("0.02"):
        return _line("steady_flow", basis, n)
    if b >= Decimal("0.60") and g >= Decimal("0.05"):
        return _line("focus_and_pause", basis, n)
    return []


def _work(report: dict[str, Any]) -> list[str]:
    work = (((report.get("role_profile") or {}).get("dimensions") or {}).get("work_type")) or {}
    modify, create = work.get("modify") or {}, work.get("create") or {}
    n = _int(modify.get("denominator"))
    if n is None or n < MIN_N:
        return []
    m, c = _value(modify), _value(create)
    if m is not None and m >= Decimal("0.70"):
        basis = f"すでにあるファイルに手を入れる変更が {n} 件のうち {modify.get('numerator')} 件（{_percent(m)}%）です。"
        return _line("maintainer", basis, n)
    if c is not None and c >= Decimal("0.40"):
        basis = f"新しいファイルを作る変更が {n} 件のうち {create.get('numerator')} 件（{_percent(c)}%）です。"
        return _line("builder", basis, n)
    return []


def _integration(report: dict[str, Any]) -> list[str]:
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
    basis = f"取り込み（merge）が本人の commit {n} 件のうち {merges} 件（{_percent(Decimal(merges) / Decimal(n))}%）です。"
    return _line("integrator", basis, n)


def hypothesis_lines(report: dict[str, Any]) -> list[str]:
    """The hypotheses for one person's report, in a fixed axis order (not by merit)."""

    lines = [*_tests(report), *_areas(report), *_rhythm(report), *_work(report)]
    lines += _integration(report)
    return [HEADING, "", INTRO, "", *lines, ""] if lines else []


__all__ = ["HEADING", "HYPOTHESES", "QUESTIONS", "THRESHOLDS", "hypothesis_lines"]
