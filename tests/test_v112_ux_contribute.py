"""v1.1.2 tests: TTY headline + dig menu, `grift output` UX/columns, and `grift contribute` v2."""

from __future__ import annotations

import csv
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from git_fixture import commit, git, init_repo
from tep_cli.__main__ import main
from tep_core.contribution_v2 import (
    OBSERVATION_MATCH_CHOICES,
    validate_v2_payload,
)
from tep_core.person_render import (
    render_person_headline,
    render_person_table,
    render_person_traits_and_questions,
)

# Import forbidden-vocab gate directly
import importlib.util

_VOCAB_SPEC = importlib.util.spec_from_file_location(
    "check_forbidden_vocab",
    Path(__file__).resolve().parents[1] / "scripts" / "check_forbidden_vocab.py",
)
assert _VOCAB_SPEC is not None and _VOCAB_SPEC.loader is not None
_VOCAB_MOD = importlib.util.module_from_spec(_VOCAB_SPEC)
_VOCAB_SPEC.loader.exec_module(_VOCAB_MOD)


class _TTYBuffer(io.StringIO):
    def isatty(self) -> bool:
        return True


def _make_rich_repo(
    path: Path,
    *,
    count: int = 24,
    email: str = "alice@example.com",
    name: str = "Alice",
    tag: str | None = None,
) -> Path:
    repo = init_repo(path)
    prefix = tag or path.name
    git(repo, "config", "user.email", email)
    git(repo, "config", "user.name", name)
    for idx in range(count):
        day = f"2026-01-{(idx % 28) + 1:02d}"
        prod_file = f"src/{prefix}_core.py" if idx >= 5 else f"src/{prefix}_mod_{idx}.py"
        msg = f"fix({prefix}): refine core {idx}" if idx % 6 == 0 and idx > 0 else f"feat({prefix}): add work {idx}"
        if idx % 2 == 0:
            # Co-change production + test in same commit
            (repo / prod_file).parent.mkdir(parents=True, exist_ok=True)
            (repo / prod_file).write_text(f"{prefix}_val = {idx}\n" * (idx + 3), encoding="utf-8")
            (repo / "tests").mkdir(parents=True, exist_ok=True)
            (repo / "tests" / f"test_{prefix}_core.py").write_text(
                f"def test_{prefix}_{idx}():\n    assert {idx} == {idx}\n", encoding="utf-8"
            )
            git(repo, "add", prod_file, f"tests/test_{prefix}_core.py")
            env = {
                "GIT_AUTHOR_NAME": name,
                "GIT_AUTHOR_EMAIL": email,
                "GIT_COMMITTER_NAME": name,
                "GIT_COMMITTER_EMAIL": email,
                "GIT_AUTHOR_DATE": f"{day}T12:00:00Z",
                "GIT_COMMITTER_DATE": f"{day}T12:00:00Z",
            }
            import os
            import subprocess

            merged = os.environ.copy()
            merged.update(env)
            subprocess.run(
                ["git", "-C", str(repo), "commit", "-q", "-m", msg],
                check=True,
                env=merged,
            )
        else:
            commit(
                repo,
                email=email,
                name=name,
                date=day,
                message=msg,
                filename=prod_file,
                content=f"x = {idx}\n" * (idx + 2),
            )
    return repo


# ---------------------------------------------------------------------------
# 1. `grift me` TTY 15-line headline + [1]-[4] dig menu + `--full`
# ---------------------------------------------------------------------------


def test_me_tty_headline_and_dig_menu_zero_rescan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_rich_repo(tmp_path / "app-alpha", count=24)
    monkeypatch.chdir(tmp_path)

    # Interactive session:
    #   consent -> "yes"
    #   menu -> "1" (traits & questions)
    #   menu -> "2" -> "c" (save CSV from in-memory bundle)
    #   menu -> "4" (45-line full factsheet)
    #   menu -> "q" (clean exit)
    fake_in = _TTYBuffer("yes\n1\n2\nc\n4\nq\n")
    fake_out = _TTYBuffer()
    fake_err = _TTYBuffer()
    monkeypatch.setattr("sys.stdin", fake_in)

    # Prove zero git re-scans during menu actions by wrapping collect_person_data
    import tep_cli.me_cmd as me_cmd_mod

    collect_calls = 0
    orig_collect = me_cmd_mod.collect_person_data

    def _counting_collect(*a, **kw):
        nonlocal collect_calls
        collect_calls += 1
        return orig_collect(*a, **kw)

    monkeypatch.setattr(me_cmd_mod, "collect_person_data", _counting_collect)

    with redirect_stdout(fake_out), redirect_stderr(fake_err):
        code = main(["me", str(repo), "--email", "alice@example.com"])

    assert code == 0
    assert collect_calls == 1
    out = fake_out.getvalue()
    err = fake_err.getvalue()

    # Headline printed first (~15 lines), then [1], then [4] full summary
    assert "条件合致した行動特性（根拠・基準は [1] または --full）" in out or "条件合致した行動特性:" in out
    assert "の行動特性と確認観点" in out
    assert "## 3. 対象プロジェクト一覧" in out
    assert "掘り下げメニュー" in err
    assert "✔ ファイルに保存しました:" in err

    csv_file = tmp_path / "grift-projects.csv"
    assert csv_file.is_file()
    rows = list(csv.DictReader(io.StringIO(csv_file.read_text(encoding="utf-8"))))
    assert len(rows) == 1
    assert rows[0]["lines_median"] != ""
    assert rows[0]["modify_existing_pct"] != ""

    assert not _VOCAB_MOD.violations(out)


