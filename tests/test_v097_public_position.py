"""Repo-scope report-v2 shows its position in the published reference (0.9.7, ADR-0004).

Falsification pairs:

- the decile in the Markdown is the one `interpret_metric` computes from the JSON
  values, so a receiver can recompute it from the JSON and the shipped distribution;
- an actor report never carries it (person values are not placed on repo
  distributions);
- a population under 20 states why no position is shown instead of a band;
- the JSON gains no key: the position is rendered from it.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from git_fixture import commit, init_repo
from tep_cli.__main__ import main
from tep_core.reference import interpret_metric
from tep_core.report_v2 import PUBLIC_POSITION_HEADING

AS_OF = "2025-03-01"


def _cli(argv: list[str]) -> str:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    assert code == 0, err.getvalue()
    return out.getvalue()


def _repo(path: Path, commits: int) -> Path:
    repo = init_repo(path)
    for index in range(commits):
        files = [f"src/mod_{index}.py"]
        if index % 4 == 0:
            files.append(f"tests/test_mod_{index}.py")
        for name in files:
            target = repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(f"value = {index}\n", encoding="utf-8")
        commit(
            repo,
            email="dev@example.com",
            date=f"2025-02-{(index % 27) + 1:02d}",
            message=f"feat: {index}" if index % 5 else f"fix: {index}",
            filename=files[0],
            content=f"# {index}\n",
        )
    return repo


def test_repo_markdown_shows_the_decile_the_json_implies(tmp_path: Path) -> None:
    repo = _repo(tmp_path / "repo", 30)
    report_path = tmp_path / "repo.json"
    _cli(["repo", str(repo), "--as-of", AS_OF, "--format", "json", "--out", str(report_path)])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    markdown = _cli(["repo", str(repo), "--as-of", AS_OF, "--format", "md"])
    assert PUBLIC_POSITION_HEADING in markdown
    position = interpret_metric(
        report_scope="repo", metric_id="test_cochange", observation=report["test_cochange"]
    )
    if position.get("kind") == "observed":
        assert f"第{position['decile']}十分位" in markdown
        assert f"公開リポジトリ {position['n']} 件（{position['reference_version']}）" in markdown
    else:
        assert "位置は出していません" in markdown
    assert "interpretation" not in report


def test_small_population_states_the_reason(tmp_path: Path) -> None:
    repo = _repo(tmp_path / "small", 6)
    markdown = _cli(["repo", str(repo), "--as-of", AS_OF, "--format", "md"])
    assert PUBLIC_POSITION_HEADING in markdown
    assert "位置は出していません（母数が 20 件に満たないため）" in markdown
    assert "十分位（下から" not in markdown


def test_actor_reports_never_carry_the_position(tmp_path: Path) -> None:
    repo = _repo(tmp_path / "actor", 30)
    markdown = _cli(["actor", "author", str(repo), "--as-of", AS_OF, "--format", "md", "--detail"])
    assert PUBLIC_POSITION_HEADING not in markdown
