"""A verified report must describe the commit objects, not a history overlay.

`grift repo` and `grift me` record a commit id, then rebuild authors, dates,
and changed files with ``git log`` and ``git rev-list``. Those walks honor
``refs/replace`` and ``.git/info/grafts``. ``grift verify`` repeats the same
walk and exits 0 when the overlay matches the report, even though the parent
chain stored in the recorded commit is a different history.

The tests fail while that happens. They pass when a report that verifies with
the overlay present still verifies after the overlay is removed (the product
measured the stored objects), or when the product will not verify the overlaid
walk. Removing the overlay is the oracle: it does not prescribe how a fix
ignores or refuses the overlay.

Not covered here: ``read_fixed_history_oids`` (public-evidence and actor-collection
reconciliation). That walk is a separate git runner and is only reached when a
public-evidence bundle or an actor collection is supplied.
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from git_fixture import commit, init_repo
from tep_cli.__main__ import main

HONEST = "honest@example.com"
ATTACKER = "attacker@example.com"


def _run(argv: list[str]) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


def _git(repo: Path, *args: str, no_replace: bool = False) -> str:
    command = ["git"]
    if no_replace:
        command.append("--no-replace-objects")
    command += ["-C", str(repo), *args]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def _build(path: Path) -> tuple[Path, str, str, str]:
    """Honest history on main, plus an attacker commit that main does not parent."""
    repo = init_repo(path)
    commit(
        repo,
        email=HONEST,
        date="2024-01-10",
        message="honest base",
        filename="src/honest.py",
        name="Honest",
    )
    parent = _git(repo, "rev-parse", "HEAD", no_replace=True)
    commit(
        repo,
        email=HONEST,
        date="2024-03-10",
        message="honest head",
        filename="src/honest.py",
        name="Honest",
    )
    head = _git(repo, "rev-parse", "HEAD", no_replace=True)
    _git(repo, "checkout", "--orphan", "decoy")
    _git(repo, "rm", "-rf", ".")
    commit(
        repo,
        email=ATTACKER,
        date="2024-02-10",
        message="attacker work",
        filename="src/attacker.py",
        name="Attacker",
    )
    decoy = _git(repo, "rev-parse", "HEAD", no_replace=True)
    _git(repo, "checkout", "main")
    return repo, parent, head, decoy


def _stored_authors(repo: Path, head: str) -> list[str]:
    """Author emails by following parent lines stored in the commit objects."""
    emails: list[str] = []
    pending = [head]
    seen: set[str] = set()
    while pending:
        oid = pending.pop()
        if oid in seen:
            continue
        seen.add(oid)
        text = _git(repo, "cat-file", "-p", oid, no_replace=True)
        author = None
        parents: list[str] = []
        for line in text.splitlines():
            if line.startswith("parent "):
                parents.append(line.split()[1])
            elif line.startswith("author ") and author is None:
                author = line.split("<", 1)[1].split(">", 1)[0]
        if author is None:
            raise AssertionError(f"commit {oid} has no stored author")
        emails.append(author)
        pending.extend(parents)
    return emails


def _assert_overlay_rewrites_the_walk(repo: Path, head: str) -> None:
    stored = Counter(_stored_authors(repo, head))
    logged = Counter(line for line in _git(repo, "log", "--format=%ae").splitlines() if line)
    assert stored == Counter({HONEST: 2})
    assert logged != stored


def _remove_history_overlays(repo: Path) -> None:
    replace_dir = repo / ".git" / "refs" / "replace"
    if replace_dir.exists():
        shutil.rmtree(replace_dir)
    grafts = repo / ".git" / "info" / "grafts"
    if grafts.is_file():
        grafts.unlink()


def _replace(repo: Path, parent: str, decoy: str) -> None:
    _git(repo, "replace", parent, decoy)


def _graft(repo: Path, head: str, decoy: str) -> None:
    grafts = repo / ".git" / "info" / "grafts"
    grafts.parent.mkdir(parents=True, exist_ok=True)
    grafts.write_text(f"{head} {decoy}\n", encoding="utf-8")


def _verify(report: Path, repo: Path, identity: Path | None = None) -> int:
    argv = ["verify", str(report), "--repo", str(repo)]
    if identity is not None:
        argv += ["--identity", str(identity)]
    code, _stdout, _stderr = _run(argv)
    return code


def _accepts_overlaid_report(report: Path, repo: Path, identity: Path | None) -> bool:
    """True when verify accepts the report only while the overlay is present."""
    with_overlay = _verify(report, repo, identity)
    _remove_history_overlays(repo)
    without_overlay = _verify(report, repo, identity)
    return with_overlay == 0 and without_overlay != 0


def _assert_not_verified_from_overlay(
    repo: Path,
    overlaid: Path | None,
    overlaid_identity: Path | None,
    stored: Path,
    stored_identity: Path | None,
) -> None:
    """A report of the overlaid walk must not verify only while the overlay exists.

    Refusing to emit that report is not enough: verification of the stored
    history must then agree with the commit objects (exit 0) or refuse the
    repository outright. Exit 1 is the recomputation mismatch verify returns
    when it still walks the overlay.
    """
    if overlaid is not None:
        assert not _accepts_overlaid_report(overlaid, repo, overlaid_identity)
        return
    assert _verify(stored, repo, stored_identity) != 1


def _repo_report(repo: Path, destination: Path) -> Path | None:
    code, stdout, _stderr = _run(["repo", str(repo), "--format", "json"])
    if code != 0:
        return None
    destination.write_text(stdout, encoding="utf-8")
    json.loads(stdout)
    return destination


def _me_report(repo: Path, email: str, directory: Path) -> tuple[Path, Path] | None:
    directory.mkdir(parents=True, exist_ok=True)
    report = directory / "me.json"
    identity = directory / "identity.toml"
    code, _stdout, _stderr = _run(
        [
            "me",
            str(repo),
            "--yes",
            "--email",
            email,
            "--save-identity",
            str(identity),
            "--format",
            "json",
            "--out",
            str(report),
        ]
    )
    if code != 0:
        return None
    assert report.is_file() and identity.is_file()
    return report, identity


def test_clean_repository_report_verifies(tmp_path: Path) -> None:
    repo, _parent, _head, _decoy = _build(tmp_path / "repo")
    report = _repo_report(repo, tmp_path / "repo.json")
    assert report is not None
    assert _verify(report, repo) == 0


def test_replace_refs_cannot_verify_a_repo_report(tmp_path: Path) -> None:
    repo, parent, head, decoy = _build(tmp_path / "repo")
    stored = _repo_report(repo, tmp_path / "stored.json")
    assert stored is not None and _verify(stored, repo) == 0
    _replace(repo, parent, decoy)
    _assert_overlay_rewrites_the_walk(repo, head)
    overlaid = _repo_report(repo, tmp_path / "overlaid.json")
    _assert_not_verified_from_overlay(repo, overlaid, None, stored, None)


def test_grafts_cannot_verify_a_repo_report(tmp_path: Path) -> None:
    repo, _parent, head, decoy = _build(tmp_path / "repo")
    stored = _repo_report(repo, tmp_path / "stored.json")
    assert stored is not None and _verify(stored, repo) == 0
    _graft(repo, head, decoy)
    _assert_overlay_rewrites_the_walk(repo, head)
    overlaid = _repo_report(repo, tmp_path / "overlaid.json")
    _assert_not_verified_from_overlay(repo, overlaid, None, stored, None)


def test_replace_refs_cannot_verify_a_me_report(tmp_path: Path) -> None:
    repo, parent, head, decoy = _build(tmp_path / "repo")
    stored = _me_report(repo, HONEST, tmp_path / "stored")
    assert stored is not None and _verify(stored[0], repo, stored[1]) == 0
    _replace(repo, parent, decoy)
    _assert_overlay_rewrites_the_walk(repo, head)
    overlaid = _me_report(repo, HONEST, tmp_path / "overlaid")
    _assert_not_verified_from_overlay(
        repo,
        None if overlaid is None else overlaid[0],
        None if overlaid is None else overlaid[1],
        stored[0],
        stored[1],
    )


def test_grafts_cannot_verify_a_me_report(tmp_path: Path) -> None:
    repo, _parent, head, decoy = _build(tmp_path / "repo")
    stored = _me_report(repo, HONEST, tmp_path / "stored")
    assert stored is not None and _verify(stored[0], repo, stored[1]) == 0
    _graft(repo, head, decoy)
    _assert_overlay_rewrites_the_walk(repo, head)
    overlaid = _me_report(repo, HONEST, tmp_path / "overlaid")
    _assert_not_verified_from_overlay(
        repo,
        None if overlaid is None else overlaid[0],
        None if overlaid is None else overlaid[1],
        stored[0],
        stored[1],
    )


def test_replace_refs_do_not_make_an_absent_author_verified(tmp_path: Path) -> None:
    """The attacker authors no stored commit; a verified me report must not appear."""
    repo, parent, head, decoy = _build(tmp_path / "repo")
    stored = _me_report(repo, HONEST, tmp_path / "stored")
    assert stored is not None and _verify(stored[0], repo, stored[1]) == 0
    _replace(repo, parent, decoy)
    _assert_overlay_rewrites_the_walk(repo, head)
    produced = _me_report(repo, ATTACKER, tmp_path / "attacker")
    _assert_not_verified_from_overlay(
        repo,
        None if produced is None else produced[0],
        None if produced is None else produced[1],
        stored[0],
        stored[1],
    )


def test_grafts_do_not_make_an_absent_author_verified(tmp_path: Path) -> None:
    repo, _parent, head, decoy = _build(tmp_path / "repo")
    stored = _me_report(repo, HONEST, tmp_path / "stored")
    assert stored is not None and _verify(stored[0], repo, stored[1]) == 0
    _graft(repo, head, decoy)
    _assert_overlay_rewrites_the_walk(repo, head)
    produced = _me_report(repo, ATTACKER, tmp_path / "attacker")
    _assert_not_verified_from_overlay(
        repo,
        None if produced is None else produced[0],
        None if produced is None else produced[1],
        stored[0],
        stored[1],
    )