def test_me_tty_full_flag_skips_menu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _make_rich_repo(tmp_path / "app-beta", count=24)
    fake_in = _TTYBuffer("yes\n")
    fake_out = _TTYBuffer()
    fake_err = _TTYBuffer()
    monkeypatch.setattr("sys.stdin", fake_in)

    with redirect_stdout(fake_out), redirect_stderr(fake_err):
        code = main(["me", str(repo), "--email", "alice@example.com", "--full"])

    assert code == 0
    out = fake_out.getvalue()
    err = fake_err.getvalue()
    assert "## 1. 開発実績・スタイルの要約" in out
    assert "## 3. 対象プロジェクト一覧" in out
    assert "掘り下げメニュー" not in err


def test_me_tty_empty_enter_clean_exit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _make_rich_repo(tmp_path / "app-gamma", count=24)
    fake_in = _TTYBuffer("yes\n\n")
    fake_out = _TTYBuffer()
    fake_err = _TTYBuffer()
    monkeypatch.setattr("sys.stdin", fake_in)

    with redirect_stdout(fake_out), redirect_stderr(fake_err):
        code = main(["me", str(repo), "--email", "alice@example.com"])

    assert code == 0
    lines = fake_out.getvalue().splitlines()
    assert 8 <= len(lines) <= 22, f"expected ~15-line headline, got {len(lines)}"
    assert not _VOCAB_MOD.violations(fake_out.getvalue())


def test_headline_and_traits_renderers_have_zero_forbidden_vocab(tmp_path: Path) -> None:
    repo = _make_rich_repo(tmp_path / "app-vocab", count=24)
    out = tmp_path / "me.json"
    assert (
        main(
            [
                "me",
                str(repo),
                "--email",
                "alice@example.com",
                "--yes",
                "--format",
                "json",
                "--out",
                str(out),
            ]
        )
        == 0
    )
    from tep_cli.output_cmd import _load_from_json

    cid, person, _doc, actor_reports = _load_from_json(out)
    headline = render_person_headline(cid, person, actor_reports=actor_reports)
    traits = render_person_traits_and_questions(cid, person, actor_reports=actor_reports)
    table = render_person_table(cid, person, actor_reports=actor_reports)
    assert not _VOCAB_MOD.violations(headline)
    assert not _VOCAB_MOD.violations(traits)
    assert not _VOCAB_MOD.violations(table)


# ---------------------------------------------------------------------------
# 2. `grift output` consent wording, `--save`, save confirmation, granularity columns
# ---------------------------------------------------------------------------


def test_output_consent_uses_grift_output_and_stdout_shows_unsaved_notice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_rich_repo(tmp_path / "app-out", count=24)
    monkeypatch.chdir(tmp_path)

    code = main(["output", str(repo), "--email", "alice@example.com", "--yes"])
    assert code == 0
    captured = capsys.readouterr()

    assert "grift output は、" in captured.err
    assert "grift me は、" not in captured.err
    assert "ℹ 画面に表示しました（ファイル未保存。保存するには --save または -o <FILE> を指定）" in captured.err
    assert not (tmp_path / "grift-projects.md").exists()
    assert not (tmp_path / ".grift").exists()

    # Table now includes granularity + modify/new columns
    assert "変更粒度（中央値・IQR）" in captured.out
    assert "既存改修 / 新規追加" in captured.out
    assert "IQR" in captured.out
    assert "改修" in captured.out


def test_output_save_flag_and_adr0007_small_repo_columns(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _make_rich_repo(workspace / "big-repo", count=24)
    _make_rich_repo(workspace / "small-repo", count=8)
    monkeypatch.chdir(tmp_path)

    # 1. Markdown --save
    assert main(["output", str(workspace), "--email", "alice@example.com", "--yes", "--save"]) == 0
    err_md = capsys.readouterr().err
    saved_md = (tmp_path / "grift-projects.md").resolve()
    assert saved_md.is_file()
    assert f"✔ ファイルに保存しました: {saved_md}" in err_md
    md_text = saved_md.read_text(encoding="utf-8")
    assert "n<20" in md_text

    # 2. CSV --save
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
                "--save",
            ]
        )
        == 0
    )
    err_csv = capsys.readouterr().err
    saved_csv = (tmp_path / "grift-projects.csv").resolve()
    assert saved_csv.is_file()
    assert f"✔ ファイルに保存しました: {saved_csv}" in err_csv

    rows = {r["project"]: r for r in csv.DictReader(io.StringIO(saved_csv.read_text(encoding="utf-8")))}
    assert rows["big-repo"]["lines_median"] != ""
    assert rows["big-repo"]["lines_iqr"] != ""
    assert rows["big-repo"]["modify_existing_pct"] != ""
    assert rows["big-repo"]["new_file_pct"] != ""
    # ADR-0007: n < 20 suppresses median/IQR/pct to empty string while keeping integer counts
    assert rows["small-repo"]["lines_median"] == ""
    assert rows["small-repo"]["modify_existing_pct"] == ""
    assert int(rows["small-repo"]["file_mode_denominator"]) == 8


