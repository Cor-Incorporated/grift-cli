"""`grift verify REPORT --repo .` inside the checkout (1.0.0a1, found while writing the
README on 2026-12-07).

The report names the repository after its folder, but the report-v2 recomputation
named it after the path as typed, and `Path(".").name` is empty: every report made
and verified from inside the checkout was a MISMATCH on `repository.name`.

Falsification pairs: verifying with `--repo .` and with the absolute path both give
VERIFIED; a report from another folder still gives MISMATCH.
"""

from __future__ import annotations

import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from git_fixture import commit, init_repo
from tep_cli.__main__ import main

EMAIL = "hanako@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _repo(path: Path) -> Path:
    repo = init_repo(path)
    for index in range(3):
        commit(
            repo,
            email=EMAIL,
            date=f"2025-0{index + 1}-10",
            message=f"feat: {index}",
            filename=f"src/app_{index}.py",
            name="Hanako Example",
        )
    return repo


def test_me_then_verify_with_a_dot_inside_the_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _repo(tmp_path / "my-app")
    out, identity = tmp_path / "me", tmp_path / "identity.toml"
    monkeypatch.chdir(repo)
    code, _out, err = _run(
        ["me", "--yes", "--email", EMAIL, "--save-identity", str(identity)]
        + ["--format", "both", "--out", str(out)]
    )
    assert code == 0, err
    for spelled in (".", str(repo)):
        code, stdout, _err = _run(
            ["verify", str(out / "me.json"), "--repo", spelled, "--identity", str(identity)]
        )
        assert code == 0 and stdout.startswith("VERIFIED"), (spelled, stdout)


def test_repo_then_verify_with_a_dot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _repo(tmp_path / "my-app")
    report = tmp_path / "repo.json"
    monkeypatch.chdir(repo)
    code, stdout, err = _run(["repo", ".", "--format", "json"])
    assert code == 0, err
    report.write_text(stdout, encoding="utf-8")
    code, stdout, _err = _run(["verify", str(report), "--repo", "."])
    assert code == 0 and stdout.startswith("VERIFIED"), stdout


def test_another_folder_is_still_a_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _repo(tmp_path / "my-app")
    report = tmp_path / "repo.json"
    monkeypatch.chdir(repo)
    code, stdout, err = _run(["repo", ".", "--format", "json"])
    assert code == 0, err
    report.write_text(stdout, encoding="utf-8")
    copy = tmp_path / "renamed"
    import shutil

    shutil.copytree(repo, copy)
    code, stdout, _err = _run(["verify", str(report), "--repo", str(copy)])
    assert code == 1 and "repository.name" in stdout, stdout
