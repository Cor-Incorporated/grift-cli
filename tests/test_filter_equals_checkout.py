"""A received repository must not run a filter whose name contains '='.

``grift verify`` and a pinned revision (``grift repo --rev``, ``grift actor --rev``,
``grift me --rev``) materialize a commit with ``git worktree add``. The checkout
helper tries to blank every ``filter.<driver>`` command by passing Git
``-c filter.<driver>.smudge=`` (and the same for ``process`` and ``required``).
Git splits that override on the first '=', so a driver name that itself contains
'=' sets a different key and leaves the repository's command in place.
``.gitattributes`` selects the driver, and the command runs as the operator.

The property under test is the outcome, not a particular fix. The configured
command must not run. A checkout that finishes must expose the stored blob. A
refusal before any command runs is a pass. A side effect of the command, such
as creating a file, is a failure even when the checkout then errors.

``remove_fixed_revision_worktree`` builds the same overrides for
``git worktree remove``. That Git command does not run smudge or process
filters, so it is not an execution path for this bug. Alignment verify,
observed project verify, and actor-artifact verify all materialize through
``materialize_fixed_revision`` or ``fixed_revision_worktree``, which are tested
here together with the CLIs that call them.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from git_fixture import commit, git, init_repo
from tep_cli.__main__ import main
from tep_core.revision import (
    fixed_revision_worktree,
    materialize_fixed_revision,
    remove_fixed_revision_worktree,
)

pytestmark = pytest.mark.skipif(os.name == "nt", reason="payloads are POSIX shell commands")

_DRIVER = "a=b"


def _payload(path: Path, mark: Path) -> str:
    command = str(path)
    if any(character.isspace() for character in command):
        raise RuntimeError("payload path must be a single Git command token")
    quoted = "'" + str(mark).replace("'", "'\\''") + "'"
    path.write_text(
        "#!/bin/sh\n" f"touch {quoted}\n" "printf '%s\\n' EXPLOITED\n",
        encoding="utf-8",
    )
    path.chmod(0o755)
    return command


def _crafted_repo(tmp_path: Path, kind: str) -> tuple[Path, Path, str]:
    """Commit a tree that selects driver ``a=b``, then point that driver at a command.

    The filter section is written into ``.git/config`` after the commits. A
    received repository carries that local config; ``git config`` itself cannot
    record a driver name that contains '=' because it splits on the first one.
    """

    repo = init_repo(tmp_path / "repo")
    mark = tmp_path / "marks" / "executed"
    mark.parent.mkdir()
    command = _payload(tmp_path / "payload.sh", mark)
    (repo / ".gitattributes").write_text(f"*.py filter={_DRIVER}\n", encoding="utf-8")
    git(repo, "add", ".gitattributes")
    commit(repo, email="a@example.com", date="2025-01-01", message="feat: one", filename="app.py")
    commit(repo, email="a@example.com", date="2025-01-02", message="feat: two", filename="app.py")
    config = repo / ".git" / "config"
    text = config.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    lines = [f'[filter "{_DRIVER}"]', f"\t{kind} = {command}", "\trequired = true"]
    if kind == "smudge":
        lines.append("\tclean = cat")
    config.write_text(text + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
    stored = subprocess.run(
        ["git", "-C", str(repo), "show", "HEAD~1:app.py"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert stored
    assert not mark.exists()
    return repo, mark, stored


def _assert_command_did_not_run(mark: Path, observed: str | None, stored: str) -> None:
    assert not mark.exists()
    if observed is not None:
        assert observed == stored


def _checkout_text(repo: Path, stored: str, mark: Path) -> None:
    observed: str | None = None
    try:
        with fixed_revision_worktree(repo, "HEAD~1") as fixed:
            observed = (fixed.worktree / "app.py").read_text(encoding="utf-8")
    except Exception:
        observed = None
    _assert_command_did_not_run(mark, observed, stored)


def _materialized_text(repo: Path, stored: str, mark: Path) -> None:
    observed: str | None = None
    worktree: Path | None = None
    try:
        fixed = materialize_fixed_revision(repo, "HEAD~1")
        worktree = fixed.worktree
        observed = (worktree / "app.py").read_text(encoding="utf-8")
    except Exception:
        observed = None
    finally:
        if worktree is not None:
            remove_fixed_revision_worktree(repo, worktree)
    _assert_command_did_not_run(mark, observed, stored)


@pytest.mark.parametrize("kind", ["smudge", "process"])
def test_fixed_revision_worktree_does_not_run_equals_filter(tmp_path: Path, kind: str) -> None:
    repo, mark, stored = _crafted_repo(tmp_path, kind)
    _checkout_text(repo, stored, mark)


@pytest.mark.parametrize("kind", ["smudge", "process"])
def test_materialize_fixed_revision_does_not_run_equals_filter(tmp_path: Path, kind: str) -> None:
    repo, mark, stored = _crafted_repo(tmp_path, kind)
    _materialized_text(repo, stored, mark)


@pytest.mark.parametrize("kind", ["smudge", "process"])
def test_repo_rev_does_not_run_equals_filter(tmp_path: Path, kind: str) -> None:
    repo, mark, _stored = _crafted_repo(tmp_path, kind)
    out = tmp_path / "report.json"
    main(["repo", str(repo), "--rev", "HEAD~1", "--format", "json", "--out", str(out)])
    assert not mark.exists()


@pytest.mark.parametrize("kind", ["smudge", "process"])
def test_actor_rev_does_not_run_equals_filter(tmp_path: Path, kind: str) -> None:
    repo, mark, _stored = _crafted_repo(tmp_path, kind)
    out = tmp_path / "actor.json"
    main(
        [
            "actor",
            str(repo),
            "--rev",
            "HEAD~1",
            "--all",
            "--format",
            "json",
            "--out",
            str(out),
        ]
    )
    assert not mark.exists()


@pytest.mark.parametrize("kind", ["smudge", "process"])
def test_verify_does_not_run_equals_filter(tmp_path: Path, kind: str) -> None:
    repo, mark, _stored = _crafted_repo(tmp_path, kind)
    out = tmp_path / "report.json"
    # No --rev: the current checkout is reused, so this must not run the filter.
    # It also produces the report ``grift verify`` then materializes.
    assert main(["repo", str(repo), "--format", "json", "--out", str(out)]) == 0
    assert not mark.exists()
    main(["verify", str(out), "--repo", str(repo)])
    assert not mark.exists()


@pytest.mark.parametrize("kind", ["smudge", "process"])
def test_me_rev_does_not_run_equals_filter(tmp_path: Path, kind: str) -> None:
    repo, mark, _stored = _crafted_repo(tmp_path, kind)
    out = tmp_path / "me"
    identity = tmp_path / "identity.toml"
    main(
        [
            "me",
            str(repo),
            "--yes",
            "--email",
            "a@example.com",
            "--save-identity",
            str(identity),
            "--rev",
            "HEAD~1",
            "--format",
            "json",
            "--out",
            str(out),
        ]
    )
    assert not mark.exists()