# ---------------------------------------------------------------------------
# 3. `grift contribute` v2 on-the-fly, new metric buckets, observation_match
# ---------------------------------------------------------------------------


def test_contribute_on_the_fly_v2_buckets_and_observation_match(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _make_rich_repo(tmp_path / "contrib-repo", count=24)
    out_file = tmp_path / "payload.json"

    # Without .grift/report.json and WITHOUT --dry-run, analyzes on-the-fly as report-v2
    code = main(
        [
            "contribute",
            str(repo),
            "--door",
            "public-pr",
            "--observation-match",
            "matches_practice",
            "--yes",
            "--out",
            str(out_file),
        ]
    )
    assert code == 0, capsys.readouterr().err
    assert not (repo / ".grift").exists()

    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["contribution_schema"] == "tep-contribution-v2"
    assert payload["privacy_profile"] == "aggregate"
    assert payload["door"] == "public-pr"
    assert payload["data"]["observation_match"] == "matches_practice"

    measurements = payload["data"]["measurements"]
    # New v1.1.2 metric sections must be present and bucketed (zero raw numbers)
    assert "change_granularity" in measurements
    assert "lines_changed" in measurements["change_granularity"]
    assert "median_bucket" in measurements["change_granularity"]["lines_changed"]
    assert "file_change_mode" in measurements["change_granularity"]
    assert "modify_existing_commits_bucket" in measurements["change_granularity"]["file_change_mode"]

    assert "verification_profile" in measurements
    assert "production_test_cochange" in measurements["verification_profile"]
    prod_tc = measurements["verification_profile"]["production_test_cochange"]
    assert "value_bucket" in prod_tc
    assert "cochanged_bucket" in prod_tc

    assert "rework" in measurements
    assert "corrective_rework_rate" in measurements["rework"]
    assert "path_retouch_rate" in measurements["rework"]

    assert validate_v2_payload(payload, for_public_intake=True) == []


def test_contribute_observation_match_omitted_when_unspecified_and_v1_compat(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _make_rich_repo(tmp_path / "compat-repo", count=24)
    out_v2 = tmp_path / "v2.json"
    assert main(["contribute", str(repo), "--door", "public-pr", "--yes", "--out", str(out_v2)]) == 0
    payload_v2 = json.loads(out_v2.read_text(encoding="utf-8"))
    assert "observation_match" not in payload_v2["data"]
    assert validate_v2_payload(payload_v2, for_public_intake=True) == []

    # Legacy --report <report-v1.json> still produces tep-contribution-v1
    from tep_core.analyze import analyze_repository
    from tep_core.identity import empty_identity
    from tep_core.lineage import Lineage

    v1_report = analyze_repository(repo, empty_identity(), Lineage(), scope="repo")
    v1_path = tmp_path / "legacy-v1.json"
    v1_path.write_text(json.dumps(v1_report), encoding="utf-8")
    out_v1 = tmp_path / "v1-contrib.json"
    assert main(["contribute", "--report", str(v1_path), "--yes", "--out", str(out_v1)]) == 0
    payload_v1 = json.loads(out_v1.read_text(encoding="utf-8"))
    assert payload_v1["contribution_schema"] == "tep-contribution-v1"


def test_contribute_parent_dir_interactive_tty_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = tmp_path / "dev-parent"
    workspace.mkdir()
    _make_rich_repo(workspace / "repo-one", count=24)
    _make_rich_repo(workspace / "repo-two", count=24)

    fake_in = _TTYBuffer("1\n")
    fake_out = _TTYBuffer()
    fake_err = _TTYBuffer()
    monkeypatch.setattr("sys.stdin", fake_in)

    with redirect_stdout(fake_out), redirect_stderr(fake_err):
        code = main(["contribute", str(workspace), "--dry-run"])

    assert code == 0
    assert "tep-contribution-v2" in fake_out.getvalue()
    assert "選択してください" in fake_err.getvalue()


@pytest.mark.parametrize("choice", OBSERVATION_MATCH_CHOICES)
def test_all_observation_match_choices_accepted(tmp_path: Path, choice: str) -> None:
    repo = _make_rich_repo(tmp_path / f"repo-{choice}", count=24)
    out = tmp_path / f"{choice}.json"
    assert (
        main(
            [
                "contribute",
                str(repo),
                "--door",
                "public-pr",
                "--observation-match",
                choice,
                "--yes",
                "--out",
                str(out),
            ]
        )
        == 0
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["data"]["observation_match"] == choice
    assert validate_v2_payload(payload, for_public_intake=True) == []
