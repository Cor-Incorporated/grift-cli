"""v1.1.0 UX refresh tests: compact `grift me`, `grift output`, exclusions, `other` subject,
feedback-sheet cap, `grift help`, and `grift contribute --dry-run` guidance."""

from __future__ import annotations

import csv
import io
import json
import subprocess
from pathlib import Path

import pytest

from git_fixture import commit, init_repo
from tep_cli.__main__ import main


def _make_repo(
    path: Path,
    *,
    count: int,
    email: str = "alice@example.com",
    name: str = "Alice",
    filename: str = "src/app.py",
    with_tests: bool = False,
) -> Path:
    repo = init_repo(path)
    for idx in range(count):
        day = f"2026-01-{(idx % 28) + 1:02d}"
        commit(
            repo,
            email=email,
            name=name,
            date=day,
            message=f"feat({path.name}): change {idx}",
            filename=filename,
            content=f"# {path.name} {idx}\n",
        )
        if with_tests and idx % 2 == 0:
            commit(
                repo,
                email=email,
                name=name,
                date=day,
                message=f"test({path.name}): cover {idx}",
                filename="tests/test_app.py",
                content=f"def test_{idx}(): assert '{path.name}'\n",
            )
    return repo


def _make_shallow_clone(src: Path, dst: Path) -> Path:
    subprocess.run(
        ["git", "clone", "--depth", "1", f"file://{src.resolve()}", str(dst)],
        check=True,
        capture_output=True,
        text=True,
    )
    return dst


