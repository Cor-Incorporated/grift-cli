"""Which local checkouts hold the same history, and finding a person's checkouts
(ADR-0008 R1/R2).

Two checkouts that share a root commit hold one history: a clone, a worktree, a
backup or a fork that kept its upstream. Counting both would count the same commits
twice (a repository and its clone turned 6 commits into 12). Checkouts that share no
root commit share no commit at all, because every commit's history reaches one of its
repository's roots.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

from tep_core.gitutil import GitError, _run_git

# Folders that never hold a person's own checkout but can be large.
SKIP_DIRS = frozenset(
    {"node_modules", ".venv", "venv", "vendor", "dist", "build", "__pycache__", ".tox", ".git"}
)


def root_commits(repo: Path, rev: str | None = None) -> frozenset[str]:
    try:
        output = _run_git(
            repo, ["rev-list", "--max-parents=0", "--end-of-options", rev or "HEAD", "--"]
        )
    except GitError:
        return frozenset()
    return frozenset(line.strip() for line in output.splitlines() if line.strip())


def group_by_history(repos: Iterable[Path], rev: str | None = None) -> list[list[int]]:
    """Indices of the checkouts that share any root commit, grouped in the order of
    first appearance. A checkout without commits forms its own group."""

    groups: list[tuple[set[str], list[int]]] = []
    for index, repo in enumerate(repos):
        roots = set(root_commits(repo, rev))
        joined = [group for group in groups if roots and group[0] & roots]
        if not joined:
            groups.append((roots, [index]))
            continue
        target = joined[0]
        target[0].update(roots)
        target[1].append(index)
        for other in joined[1:]:
            target[0].update(other[0])
            target[1].extend(other[1])
            groups.remove(other)
    return [sorted(members) for _roots, members in groups]


def is_linked_worktree(repo: Path) -> bool:
    """True when the checkout is a linked worktree (`.git` file or under `.worktrees`)."""

    return (repo / ".git").is_file() or ".worktrees" in repo.parts


def is_promisor_repo(repo: Path) -> bool:
    """True when the checkout is a partial clone backed by a promisor remote."""

    try:
        output = _run_git(repo, ["config", "--get-regexp", r"^remote\..*\.promisor$"])
    except GitError:
        output = ""
    if any(
        line.strip().lower().endswith(" true")
        for line in output.splitlines()
        if line.strip()
    ):
        return True
    try:
        ext = _run_git(repo, ["config", "--get", "extensions.partialclone"]).strip()
    except GitError:
        ext = ""
    return bool(ext)


def has_hidden_relative_segment(repo: Path, roots: Iterable[Path]) -> bool:
    """True when `repo` sits under a dot-prefixed directory relative to any search root."""

    resolved = repo.resolve()
    for root in roots:
        try:
            rel = resolved.relative_to(root.expanduser().resolve())
        except ValueError:
            continue
        if any(part.startswith(".") for part in rel.parts):
            return True
    return False


def resolve_git_root(path: Path) -> Path | None:
    """Return the git repository root containing `path`, or None outside any git repo."""

    if not path.is_dir():
        return None
    if (path / ".git").exists() or (path / "HEAD").is_file():
        return path.resolve()
    try:
        top = _run_git(path, ["rev-parse", "--show-toplevel"]).strip()
    except GitError:
        return None
    return Path(top).resolve() if top else None


def find_checkouts(
    folders: Iterable[Path], exclude: Iterable[Path] = (), max_depth: int = 6
) -> list[Path]:
    """Git checkouts (a `.git` folder or file) under the folders, sorted by path.

    Skips dependency and build folders and anything under an excluded path.
    Inside an already-discovered git checkout, `.worktrees` is not descended into
    (its entries are linked worktrees of the parent checkout); when a `.worktrees`
    directory itself is passed as a search root, its worktrees are still discovered.
    """

    excluded = [path.resolve() for path in exclude]
    found: set[Path] = set()
    for folder in folders:
        base = folder.expanduser().resolve()
        for current, dirnames, filenames in os.walk(base):
            here = Path(current)
            if any(here == item or item in here.parents for item in excluded):
                dirnames[:] = []
                continue
            is_repo = (here / ".git").exists()
            if is_repo:
                found.add(here)
            depth = len(here.relative_to(base).parts)
            dirnames[:] = [
                name
                for name in dirnames
                if name not in SKIP_DIRS
                and depth < max_depth
                and not (is_repo and name == ".worktrees")
            ]
    return sorted(found)


__all__ = [
    "SKIP_DIRS",
    "find_checkouts",
    "group_by_history",
    "has_hidden_relative_segment",
    "is_linked_worktree",
    "is_promisor_repo",
    "resolve_git_root",
    "root_commits",
]
