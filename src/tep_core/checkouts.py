"""Which local checkouts hold the same history, and finding a person's checkouts
(ADR-0008 R1/R2).

Two checkouts that share a root commit hold one history: a clone, a worktree, a
backup or a fork that kept its upstream. Counting both would count the same commits
twice (a repository and its clone turned 6 commits into 12). Checkouts that share no
root commit share no commit at all, because every commit's history reaches one of its
repository's roots.
"""

from __future__ import annotations

import fnmatch
import os
from collections.abc import Iterable
from pathlib import Path

from tep_core.gitutil import GitError, _run_git

# Folders that never hold a person's own checkout but can be large.
SKIP_DIRS = frozenset(
    {"node_modules", ".venv", "venv", "vendor", "dist", "build", "__pycache__", ".tox", ".git"}
)
_GLOB_CHARS = frozenset({"*", "?", "["})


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


def parse_exclude_args(raw: Iterable[str | Path]) -> tuple[list[Path], list[str]]:
    """Split `--exclude` values (repeatable and comma-separated) into paths and glob patterns."""

    paths: list[Path] = []
    patterns: list[str] = []
    for item in raw:
        if isinstance(item, Path):
            text = str(item)
        else:
            text = str(item)
        for token in text.split(","):
            part = token.strip()
            if not part:
                continue
            has_glob = any(ch in part for ch in _GLOB_CHARS)
            candidate = Path(part).expanduser()
            if not has_glob and (os.sep in part or "/" in part or candidate.exists()):
                paths.append(candidate.resolve())
            else:
                patterns.append(part.rstrip("/"))
    return paths, patterns


def load_griftignore(folder: Path) -> list[str]:
    """Read optional `.griftignore` glob patterns from the search root."""

    ignore_file = folder / ".griftignore"
    if not ignore_file.is_file():
        return []
    patterns: list[str] = []
    try:
        content = ignore_file.read_text(encoding="utf-8")
    except OSError:
        return []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append(line.rstrip("/"))
    return patterns


def matches_exclude_pattern(path: Path, base: Path, patterns: Iterable[str]) -> bool:
    """True when a checkout path or directory name matches any exclude glob pattern."""

    try:
        rel = path.relative_to(base)
    except ValueError:
        rel = Path(path.name)
    rel_posix = rel.as_posix()
    for pat in patterns:
        if fnmatch.fnmatch(path.name, pat):
            return True
        if fnmatch.fnmatch(rel_posix, pat):
            return True
        if any(fnmatch.fnmatch(part, pat) for part in rel.parts):
            return True
    return False


def find_checkouts(
    folders: Iterable[Path],
    exclude: Iterable[Path | str] = (),
    max_depth: int = 6,
    *,
    exclude_patterns: Iterable[str] = (),
    include_worktrees: bool = True,
    include_hidden: bool = False,
) -> list[Path]:
    """Git checkouts (a `.git` folder or file) under the folders, sorted by path.

    Skips dependency and build folders, dot-prefixed hidden subdirectories (unless
    `include_hidden=True` or explicitly passed as a root in `folders`), and anything
    matching `--exclude` paths/globs or a root `.griftignore`. Inside an already-
    discovered git checkout, `.worktrees` is not descended into (its entries are
    linked worktrees of the parent checkout); when `include_worktrees` is False,
    linked worktrees (`.git` files or `.worktrees` entries) are skipped during
    parent-directory scanning.
    """

    excluded_paths, parsed_patterns = parse_exclude_args(exclude)
    extra_patterns = [p.strip().rstrip("/") for p in exclude_patterns if p and p.strip()]
    found: set[Path] = set()
    for folder in folders:
        base = folder.expanduser().resolve()
        active_patterns = [*parsed_patterns, *extra_patterns, *load_griftignore(base)]
        root_is_worktrees = ".worktrees" in base.parts
        for current, dirnames, filenames in os.walk(base):
            here = Path(current)
            if here != base and (
                any(here == item or item in here.parents for item in excluded_paths)
                or (active_patterns and matches_exclude_pattern(here, base, active_patterns))
            ):
                dirnames[:] = []
                continue
            is_repo = (here / ".git").exists()
            if is_repo:
                if include_worktrees or root_is_worktrees or not is_linked_worktree(here):
                    found.add(here)
            depth = len(here.relative_to(base).parts)
            dirnames[:] = [
                name
                for name in dirnames
                if name not in SKIP_DIRS
                and depth < max_depth
                and (include_hidden or not name.startswith("."))
                and not (is_repo and name == ".worktrees")
                and not (not include_worktrees and not root_is_worktrees and name == ".worktrees")
            ]
    return sorted(found)


__all__ = [
    "SKIP_DIRS",
    "find_checkouts",
    "group_by_history",
    "has_hidden_relative_segment",
    "is_linked_worktree",
    "is_promisor_repo",
    "load_griftignore",
    "matches_exclude_pattern",
    "parse_exclude_args",
    "resolve_git_root",
    "root_commits",
]
