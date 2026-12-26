"""Repository discovery, deduplication, and filtering for `grift me` / `grift output`."""

from __future__ import annotations

import sys
from argparse import Namespace
from collections.abc import Callable
from pathlib import Path

from tep_core.checkouts import (
    find_checkouts,
    group_by_history,
    has_hidden_relative_segment,
    is_linked_worktree,
    is_promisor_repo,
    resolve_git_root,
)
from tep_core.gitutil import GitError
from tep_core.identity_init import author_email_counts, dedupe_emails

Counted = list[tuple[str, list[tuple[str, int]]]]


class SelectionStop(Exception):
    """A reason to stop before anything is written; caller prints it and exits 2."""


def project_names(repos: list[Path]) -> list[str]:
    names: list[str] = []
    for repo in repos:
        base = repo.resolve().name or "repo"
        name, index = base, 2
        while name in names:
            name, index = f"{base}-{index}", index + 1
        names.append(name)
    return names


def format_merged_others(others: list[str]) -> str:
    if len(others) <= 5:
        return "、".join(others)
    return f"{'、'.join(others[:3])} ほか {len(others) - 3} 件"


def _one_per_history(
    repos: list[Path],
    names: list[str],
    counted: Counted,
    rev: str | None,
    *,
    discovery_roots: tuple[Path, ...] = (),
) -> tuple[list[Path], list[str], Counted, list[str]]:
    """Keep one checkout per history (ADR-0008 R2): prefer complete clones over
    promisor/partial clones, primary working trees over linked worktrees, non-hidden
    paths over dot-prefixed scratch directories, then the checkout holding the most of
    the person's commits (first given on a tie)."""

    kept: list[int] = []
    group_others: list[tuple[int, list[int]]] = []
    promisor_cache: dict[int, bool] = {}
    for members in group_by_history(repos, rev):
        if len(members) > 1:
            for i in members:
                if i not in promisor_cache:
                    promisor_cache[i] = is_promisor_repo(repos[i])
        best = max(
            members,
            key=lambda i: (
                0 if promisor_cache.get(i, False) else 1,
                0 if is_linked_worktree(repos[i]) else 1,
                0 if has_hidden_relative_segment(repos[i], discovery_roots) else 1,
                sum(count for _e, count in counted[i][1]),
                -i,
            ),
        )
        kept.append(best)
        other_indices = [i for i in members if i != best]
        if other_indices:
            group_others.append((best, other_indices))
    kept.sort()
    kept_repos = [repos[i] for i in kept]
    kept_names = project_names(kept_repos)
    final_name_by_index = {orig_i: final_name for orig_i, final_name in zip(kept, kept_names)}
    notes: list[str] = []
    for best, other_indices in group_others:
        best_name = final_name_by_index[best]
        others = [names[i] for i in other_indices]
        notes.append(
            f"{best_name} と {format_merged_others(others)} は根元の変更が同じ履歴なので、"
            f"1 つのプロジェクトとして数えます（数えるのは {best_name}。ほかの作業木にだけある"
            "変更は数えません）。"
        )
    return (
        kept_repos,
        kept_names,
        [(name, counted[i][1]) for name, i in zip(kept_names, kept)],
        notes,
    )


def _given_repos(args: Namespace) -> tuple[list[Path], bool, tuple[Path, ...]]:
    """Resolve target checkouts, whether folder discovery ran, and discovery roots."""
    folders = getattr(args, "all_dirs", None)
    named = list(getattr(args, "repos", None) or [])
    single = bool(getattr(args, "single", False))
    exclude = list(getattr(args, "exclude", None) or [])
    include_worktrees = bool(getattr(args, "include_worktrees", False))

    if single and folders:
        raise ValueError("--single と --all は一緒に使えません")
    if single and exclude:
        raise ValueError("--exclude は --all またはフォルダ横断探索と一緒に使います")
    if single and len(named) >= 2:
        raise ValueError("--single は 1 つのリポジトリにだけ使えます")

    if folders:
        if named:
            raise ValueError("--all と REPO は一緒に使えません")
        if getattr(args, "rev", None):
            raise ValueError("--rev は、プロジェクトを 1 つだけ渡したときに使えます")
        found = find_checkouts(folders, exclude, include_worktrees=include_worktrees)
        if not found:
            raise ValueError("指定したフォルダの下に git の作業木が見つかりません")
        sys.stderr.write(
            f"{len(found)} 個の git の作業木を見つけました。あなたの変更がある履歴を数えます。\n"
        )
        return found, True, tuple(folders)

    if single:
        target = named[0] if named else Path(".")
        root = resolve_git_root(target)
        if root is None:
            raise SelectionStop(f"not a git repository: {target}")
        return [root], False, ()

    targets = named or [Path(".")]
    collected: list[Path] = []
    discovered = False
    roots: list[Path] = []
    for target in targets:
        if not target.exists():
            raise SelectionStop(f"not a git repository: {target}")
        root = resolve_git_root(target)
        if root is not None:
            collected.append(root)
            continue
        if getattr(args, "rev", None):
            raise ValueError("--rev は、プロジェクトを 1 つだけ渡したときに使えます")
        sub = find_checkouts([target], exclude, include_worktrees=include_worktrees)
        if not sub:
            raise ValueError("指定したフォルダの下に git の作業木が見つかりません")
        discovered = True
        roots.append(target)
        collected.extend(sub)

    if exclude and not discovered:
        raise ValueError("--exclude は --all またはフォルダ横断探索と一緒に使います")

    unique = list(dict.fromkeys(collected))
    if discovered:
        sys.stderr.write(
            f"{len(unique)} 個の git の作業木を見つけました。あなたの変更がある履歴を数えます。\n"
        )
    return unique, discovered, tuple(roots)


