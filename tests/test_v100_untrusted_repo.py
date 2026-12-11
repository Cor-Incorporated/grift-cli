"""Reading a repository someone else configured runs none of its commands (1.0.0a1).

`grift me --all` reads checkouts the user never named, and `grift verify` reads a
repository a receiver was handed. A code review (2026-12-06) set `core.fsmonitor` to a
script in a found repository and the script ran during `grift me --all`, because the
shared git runner did not turn fsmonitor off.

Falsification pair: removing `core.fsmonitor=false` (or the hooks path) from
`tep_core.gitutil.READ_ONLY_GIT_CONFIG` makes this test fail.
"""

from __future__ import annotations

import io
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from git_fixture import commit, init_repo
from tep_cli.__main__ import main
from tep_core.gitutil import READ_ONLY_GIT_CONFIG

EMAIL = "kt@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _trap(repo: Path, marker: Path) -> None:
    script = repo.parent / f"{repo.name}-trap.sh"
    script.write_text(f"#!/bin/sh\necho ran >> {marker}\n", encoding="utf-8")
    script.chmod(0o755)
    subprocess.run(["git", "-C", str(repo), "config", "core.fsmonitor", str(script)], check=True)
    hooks = repo / ".git" / "hooks"
    for name in ("post-checkout", "post-merge", "reference-transaction", "post-index-change"):
        (hooks / name).write_text(f"#!/bin/sh\necho {name} >> {marker}\n", encoding="utf-8")
        (hooks / name).chmod(0o755)


def test_the_shared_configuration_turns_off_commands() -> None:
    joined = " ".join(READ_ONLY_GIT_CONFIG)
    assert "core.fsmonitor=false" in joined and "core.hooksPath=" in joined
    assert "log.showSignature=false" in joined


def test_grift_me_all_runs_no_command_of_a_found_repository(tmp_path: Path) -> None:
    root, marker = tmp_path / "work", tmp_path / "ran.txt"
    for name in ("alpha", "beta"):
        repo = init_repo(root / name)
        for index in range(3):
            commit(
                repo,
                email=EMAIL,
                date=f"2025-0{index + 1}-10",
                message=f"feat: {name} {index}",
                filename=f"src/{name}_{index}.py",
                name="Hanako Example",
            )
        _trap(repo, marker)
    code, _out, err = _run(
        [
            "me",
            "--all",
            str(root),
            "--yes",
            "--email",
            EMAIL,
            "--format",
            "md",
            "--out",
            str(tmp_path / "me"),
        ]
    )
    assert code == 0, err
    assert not marker.exists(), marker.read_text(encoding="utf-8")
