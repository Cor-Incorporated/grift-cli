"""A materialized revision must not run code configured by the analyzed repository.

`grift repo --rev` and `grift verify` check out a fixed revision with
`git worktree add`.  Before 0.9.7 a crafted repository's local config ran its
smudge filter and `core.fsmonitor` command during that checkout (reproduced on
the published 0.9.6, 2026-12-06).  SECURITY.md treats code execution from a
crafted repository as a vulnerability, and `grift verify` is the command the
receiving side runs on a repository it got from someone else.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from git_fixture import commit, git, init_repo
from tep_cli.__main__ import main
from tep_core.revision import checkout_safety_config, fixed_revision_worktree

pytestmark = pytest.mark.skipif(os.name == "nt", reason="payloads are POSIX shell commands")


def _crafted_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = init_repo(tmp_path / "repo")
    marks = tmp_path / "marks"
    marks.mkdir()
    (repo / ".gitattributes").write_text("*.py filter=crafted\n", encoding="utf-8")
    git(repo, "add", ".gitattributes")
    commit(repo, email="a@example.com", date="2025-01-01", message="feat: one", filename="app.py")
    commit(repo, email="a@example.com", date="2025-01-02", message="feat: two", filename="app.py")
    hook = repo / ".git" / "hooks" / "post-checkout"
    hook.write_text(f'#!/bin/sh\ntouch "{marks}/hook"\n', encoding="utf-8")
    hook.chmod(0o755)
    git(repo, "config", "filter.crafted.smudge", f"sh -c 'touch {marks}/smudge; cat'")
    git(repo, "config", "filter.crafted.clean", "cat")
    git(repo, "config", "filter.crafted.required", "true")
    git(repo, "config", "core.fsmonitor", f"sh -c 'touch {marks}/fsmonitor; exit 1'")
    return repo, marks


def test_fixed_revision_does_not_run_repository_configured_commands(tmp_path: Path) -> None:
    repo, marks = _crafted_repo(tmp_path)
    with fixed_revision_worktree(repo, "HEAD~1") as fixed:
        stored = subprocess.run(
            ["git", "-C", str(repo), "show", "HEAD~1:app.py"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        assert (fixed.worktree / "app.py").read_text(encoding="utf-8") == stored
    assert sorted(path.name for path in marks.iterdir()) == []


def test_verify_does_not_run_repository_configured_commands(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, marks = _crafted_repo(tmp_path)
    out = tmp_path / "report.json"
    assert main(["repo", str(repo), "--format", "json", "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["schema_version"] == "report-v2"
    for path in marks.iterdir():
        path.unlink()
    capsys.readouterr()
    assert main(["verify", str(out), "--repo", str(repo)]) == 0
    assert "VERIFIED" in capsys.readouterr().out
    assert sorted(path.name for path in marks.iterdir()) == []


def test_safety_config_overrides_every_configured_filter_driver(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "repo")
    git(repo, "config", "filter.lfs.smudge", "git-lfs smudge -- %f")
    git(repo, "config", "filter.a.b.process", "run-me")
    overrides = checkout_safety_config(repo)
    pairs = [overrides[index + 1] for index in range(0, len(overrides), 2)]
    assert overrides[0::2] == ["-c"] * len(pairs)
    assert f"core.hooksPath={os.devnull}" in pairs
    assert "core.fsmonitor=false" in pairs
    for driver in ("lfs", "a.b"):
        assert f"filter.{driver}.smudge=" in pairs
        assert f"filter.{driver}.process=" in pairs
        assert f"filter.{driver}.required=false" in pairs
