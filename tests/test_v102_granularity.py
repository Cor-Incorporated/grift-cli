"""v1.0.2a1: deterministic change_granularity (median/IQR) and new/modify commit counts."""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import os

from git_fixture import git, init_repo

from tep_cli.__main__ import main
from tep_core.granularity import summarize_granularity
from tep_core.schema_v2 import validate_report_v2
from tep_core.verify import VERIFIED, verify_report


def _multi_commit(repo: Path, date: str, message: str, files: dict[str, str]) -> None:
    for rel, body in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
        git(repo, "add", rel)
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Alice Dev",
        "GIT_AUTHOR_EMAIL": "alice@example.com",
        "GIT_AUTHOR_DATE": f"{date}T12:00:00",
        "GIT_COMMITTER_NAME": "Alice Dev",
        "GIT_COMMITTER_EMAIL": "alice@example.com",
        "GIT_COMMITTER_DATE": f"{date}T12:00:00",
    }
    git(repo, "commit", "-m", message, env=env)


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def test_granularity_suppresses_median_below_20_but_keeps_file_change_mode_counts() -> None:
    records = [
        {
            "lines_changed": 10,
            "files_changed": 1,
            "has_new_file": True,
            "has_modify_existing": False,
        },
        {
            "lines_changed": 20,
            "files_changed": 2,
            "has_new_file": False,
            "has_modify_existing": True,
        },
        {
            "lines_changed": 30,
            "files_changed": 3,
            "has_new_file": True,
            "has_modify_existing": True,
        },
    ]
    res = summarize_granularity(records)
    assert res["kind"] == "observed"
    assert res["lines_changed"]["kind"] == "not_observed"
    assert res["lines_changed"]["reason"] == "insufficient_population"
    assert res["lines_changed"]["population"] == 3
    assert res["files_changed"]["kind"] == "not_observed"
    assert res["file_change_mode"]["kind"] == "observed"
    assert res["file_change_mode"]["denominator"] == 3
    assert res["file_change_mode"]["new_file_commits"] == 2
    assert res["file_change_mode"]["modify_existing_commits"] == 2
    assert res["file_change_mode"]["mixed_commits"] == 1


def test_granularity_computes_exact_inclusive_quartiles_and_iqr_at_n_ge_20() -> None:
    # 1..21 -> Q1 = 6.0, median = 11.0, Q3 = 16.0, IQR = 10.0 (inclusive R-7)
    records = [
        {
            "lines_changed": i,
            "files_changed": (i % 5) + 1,
            "has_new_file": i <= 10,
            "has_modify_existing": i >= 8,
        }
        for i in range(1, 22)
    ]
    res = summarize_granularity(records)
    lc = res["lines_changed"]
    assert lc["kind"] == "observed"
    assert lc["q1"] == 6.0
    assert lc["median"] == 11.0
    assert lc["q3"] == 16.0
    assert lc["iqr"] == 10.0
    assert lc["population"] == 21
    mode = res["file_change_mode"]
    assert mode["denominator"] == 21
    assert mode["new_file_commits"] == 10
    assert mode["modify_existing_commits"] == 14
    assert mode["mixed_commits"] == 3


def test_report_v2_and_person_v1_emit_change_granularity_and_verify(tmp_path: Path) -> None:
    repo = tmp_path / "gran-repo"
    init_repo(repo)
    # 21 commits: first adds new files, later commits modify existing files and occasionally add new files
    for i in range(1, 22):
        day = f"2026-01-{i:02d}"
        if i <= 5:
            files = {f"src/mod_{i}.py": "\n".join(f"x{k} = {k}" for k in range(i)) + "\n"}
        elif i <= 10:
            files = {
                "src/mod_1.py": f"# update {i}\n"
                + "\n".join(f"v{k} = {k}" for k in range(i))
                + "\n",
                f"src/extra_{i}.py": f"extra = {i}\n",
            }
        else:
            files = {"src/mod_1.py": f"# modify {i}\nval = {i}\n"}
        _multi_commit(repo, day, f"feat: change {i}", files)

    out_json = tmp_path / "repo.json"
    code, _o, err = _run(["repo", str(repo), "--format", "json", "--out", str(out_json)])
    assert code == 0, err
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert validate_report_v2(report) == []

    gran = report["change_granularity"]
    assert gran["kind"] == "observed"
    assert gran["lines_changed"]["kind"] == "observed"
    assert gran["files_changed"]["kind"] == "observed"
    assert gran["file_change_mode"]["denominator"] == 21
    assert gran["file_change_mode"]["new_file_commits"] == 10
    assert gran["file_change_mode"]["modify_existing_commits"] == 16
    assert gran["file_change_mode"]["mixed_commits"] == 5

    res = verify_report(out_json, repo)
    assert res.status == VERIFIED, (res.status, res.differences, res.notes)
