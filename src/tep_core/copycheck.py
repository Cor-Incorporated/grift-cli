"""Signs that a person's commits copy someone else's history (ADR-0008 R5).

grift counts a commit as the person's when its author email is theirs. A fork that
kept its upstream history is counted right (only the person's commits), but someone
else's history replayed under the person's name is not: in a copy of a public
repository, 14 replayed commits all counted as the person's (2026-12-06). With the
upstream at hand, 13 of them had the same patch (`git patch-id --stable`) as a commit
by another author.

These are cues for a reader to check, not verdicts. Commits with the same patch as
another author's commit are left out of the person's counts, and the number left out
is shown.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from tep_core.gitutil import READ_ONLY_GIT_CONFIG, GitError
from tep_core.timeline import _utc_day, resolve_revision

# A root commit by the person that adds this many files at once may be an import of
# someone else's code (none of 29 public repositories had a commit of 300+ files;
# a scaffold of one's own project can also reach this).
BULK_ROOT_FILES = 50
_GIT = ["git", *READ_ONLY_GIT_CONFIG]
_ENV = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}
_TIMEOUT = 600
# A patch id depends on how the diff is written. These pin every setting a person or a
# repository could change, so the author and a receiver get the same ids and a copy
# cannot hide behind diff.context=0 (found in review, 2026-12-06).
_DIFF_CONFIG = [
    "-c", "diff.noprefix=false",
    "-c", "diff.mnemonicPrefix=false",
    "-c", "diff.relative=false",
    "-c", "core.quotePath=true",
    "-c", "diff.suppressBlankEmpty=false",
]
_DIFF_FLAGS = [
    "-U3",
    "--inter-hunk-context=0",
    "--diff-algorithm=myers",
    "--indent-heuristic",
    "--no-renames",
    "--src-prefix=a/",
    "--dst-prefix=b/",
]


def _git_out(repo: Path, args: list[str]) -> str:
    try:
        result = subprocess.run(  # noqa: S603
            [*_GIT, "-C", str(repo), *args],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=_TIMEOUT,
            check=False,
            env=_ENV,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitError(f"git {args[0]} timed out for {repo}") from exc
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or f"git {args[0]} failed for {repo}")
    return result.stdout


def _patch_log_command(repo: Path, target: str) -> list[str]:
    return [
        *_GIT,
        *_DIFF_CONFIG,
        "-C",
        str(repo),
        "log",
        "-p",
        "--no-merges",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        *_DIFF_FLAGS,
        "--format=commit %H",
        target,
        "--",
    ]


def patch_ids(repo: Path, rev: str | None = None) -> dict[str, str]:
    """commit id -> stable patch id for every non-merge commit reachable from `rev`.

    External diff drivers and textconv filters configured in the repository are not
    run: `--no-ext-diff --no-textconv`, so reading a received repository runs none of
    its commands.
    """

    log = subprocess.Popen(  # noqa: S603
        _patch_log_command(repo, resolve_revision(repo, rev)),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=_ENV,
    )
    try:
        result = subprocess.run(  # noqa: S603
            [*_GIT, "-C", str(repo), "patch-id", "--stable"],
            stdin=log.stdout,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=_TIMEOUT,
            check=False,
            env=_ENV,
        )
    except subprocess.TimeoutExpired as exc:
        log.kill()
        raise GitError(f"git patch-id timed out for {repo}") from exc
    finally:
        if log.stdout is not None:
            log.stdout.close()
        log.wait()
    if log.returncode != 0 or result.returncode != 0:
        raise GitError(f"git patch-id failed for {repo}")
    ids: dict[str, str] = {}
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2:
            ids[parts[1]] = parts[0]
    return ids


def same_patch(mine: set[str], ids: dict[str, str], others: list[dict[str, str]]) -> set[str]:
    """The person's commits (ids in `mine`) whose patch equals a commit by someone else.

    `others` maps commit id -> patch id for commits not by the person, from any
    repository compared against.
    """

    foreign = {patch for table in others for patch in table.values()}
    return {sha for sha in mine if ids.get(sha) in foreign}


def root_cues(repo: Path, records: list[dict], rev: str | None = None) -> dict[str, int | None]:
    """Changes dated before the repository's first commit, and a bulk root by the person."""

    target = resolve_revision(repo, rev)
    roots = _git_out(repo, ["log", "--max-parents=0", "--format=%H%x00%at", target, "--"]).split()
    root_days, root_shas = [], []
    for row in roots:
        sha, _, when = row.partition("\x00")
        if when:
            root_days.append(_utc_day(when))
            root_shas.append(sha)
    first_root = min(root_days) if root_days else None
    before = sum(1 for record in records if first_root and record["day"] < first_root)
    mine = {record.get("sha") for record in records}
    bulk = None
    for sha in root_shas:
        if sha not in mine:
            continue
        files = _git_out(
            repo, ["show", "--no-ext-diff", "--no-textconv", "--name-only", "--format=", sha, "--"]
        )
        count = sum(1 for line in files.splitlines() if line.strip())
        if count >= BULK_ROOT_FILES:
            bulk = max(bulk or 0, count)
    return {"authored_before_root": before, "first_root_day": first_root, "bulk_root_files": bulk}


def author_shas(repo: Path, digests: set[str], rev: str | None = None) -> set[str]:
    """Every non-merge commit reachable from `rev` whose author email is the person's."""

    from tep_core.identity import email_identity_sha256, normalize_email

    output = _git_out(
        repo, ["log", "--no-merges", "--format=%H%x00%ae", resolve_revision(repo, rev), "--"]
    )
    found = set()
    for line in output.splitlines():
        sha, _, email = line.partition("\x00")
        if email and email_identity_sha256(normalize_email(email)) in digests:
            found.add(sha)
    return found


def others_table(repo: Path, digests: set[str], rev: str | None = None) -> dict[str, str]:
    """commit id -> patch id for the commits in `repo` that are not the person's."""

    mine = author_shas(repo, digests, rev)
    return {sha: patch for sha, patch in patch_ids(repo, rev).items() if sha not in mine}


__all__ = [
    "BULK_ROOT_FILES",
    "author_shas",
    "others_table",
    "patch_ids",
    "root_cues",
    "same_patch",
]
