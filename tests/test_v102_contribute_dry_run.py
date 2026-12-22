"""v1.0.2a1: `grift contribute --dry-run` full payload + privacy verification checklist."""

from __future__ import annotations

import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from git_fixture import commit, init_repo

from tep_cli.__main__ import main
from tep_core.contribute import inspect_contribution_privacy


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def test_contribute_dry_run_prints_payload_and_checklist_without_writing(tmp_path: Path) -> None:
    repo = tmp_path / "private-analytics-repo"
    init_repo(repo)
    commit(
        repo,
        email="secret.author@corp.example",
        name="Secret Author",
        date="2026-01-10",
        message="feat: initial",
        filename="src/core.py",
        content="def run():\n    return 42\n",
    )
    report_path = tmp_path / "out" / "report.json"
    code_r, _o, err_r = _run(["repo", str(repo), "--format", "json", "--out", str(report_path)])
    assert code_r == 0, err_r

    out_contrib = tmp_path / "should-not-be-created.json"
    code, out, err = _run(
        [
            "contribute",
            str(report_path),
            "--dry-run",
            "--out",
            str(out_contrib),
        ]
    )
    assert code == 0, (out, err)
    assert not out_contrib.exists(), "--dry-run must not write any file"
    assert "contribution dry-run (nothing written or sent)" in out
    assert "privacy verification checklist" in out
    assert "[PASS] コード本文" in out
    assert "[PASS] ファイルパス" in out
    assert "[PASS] 生メールアドレス" in out
    assert "[PASS] 実リポジトリ名" in out
    assert "[PASS] 実作者名" in out
    assert "Overall: PASS" in out
    for secret in (
        "private-analytics-repo",
        "Secret Author",
        "secret.author@corp.example",
        str(tmp_path),
    ):
        assert secret not in out


def test_inspect_contribution_privacy_catches_all_five_leak_categories() -> None:
    source_report = {
        "repository": {"name": "corp-secret-repo", "remote": "https://example.com/corp/secret"},
        "actor_directory": {"actors": [{"actor_id": "alice-id", "display_name": "Alice Secret"}]},
    }
    leaky_payload = {
        "contribution_schema": "tep-contribution-v2",
        "privacy_profile": "aggregate",
        "diff": "print('secret')",
        "local_path": "/Users/alice/work/corp-secret-repo",
        "note": "contact alice@corp.example in corp-secret-repo by Alice Secret",
    }
    result = inspect_contribution_privacy(leaky_payload, source_report=source_report)
    assert result["passed"] is False
    for category in (
        "code_content",
        "file_paths",
        "raw_emails",
        "repository_identity",
        "actor_identity",
    ):
        assert result["checks"][category], f"expected failure for {category}"