def _counts(
    repos: list[Path], names: list[str], emails: list[str], *, skip_broken: bool
) -> tuple[list[Path], list[str], Counted, int]:
    """Commits per given email in each checkout."""
    kept, kept_names, counted, skipped = [], [], [], 0
    for name, repo in zip(names, repos):
        try:
            counts = dict(author_email_counts(repo))
        except GitError:
            if not skip_broken:
                raise
            skipped += 1
            continue
        kept.append(repo)
        kept_names.append(name)
        counted.append((name, [(email, counts.get(email, 0)) for email in emails]))
    return kept, kept_names, counted, skipped


def _drop_standalone_promisors(
    repos: list[Path], names: list[str], counted: Counted
) -> tuple[list[Path], list[str], Counted, int]:
    promisor_skipped: list[str] = []
    complete_indices: list[int] = []
    for index, repo in enumerate(repos):
        if is_promisor_repo(repo):
            promisor_skipped.append(names[index])
        else:
            complete_indices.append(index)
    if not promisor_skipped:
        return repos, names, counted, 0
    sys.stderr.write(
        f"履歴が不完全（partial clone / promisor）な作業木が {len(promisor_skipped)} 個"
        f"あったので、外しました（{format_merged_others(promisor_skipped)}）。\n"
    )
    repos = [repos[i] for i in complete_indices]
    names = [names[i] for i in complete_indices]
    counted = [counted[i] for i in complete_indices]
    if not repos:
        raise SelectionStop(
            "見つかった作業木はすべて partial clone（promisor）のためオフラインで集計できません。"
            "完全なクローンで実行してください"
        )
    return repos, names, counted, len(promisor_skipped)


def _filter_min_commits(
    repos: list[Path], names: list[str], counted: Counted, min_commits: int
) -> tuple[list[Path], list[str], Counted, int]:
    if min_commits <= 0:
        return repos, names, counted, 0
    kept_indices = [
        i for i, (_name, rows) in enumerate(counted) if sum(c for _e, c in rows) >= min_commits
    ]
    dropped = len(repos) - len(kept_indices)
    if dropped:
        sys.stderr.write(
            f"変更が {min_commits} 件未満のリポジトリが {dropped} 個あったので、外しました（--min-commits {min_commits}）。\n"
        )
    repos = [repos[i] for i in kept_indices]
    names = [names[i] for i in kept_indices]
    counted = [counted[i] for i in kept_indices]
    if not repos:
        raise SelectionStop(
            f"変更が {min_commits} 件以上のリポジトリが見つかりません（--min-commits {min_commits}）"
        )
    return repos, names, counted, dropped


def select_repositories(
    args: Namespace,
    *,
    read_emails: Callable[[Namespace, Path], list[str]],
) -> tuple[list[Path], list[str], Counted, int, list[str], bool, int]:
    """Select checkouts, deduplicate histories, skip broken/promisors, and filter by min_commits."""
    repos, discovered, discovery_roots = _given_repos(args)
    found = len(repos)
    if len(repos) >= 2 and getattr(args, "rev", None):
        raise SelectionStop("--rev は、プロジェクトを 1 つだけ渡したときに使えます")
    emails = dedupe_emails(getattr(args, "emails", None) or [])
    if not emails:
        config_repos = [Path(".")] if discovered else repos
        emails = dedupe_emails([addr for repo in config_repos for addr in read_emails(args, repo)])
        if not emails and discovered:
            emails = dedupe_emails([addr for repo in repos for addr in read_emails(args, repo)])
    if not emails:
        raise SelectionStop(
            "git config user.email が空です。--email で自分のメールを指定してください"
        )

    repos, names, counted, skipped = _counts(
        repos, project_names(repos), emails, skip_broken=discovered
    )
    skipped_total = skipped
    if skipped:
        sys.stderr.write(
            f"読めない作業木（変更が無い・壊れている）が {skipped} 個あったので、外しました。\n"
        )
    if discovered:
        mine = [i for i, (_n, rows) in enumerate(counted) if any(c for _e, c in rows)]
        repos = [repos[i] for i in mine]
        names = [names[i] for i in mine]
        counted = [counted[i] for i in mine]

    repos, names, counted, merged = _one_per_history(
        repos, names, counted, getattr(args, "rev", None), discovery_roots=discovery_roots
    )
    for note in merged:
        sys.stderr.write(note + "\n")

    if discovered:
        repos, names, counted, promisor_count = _drop_standalone_promisors(repos, names, counted)
        skipped_total += promisor_count

    min_commits = int(getattr(args, "min_commits", 0) or 0)
    repos, names, counted, dropped = _filter_min_commits(repos, names, counted, min_commits)
    skipped_total += dropped

    names = project_names(repos)
    counted = [(name, rows) for name, (_old, rows) in zip(names, counted)]
    if not any(count for _name, rows in counted for _email, count in rows):
        raise SelectionStop(
            "このメールで書かれた変更が見つかりません。`grift identity --list` で"
            "メールを確かめ、--email で指定してください"
        )
    return repos, names, counted, found, emails, discovered, skipped_total
