"""Trait hypotheses in the person-facing summary (0.9.7, ADR-0005).

Falsification pairs:

- each hypothesis appears at its published threshold and not just below it, and
  never below a population of 20;
- the wording passes the same vocabulary gates as every other template (no
  comparison with others, no ranking word, no type name, no normative word);
- hypotheses are shown only in the consented summary, like the other sentences.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from tep_core import trait_hypotheses as hyp
from tep_core.trait_hypotheses import HEADING, hypothesis_lines

ROOT = Path(__file__).resolve().parents[1]


def _obs(value: float, **extra: object) -> dict:
    return {"kind": "observed", "value": value, **extra}


def _report(**sections: dict) -> dict:
    return {"schema_version": "report-v2", **sections}


def _text(report: dict) -> str:
    return "\n".join(hypothesis_lines(report))


def _verification(
    share: float, n: int = 100, fixes: int = 0, with_test: int = 0, test_only: int = 0
) -> dict:
    pairing = (
        {"kind": "observed", "sample_size": fixes, "population": fixes, "with_test": with_test}
        if fixes
        else {"kind": "not_observed", "reason": "insufficient_population"}
    )
    cochanged = round(share * n)
    return {
        "kind": "observed",
        "production_test_cochange": _obs(
            share, sample_size=n, population=n, cochanged=cochanged, test_only=test_only
        ),
        "test_only_commit_count": {
            "kind": "observed",
            "value": test_only,
            "sample_size": n + test_only,
        },
        "test_touch_share": _obs(
            round((cochanged + test_only) / (n + test_only), 4),
            sample_size=n + test_only,
            test_touch=cochanged + test_only,
        ),
        "fix_with_test_pairing": pairing,
    }


@pytest.mark.parametrize(
    ("share", "expected"),
    [(0.30, "tests_with_changes"), (0.29, None), (0.05, "tests_apart"), (0.06, None)],
)
def test_test_hypotheses_follow_their_thresholds(share: float, expected: str | None) -> None:
    text = _text(_report(verification_profile=_verification(share)))
    for key in ("tests_with_changes", "tests_apart"):
        assert (hyp.HYPOTHESES[key] in text) == (key == expected), (share, key)


def test_nothing_below_twenty() -> None:
    assert hypothesis_lines(_report(verification_profile=_verification(0.9, n=19))) == []


def test_fix_with_tests_needs_twenty_fixes_and_half() -> None:
    assert hyp.HYPOTHESES["fix_with_tests"] in _text(
        _report(verification_profile=_verification(0.2, fixes=20, with_test=10))
    )
    assert hyp.HYPOTHESES["fix_with_tests"] not in _text(
        _report(verification_profile=_verification(0.2, fixes=20, with_test=9))
    )
    assert hyp.HYPOTHESES["fix_with_tests"] not in _text(
        _report(verification_profile=_verification(0.2, fixes=19, with_test=19))
    )


def _surface(**shares: float) -> dict:
    return {
        "kind": "observed",
        "population": 50,
        "surface_commit_share": {"kind": "observed", "sample_size": 50, "values": shares},
    }


def test_area_hypotheses() -> None:
    deep = _text(_report(surface_profile=_surface(backend=0.70, docs=0.30)))
    assert "[単一観測] サーバー側の処理領域への集中変更" in deep
    assert hyp.HYPOTHESES["broad_areas"] not in deep
    broad = _text(_report(surface_profile=_surface(backend=0.3, frontend=0.2, docs=0.2)))
    assert hyp.HYPOTHESES["broad_areas"] in broad
    neither = _text(_report(surface_profile=_surface(backend=0.69, docs=0.31)))
    assert neither == ""


def test_rhythm_hypotheses() -> None:
    def rhythm(burst: float, long: float) -> dict:
        return {
            "kind": "observed",
            "burst_share_le_2d": _obs(burst, sample_size=40),
            "long_gap_share_ge_30d": _obs(long, sample_size=40),
        }

    assert hyp.HYPOTHESES["steady_flow"] in _text(_report(change_rhythm=rhythm(0.80, 0.02)))
    assert hyp.HYPOTHESES["focus_and_pause"] in _text(_report(change_rhythm=rhythm(0.60, 0.05)))
    assert _text(_report(change_rhythm=rhythm(0.59, 0.05))) == ""


def test_every_line_names_its_evidence_strength_and_question() -> None:
    report = _report(
        verification_profile=_verification(0.5, n=150),
        change_rhythm={
            "kind": "observed",
            "burst_share_le_2d": _obs(0.9, sample_size=30),
            "long_gap_share_ge_30d": _obs(0.0, sample_size=30),
        },
    )
    lines = hypothesis_lines(report)
    assert lines[0] == HEADING
    bullets = [line for line in lines if line.startswith("- ")]
    assert len(bullets) == 2
    evidence_lines = [line for line in lines if line.startswith("  - 根拠: ")]
    strength_lines = [line for line in lines if line.startswith("  - 統計確度: ")]
    question_lines = [line for line in lines if line.startswith("  - 確認観点: ")]
    assert len(evidence_lines) == 2
    assert len(strength_lines) == 2
    assert len(question_lines) == 2
    assert "中（n=150, n>=100）" in strength_lines[0]
    assert "低（n=30, n<100）" in strength_lines[1]
    assert all(" / 判定条件: " in line for line in strength_lines)
    assert "強い" not in "\n".join(lines)


def test_wording_passes_the_template_vocabulary_gates() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    sys.path.insert(0, str(ROOT / "tests"))
    from check_forbidden_vocab import violations
    from test_gloss_gates import NORMATIVE
    from test_v090_trait_tables import COMPARISON_WORDS, TYPE_WORDS

    texts = [*hyp.HYPOTHESES.values(), *hyp.QUESTIONS.values(), *hyp.THRESHOLDS.values()]
    texts.append(hyp.INTRO)
    offenders = []
    for text in texts:
        offenders += [(text, hit) for hit in violations(text)]
        offenders += [(text, word) for word in NORMATIVE if word in text]
        offenders += [(text, word) for word in COMPARISON_WORDS + TYPE_WORDS if word in text]
    assert not offenders, offenders


def test_shown_only_in_the_consented_summary(tmp_path: Path) -> None:
    import io
    from contextlib import redirect_stderr, redirect_stdout

    from git_fixture import commit, init_repo
    from tep_cli.__main__ import main
    from tep_core.identity_init import render_identity_template

    repo = init_repo(tmp_path / "repo")
    for index in range(30):
        commit(
            repo,
            email="dev@example.com",
            date=f"2025-02-{(index % 27) + 1:02d}",
            message=f"feat: {index}",
            filename=f"src/mod_{index % 3}.py",
            name="Dev",
        )
    template = render_identity_template("dev", ["dev@example.com"])
    consented = tmp_path / "consented.toml"
    consented.write_text(
        template.replace("# consent = ", "consent = ").replace("# authority = ", "authority = "),
        encoding="utf-8",
    )
    plain = tmp_path / "plain.toml"
    plain.write_text(template, encoding="utf-8")

    def render(identity: Path) -> str:
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            assert main(["actor", "dev", str(repo), "--identity", str(identity)]) == 0
        return out.getvalue()

    assert HEADING in render(consented)
    assert HEADING not in render(plain)


@pytest.mark.parametrize("doc", ["docs/trait-profile.md", "docs/en/trait-profile.md"])
def test_documented_thresholds_are_the_code(doc: str) -> None:
    """The table in the docs and THRESHOLDS/HYPOTHESES are one fact in two places."""
    rows: dict[str, tuple[str, str]] = {}
    inside = False
    for line in (ROOT / doc).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = "trait_hypotheses.THRESHOLDS" in line
            continue
        if inside and line.startswith("| `"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            rows[cells[0].strip("`")] = (cells[1], cells[2])
    expected = {key: (hyp.HYPOTHESES[key], hyp.THRESHOLDS[key]) for key in hyp.THRESHOLDS}
    diffs = {
        key: (rows.get(key), expected.get(key))
        for key in set(rows) | set(expected)
        if rows.get(key) != expected.get(key)
    }
    assert not diffs, (doc, "(docs, code)", diffs)


@pytest.mark.parametrize(
    ("merges", "n", "shown"),
    [(40, 120, True), (40, 121, False), (21, 241, False), (19, 30, False), (20, 60, True)],
)
def test_integrator_needs_a_third_of_the_persons_commits(merges: int, n: int, shown: bool) -> None:
    """A count alone fired for 11 of 15 OSS contributors; the share tells people apart."""
    report = _report(
        coordination_profile={
            "git": {
                "merge_commit_count": {"kind": "observed", "value": merges},
                "merge_commit_share": {
                    "kind": "observed",
                    "value": round(merges / n, 4),
                    "sample_size": n,
                    "count": merges,
                },
            }
        }
    )
    assert (hyp.HYPOTHESES["integrator"] in _text(report)) is shown, (merges, n)