def test_me_default_is_compact_summary_and_no_shallow_dump(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = tmp_path / "dev"
    workspace.mkdir()
    # 6 major repos (>=20 commits) + 2 small repos (<20 commits)
    for i in range(6):
        _make_repo(workspace / f"major-{i}", count=22 + i, with_tests=(i < 2))
    _make_repo(workspace / "small-a", count=5)
    _make_repo(workspace / "small-b", count=8)
    # 1 shallow clone of a separate repo
    origin_src = _make_repo(tmp_path / "origin-shallow", count=10)
    _make_shallow_clone(origin_src, workspace / "shallow-copy")

    code = main(["me", str(workspace), "--email", "alice@example.com", "--yes"])
    assert code == 0
    out = capsys.readouterr().out
    lines = out.splitlines()

    # Compact 1-screen summary (target ~40-70 lines)
    assert len(lines) <= 75, f"expected compact summary <=75 lines, got {len(lines)}:\n{out}"
    # No repeated boilerplate
    assert "### この記録の使い方" not in out
    assert "### 数字の読み方と限界" not in out
    # No feedback sheet by default
    assert "## 実地フィードバック記入欄" not in out
    # Top 5 shown + remaining folded
    assert "major-5" in out
    assert "小規模（20件未満）" in out
    # Shallow clone gets 1-line note and never dumps TEP 証拠レポート
    assert "git fetch --unshallow" in out
    assert "# TEP 証拠レポート" not in out
    assert "## TEP 証拠レポート" not in out
    # Next-step guidance footer
    assert "grift output" in out
    assert "grift contribute --dry-run" in out


def test_output_table_csv_detail_json_verify_and_from_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = tmp_path / "dev"
    workspace.mkdir()
    _make_repo(workspace / "alpha", count=24, with_tests=True)
    _make_repo(workspace / "beta", count=22)
    _make_repo(workspace / "tiny", count=6)

    # 1. Default style=table shows all repos
    assert main(["output", str(workspace), "--email", "alice@example.com", "--yes"]) == 0
    table_out = capsys.readouterr().out
    assert "のプロジェクト一覧表" in table_out
    assert "alpha" in table_out
    assert "beta" in table_out
    assert "tiny" in table_out

    # 2. CSV export
    csv_path = tmp_path / "projects.csv"
    assert (
        main(
            [
                "output",
                str(workspace),
                "--email",
                "alice@example.com",
                "--yes",
                "--format",
                "csv",
                "-o",
                str(csv_path),
            ]
        )
        == 0
    )
    capsys.readouterr()
    rows = list(csv.DictReader(io.StringIO(csv_path.read_text(encoding="utf-8"))))
    names = {r["project"] for r in rows}
    assert {"alpha", "beta", "tiny"}.issubset(names)

    # 3. Detail mode: single deduplicated boilerplate & small repos folded into summary table
    detail_path = tmp_path / "detail.md"
    assert (
        main(
            [
                "output",
                str(workspace),
                "--email",
                "alice@example.com",
                "--yes",
                "--style",
                "detail",
                "-o",
                str(detail_path),
            ]
        )
        == 0
    )
    capsys.readouterr()
    detail_text = detail_path.read_text(encoding="utf-8")
    assert detail_text.count("この記録の使い方") == 1
    assert detail_text.count("数字の読み方と限界") == 1
    assert "## 小規模プロジェクト一覧" in detail_text
    assert "\n## tiny\n" not in detail_text
    assert "### tiny で見られる傾向" not in detail_text

    # 4. Detail mode with --include-small-details expands small repos too
    detail_all = tmp_path / "detail-all.md"
    assert (
        main(
            [
                "output",
                str(workspace),
                "--email",
                "alice@example.com",
                "--yes",
                "--style",
                "detail",
                "--include-small-details",
                "-o",
                str(detail_all),
            ]
        )
        == 0
    )
    capsys.readouterr()
    detail_all_text = detail_all.read_text(encoding="utf-8")
    assert "\n## tiny\n" in detail_all_text
    assert detail_all_text.count("この記録の使い方") == 1

    # 5. JSON export + grift verify + --from reformat
    json_dir = tmp_path / "json-out"
    id_file = tmp_path / "id.toml"
    assert (
        main(
            [
                "output",
                str(workspace),
                "--email",
                "alice@example.com",
                "--yes",
                "--format",
                "json",
                "--save-identity",
                str(id_file),
                "-o",
                str(json_dir),
            ]
        )
        == 0
    )
    capsys.readouterr()
    me_json = json_dir / "me.json"
    assert me_json.is_file()
    person = json.loads(me_json.read_text(encoding="utf-8"))
    assert person["schema_version"] == "person-v1"
    assert len(person["projects"]) == 3

    # Re-render CSV from saved JSON without rescanning
    csv_from = tmp_path / "from.csv"
    assert main(["output", "--from", str(me_json), "--format", "csv", "-o", str(csv_from)]) == 0
    capsys.readouterr()
    rows_from = list(csv.DictReader(io.StringIO(csv_from.read_text(encoding="utf-8"))))
    assert {r["project"] for r in rows_from} == names

    # Independent verification of a per-repo artifact produced by `grift output --format json`
    repo_jsons = sorted((json_dir / "repos").glob("*.json"))
    assert len(repo_jsons) == 3
    alpha_json = json_dir / "repos" / "alpha.json"
    assert alpha_json.is_file()
    vcode = main(
        [
            "verify",
            str(alpha_json),
            "--repo",
            str(workspace / "alpha"),
            "--identity",
            str(id_file),
        ]
    )
    assert vcode == 0


def test_exclude_globs_griftignore_worktree_and_min_commits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = tmp_path / "dev"
    workspace.mkdir()
    main_repo = _make_repo(workspace / "keep-me", count=25)
    _make_repo(workspace / "work-tmp", count=25)
    _make_repo(workspace / "old-archived", count=25)
    _make_repo(workspace / "ignored-by-file", count=25)
    _make_repo(workspace / "small-repo", count=5)

    # Create a linked git worktree under workspace
    wt_dir = workspace / "keep-me-wt"
    subprocess.run(
        ["git", "-C", str(main_repo), "worktree", "add", "-b", "wt-branch", str(wt_dir)],
        check=True,
        capture_output=True,
        text=True,
    )
    # Also create a worktree under .worktrees
    dot_wt = main_repo / ".worktrees" / "sub"
    dot_wt.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "-C", str(main_repo), "worktree", "add", "-b", "wt-sub", str(dot_wt)],
        check=True,
        capture_output=True,
        text=True,
    )

    # .griftignore excludes ignored-by-file
    (workspace / ".griftignore").write_text("# comment\nignored-by-*\n", encoding="utf-8")

    code = main(
        [
            "output",
            str(workspace),
            "--email",
            "alice@example.com",
            "--yes",
            "-x",
            "work*,*-archived",
            "--min-commits",
            "20",
            "--format",
            "csv",
        ]
    )
    assert code == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    projects = [r["project"] for r in rows]
    assert projects == ["keep-me"]


