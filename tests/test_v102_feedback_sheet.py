"""v1.0.2a1: `grift me --feedback-sheet`, test_only visibility, and history-structure notice."""

from __future__ import annotations

import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from git_fixture import commit, init_repo

from tep_cli.__main__ import main
from tep_core.verify import VERIFIED, verify_report


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def test_me_feedback_sheet_and_test_only_table_column_and_history_note(tmp_path: Path) -> None:
    repo = tmp_path / "split-test-repo"
    init_repo(repo)
    # Developer separates production commits and test-only commits on a linear history.
    for i in range(1, 22):
        commit(
            repo,
            email="split@example.com",
            name="Split Dev",
            date=f"2026-01-{i:02d}",
            message=f"feat: implement {i}",
            filename=f"src/mod_{i}.py",
            content=f"val = {i}\n",
        )
    for i in range(1, 9):
        commit(
            repo,
            email="split@example.com",
            name="Split Dev",
            date=f"2026-02-{i:02d}",
            message=f"test: add separate test {i}",
            filename=f"tests/test_mod_{i}.py",
            content=f"def test_{i}():\n    assert True\n",
        )

    out_dir = tmp_path / "me-out"
    saved_id = tmp_path / "id.toml"
    code, _o, err = _run(
        [
            "me",
            str(repo),
            "--email",
            "split@example.com",
            "--yes",
            "--detail",
            "--feedback-sheet",
            "--save-identity",
            str(saved_id),
            "--format",
            "both",
            "--out",
            str(out_dir),
        ]
    )
    assert code == 0, err
    md = (out_dir / "me.md").read_text(encoding="utf-8")
    json_text = (out_dir / "me.json").read_text(encoding="utf-8")

    # Table explicitly separates same-commit test co-change and test-only commits.
    assert "テスト併修（同一コミット）" in md
    assert "単独テスト変更" in md
    assert "8 件" in md
    assert "テスト集計注記" in md
    # Linear history structure note appears because there are no merge commits.
    assert "履歴構造注記" in md
    # Feedback sheet is appended to Markdown only and covers both composite & single hypotheses.
    sheet = md.split("## 実地フィードバック記入欄（Blind Pilot 予備調査）", 1)[1]
    assert "[ ] 実態と合致 / [ ] 一部違和感 / [ ] チームのGit運用ルール由来" in sheet
    assert "自由記述" in sheet
    assert "傾向 (split-test-repo): [複合観測]" in sheet
    assert "特性仮説 (split-test-repo): [単一観測]" in sheet
    # Feedback sheet never leaks into JSON and does not affect verify.
    assert "実地フィードバック" not in json_text
    assert "実態と合致" not in json_text
    res = verify_report(out_dir / "me.json", repo, saved_id)
    assert res.status == VERIFIED, (res.status, res.differences, res.notes)


def test_me_feedback_sheet_multi_repo_includes_cross_composite_and_single(tmp_path: Path) -> None:
    repos: list[Path] = []
    for r_idx in range(4):
        repo = tmp_path / f"proj-{r_idx + 1}"
        init_repo(repo)
        # Span 14 months with production + test co-change so cross hypotheses,
        # composite patterns, and single-observation hypotheses all fire.
        for m in range(14):
            year = 2025 + m // 12
            month = (m % 12) + 1
            for d in (5, 18):
                commit(
                    repo,
                    email="multi@example.com",
                    name="Multi Dev",
                    date=f"{year}-{month:02d}-{d:02d}",
                    message=f"feat: repo {r_idx + 1} change {m}-{d}",
                    filename=f"src/service_{r_idx}_{m}_{d}.py",
                    content=f"x = {r_idx * 1000 + m * 10 + d}\n",
                )
        repos.append(repo)

    out_dir = tmp_path / "me-multi"
    saved_id = tmp_path / "multi-id.toml"
    code, _o, err = _run(
        [
            "me",
            *map(str, repos),
            "--email",
            "multi@example.com",
            "--yes",
            "--window",
            "all",
            "--as-of",
            "2026-03-01",
            "--feedback-sheet",
            "--save-identity",
            str(saved_id),
            "--format",
            "both",
            "--out",
            str(out_dir),
        ]
    )
    assert code == 0, err
    md = (out_dir / "me.md").read_text(encoding="utf-8")
    json_text = (out_dir / "me.json").read_text(encoding="utf-8")
    sheet = md.split("## 実地フィードバック記入欄（Blind Pilot 予備調査）", 1)[1]
    assert "横断傾向 1: [複合観測]" in sheet
    assert "横断仮説 1: [横断観測]" in sheet
    assert "傾向 (proj-1): [複合観測]" in sheet
    assert "特性仮説 (proj-1): [単一観測]" in sheet
    assert "実地フィードバック" not in json_text
    code, out, _err = _run(
        ["verify", str(out_dir), "--identity", str(saved_id), "--repos", *map(str, repos)]
    )
    assert code == 0 and out.startswith("VERIFIED"), out
