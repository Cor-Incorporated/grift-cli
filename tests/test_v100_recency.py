"""Which period the person view counts, and when the evidence of a tendency happened
(1.0.0a1, ADR-0008 R3/R4).

Tendencies are judged on the whole history by default, because a period filter would
erase the difference between finishing work in one burst and keeping it up for years.
What the reader needs is when the supporting changes happened and how many are recent.

Falsification pairs:

- every tendency names the period of its supporting changes; with a recent window it
  says how many fall inside, and with none there the sentence takes the past form
  (dropping the past form or the count fails these tests);
- a period shorter than a tendency needs says it cannot be judged instead of saying
  nothing;
- the window is one for every project of a run, recorded in person-v1 and recomputed
  by grift verify (editing it is a MISMATCH).
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from git_fixture import commit, init_repo
from tep_cli.__main__ import main
from tep_core import patterns
from tep_core.patterns import evaluate, pattern_lines
from tep_core.timeline import densest_window_span, recent_window, summarize

EMAIL = "kt@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _record(day: str, *, production: bool = True, test: bool = False) -> dict:
    areas = ["backend", "test"] if test else (["backend"] if production else ["docs"])
    return {
        "sha": day,
        "day": day,
        "production": production,
        "test": test,
        "docs_only": not production and not test,
        "fix": False,
        "areas": areas,
    }


def _monthly(first_year: int, months: int) -> list[dict]:
    return [
        _record(f"{first_year + index // 12}-{index % 12 + 1:02d}-15", test=True)
        for index in range(months)
    ]


def _steady(found: list[dict]) -> dict:
    return next(item for item in found if item["key"] == "steady_maintenance")


def test_recent_window_is_365_days_ending_on_the_anchor() -> None:
    assert recent_window("2025-12-31") == ("2025-01-01", "2025-12-31")
    assert recent_window("2024-12-31") == ("2024-01-02", "2024-12-31")  # leap year


def test_a_tendency_without_recent_support_takes_the_past_form() -> None:
    found = evaluate(summarize(_monthly(2020, 24), recent=recent_window("2025-06-30")))
    steady = _steady(found)
    assert steady["support"] == {"n": 24, "first": "2020-01-15", "last": "2021-12-15", "recent": 0}
    text = "\n".join(pattern_lines(found, "### x"))
    assert patterns.PAST_PATTERNS["steady_maintenance"] in text
    assert f"- {patterns.PATTERNS['steady_maintenance']}\n" not in text
    assert "直近1年（2024-07-01〜2025-06-30）: 0/24 件（0%）" in text
    assert "対象期間: 2020-01-15〜2021-12-15" in text


def test_a_tendency_with_recent_support_says_how_much() -> None:
    found = evaluate(summarize(_monthly(2020, 24), recent=recent_window("2021-12-31")))
    assert _steady(found)["support"]["recent"] == 12
    text = "\n".join(pattern_lines(found, "### x"))
    assert patterns.PATTERNS["steady_maintenance"] in text
    assert patterns.PAST_PATTERNS["steady_maintenance"] not in text
    assert "直近1年（2021-01-01〜2021-12-31）: 12/24 件（50%）" in text


def test_without_a_recent_window_the_period_is_still_named() -> None:
    found = evaluate(summarize(_monthly(2020, 24)))
    assert "recent" not in _steady(found)["support"]
    text = "\n".join(pattern_lines(found, "### x"))
    assert patterns.PATTERNS["steady_maintenance"] in text
    assert "対象期間: 2020-01-15〜2021-12-15" in text and "直近" not in text


def test_the_sprint_window_is_the_latest_of_the_densest() -> None:
    days = [f"2020-03-{day:02d}" for day in range(1, 11)] + [
        f"2024-03-{day:02d}" for day in range(1, 11)
    ]
    assert densest_window_span(days) == (10, "2024-03-01", "2024-03-10")
    found = evaluate(summarize([_record(day) for day in days], recent=recent_window("2024-12-31")))
    sprint = next(item for item in found if item["key"] == "sprint")
    assert sprint["support"] == {"n": 10, "first": "2024-03-01", "last": "2024-03-10", "recent": 10}


def test_a_short_period_says_what_it_cannot_judge() -> None:
    assert patterns.undecidable(None) == []
    assert patterns.undecidable(364) == ["steady_maintenance"]
    assert patterns.undecidable(29) == ["sprint", "docs_steward", "steady_maintenance"]
    text = "\n".join(pattern_lines([], "### x", cannot_judge=patterns.period_reasons(200)))
    assert (
        "- [未判定] 定期的な手入れ: この期間（200 日）では判断できません（365 日以上の期間が要ります）"
        in text
    )


def test_past_and_cannot_judge_wording_passes_the_vocabulary_gates() -> None:
    import sys

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    sys.path.insert(0, str(root / "tests"))
    from check_forbidden_vocab import violations
    from test_gloss_gates import NORMATIVE
    from test_v090_trait_tables import COMPARISON_WORDS, TYPE_WORDS

    for text in patterns.PAST_PATTERNS.values():
        assert text.endswith("（過去期間の記録 / 直近1年該当なし）"), text
    assert set(patterns.PAST_PATTERNS) == set(patterns.PATTERNS)
    texts = [*patterns.PAST_PATTERNS.values(), *patterns.PATTERN_NAMES.values()]
    offenders = []
    for text in texts:
        offenders += [(text, hit) for hit in violations(text)]
        offenders += [(text, word) for word in NORMATIVE if word in text]
        offenders += [(text, word) for word in COMPARISON_WORDS + TYPE_WORDS if word in text]
    assert not offenders, offenders


def _project(path: Path, months: list[str]) -> Path:
    repo = init_repo(path)
    for index, month in enumerate(months):
        commit(
            repo,
            email=EMAIL,
            date=f"{month}-15",
            message=f"feat: {index}",
            filename=f"src/mod_{index}.py",
            name="Hanako Example",
        )
    return repo


def _months(first_year: int, count: int) -> list[str]:
    return [f"{first_year + index // 12}-{index % 12 + 1:02d}" for index in range(count)]


def _me(repos: list[Path], out: Path, identity: Path, *extra: str) -> tuple[int, str]:
    code, _out, err = _run(
        ["me", *map(str, repos), "--yes", "--email", EMAIL, "--save-identity", str(identity)]
        + ["--detail", "--include-small-details", "--format", "both", "--out", str(out), *extra]
    )
    return code, err


def _section(markdown: str, project: str) -> str:
    return (
        markdown.split(f"### {project} で見られる傾向", 1)[1]
        .split("\n## ", 1)[0]
        .split("###", 1)[0]
    )


def test_one_anchor_for_all_repositories_and_the_old_one_reads_as_past(tmp_path: Path) -> None:
    old = _project(tmp_path / "alpha", _months(2019, 24))  # 2019-01 .. 2020-12
    new = _project(tmp_path / "beta", _months(2023, 30))  # 2023-01 .. 2025-06
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    code, err = _me([old, new], out, identity)
    assert code == 0, err
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert person["window"] == {
        "mode": "recent",
        "since_day": None,
        "as_of": None,
        "anchor_day": "2025-06-15",
        "basis": "latest_head_date",
        "recent_days": 365,
        "recent_since": "2024-06-16",
        "period_days": None,
    }
    markdown = (out / "me.md").read_text(encoding="utf-8")
    assert patterns.PAST_PATTERNS["steady_maintenance"] in _section(markdown, "alpha")
    assert patterns.PATTERNS["steady_maintenance"] in _section(markdown, "beta")
    assert "直近1年（2024-06-16〜2025-06-15）" in markdown

    argv = ["verify", str(out), "--identity", str(identity), "--repos", str(old), str(new)]
    code, stdout, _err = _run(argv)
    assert code == 0 and stdout.startswith("VERIFIED"), stdout
    person["window"]["anchor_day"] = "2026-01-01"
    (out / "me.json").write_text(json.dumps(person), encoding="utf-8")
    code, stdout, _err = _run(argv)
    assert code == 1 and "window.anchor_day" in stdout, stdout


def test_a_period_counts_only_its_changes_and_names_what_it_cannot_judge(tmp_path: Path) -> None:
    first = _project(tmp_path / "alpha", _months(2023, 30))  # 2023-01 .. 2025-06
    second = _project(tmp_path / "beta", _months(2025, 3))
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    code, err = _me([first, second], out, identity, "--since", "2025-01-01")
    assert code == 0, err
    person = json.loads((out / "me.json").read_text(encoding="utf-8"))
    assert person["window"]["mode"] == "period" and person["window"]["period_days"] == 166
    assert [row["person_commits"] for row in person["projects"]] == [6, 3]
    markdown = (out / "me.md").read_text(encoding="utf-8")
    assert "表と傾向は、2025-01-01〜2025-06-15 の変更だけで数えています" in markdown
    assert "[未判定] 定期的な手入れ: この期間（166 日）では判断できません" in _section(
        markdown, "alpha"
    )
    code, stdout, _err = _run(
        ["verify", str(out), "--identity", str(identity), "--repos", str(first), str(second)]
    )
    assert code == 0 and stdout.startswith("VERIFIED"), stdout


def test_the_whole_history_names_the_period_without_recency(tmp_path: Path) -> None:
    old = _project(tmp_path / "alpha", _months(2019, 24))
    new = _project(tmp_path / "beta", _months(2024, 18))
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    code, err = _me([old, new], out, identity, "--window", "all")
    assert code == 0, err
    markdown = (out / "me.md").read_text(encoding="utf-8")
    alpha = _section(markdown, "alpha")
    assert patterns.PATTERNS["steady_maintenance"] in alpha and "直近" not in alpha
    assert "対象期間: 2019-01-15〜2020-12-15" in alpha


def test_an_impossible_period_is_refused_before_anything_is_written(tmp_path: Path) -> None:
    repo = _project(tmp_path / "alpha", _months(2024, 2))
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    code, err = _me([repo], out, identity, "--since", "2030-01-01")
    assert code == 2 and "--since" in err
    assert not out.exists() and not identity.exists()
    code, err = _me([repo], out, identity, "--since", "2024-01-01", "--window", "all")
    assert code == 2 and "--window all" in err


@pytest.mark.parametrize("doc", ["docs/trait-profile.md", "docs/en/trait-profile.md"])
def test_documented_past_wording_and_periods_are_the_code(doc: str) -> None:
    rows: dict[str, tuple[str, str]] = {}
    inside = False
    root = Path(__file__).resolve().parents[1]
    for line in (root / doc).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = "patterns.PAST_PATTERNS" in line
            continue
        if inside and line.startswith("| `"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            rows[cells[0].strip("`")] = (cells[1], cells[2])
    assert set(rows) == set(patterns.PAST_PATTERNS), (doc, sorted(rows))
    for key, (wording, period) in rows.items():
        assert wording == patterns.PAST_PATTERNS[key], (doc, key, wording)
        days = patterns.MIN_PERIOD_DAYS.get(key)
        expected = f"{days} 日" if days else "—"
        assert period.startswith(expected), (doc, key, period, expected)


def test_a_tendency_the_period_cannot_show_is_not_stated() -> None:
    """Review M2: a 10-day period stated the sprint tendency and said it could not judge it."""

    days = [f"2025-03-{day:02d}" for day in range(1, 11)] * 3
    found = evaluate(summarize([_record(day) for day in days]), period_days=10)
    assert "sprint" not in {item["key"] for item in found}
    assert "sprint" in {item["key"] for item in evaluate(summarize([_record(day) for day in days]))}