def test_other_area_is_not_subject_when_real_area_exists(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = init_repo(tmp_path / "mostly-other")
    # 15 unclassified (.xyz) commits + 5 doc (README.md) commits
    for idx in range(15):
        commit(
            repo,
            email="alice@example.com",
            name="Alice",
            date=f"2026-01-{(idx % 20) + 1:02d}",
            message=f"chore: asset {idx}",
            filename=f"assets/file_{idx}.xyz",
            content=f"data {idx}\n",
        )
    for idx in range(5):
        commit(
            repo,
            email="alice@example.com",
            name="Alice",
            date=f"2026-02-0{idx + 1}",
            message=f"docs: update {idx}",
            filename="README.md",
            content=f"doc {idx}\n",
        )

    assert (
        main(
            [
                "me",
                str(repo),
                "--email",
                "alice@example.com",
                "--yes",
                "--detail",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "いちばん多いのは種類を分けられなかったファイル" not in out
    assert "いちばん多いのは文書" in out
    assert "なお、分類規則外のファイルを含む変更が 15 件あります。" in out


def test_feedback_sheet_capped_and_feedback_all(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workspace = tmp_path / "dev"
    workspace.mkdir()
    # Create 8 repos so uncapped feedback sheet easily exceeds 15 items
    for i in range(8):
        _make_repo(workspace / f"proj-{i}", count=22 + i, with_tests=True)

    # Capped (--feedback-sheet)
    assert (
        main(
            [
                "me",
                str(workspace),
                "--email",
                "alice@example.com",
                "--yes",
                "--feedback-sheet",
            ]
        )
        == 0
    )
    capped = capsys.readouterr().out
    assert "## 実地フィードバック記入欄" in capped
    assert "--feedback-all" in capped
    capped_items = [ln for ln in capped.splitlines() if ln.startswith("### ")]
    assert 1 <= len(capped_items) <= 15

    # Uncapped (--feedback-all)
    assert (
        main(
            [
                "me",
                str(workspace),
                "--email",
                "alice@example.com",
                "--yes",
                "--feedback-all",
            ]
        )
        == 0
    )
    full = capsys.readouterr().out
    full_items = [ln for ln in full.splitlines() if ln.startswith("### ")]
    assert len(full_items) > len(capped_items)


def test_help_subcommand_and_grouped_options(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["help"]) == 0
    root_help = capsys.readouterr().out
    assert "grift me" in root_help
    assert "grift output" in root_help
    assert "grift contribute" in root_help

    assert main(["help", "me"]) == 0
    me_help = capsys.readouterr().out
    assert "Examples:" in me_help
    assert "対象選択・除外" in me_help
    assert "本人・期間" in me_help
    assert "プライバシー・開示" in me_help
    assert "出力形式" in me_help

    assert main(["help", "output"]) == 0
    out_help = capsys.readouterr().out
    assert "--style" in out_help
    assert "--from" in out_help

    assert main(["help", "does-not-exist"]) == 2
    assert "unknown command" in capsys.readouterr().err


def test_contribute_dry_run_repo_direct_and_parent_guidance(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace = tmp_path / "dev"
    workspace.mkdir()
    repo = _make_repo(workspace / "sample-app", count=12, with_tests=True)

    # 1. Direct repo path with --dry-run works on the fly without writing .grift/
    assert main(["contribute", str(repo), "--dry-run"]) == 0
    dry_out = capsys.readouterr().out
    assert "DRY RUN" in dry_out or "送信前チェック" in dry_out or "payload" in dry_out.lower()
    assert not (repo / ".grift").exists()

    # 2. Bare `grift contribute --dry-run` inside parent folder gives concrete sample command
    monkeypatch.chdir(workspace)
    assert main(["contribute", "--dry-run"]) == 2
    err = capsys.readouterr().err
    assert "sample-app" in err
    assert "grift contribute" in err

    # 3. Passing person-v1 JSON gives specific explanation
    person_file = tmp_path / "me.json"
    person_file.write_text(json.dumps({"schema_version": "person-v1"}), encoding="utf-8")
    assert main(["contribute", str(person_file), "--dry-run"]) == 2
    err2 = capsys.readouterr().err
    assert "person-v1" in err2
    assert "grift contribute" in err2
