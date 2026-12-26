"""Repository discovery, deduplication, and filtering for `grift me` / `grift output`."""

from __future__ import annotations

import os
import sys
from argparse import Namespace
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path

from tep_core.checkouts import (
    find_checkouts,
    group_by_history,
    has_hidden_relative_segment,
    is_promisor_repo,
    resolve_git_root,
)
from tep_core.gitutil import GitError, _run_git
from tep_core.identity import normalize_email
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


def _latest_commit_timestamp(repo: Path, emails: Sequence[str], rev: str | None) -> int:
    """Latest author Unix timestamp for target emails (or HEAD when unmatched / empty)."""
    target_ref = rev or "HEAD"
    wanted = {normalize_email(e) for e in emails if e.strip()}
    if wanted:
        try:
            output = _run_git(repo, ["log", "--format=%ae%x00%at", target_ref, "--"])
        except GitError:
            output = ""
        latest = 0
        for line in output.splitlines():
            email, _, ts_str = line.partition("\x00")
            if not ts_str.strip():
                continue
            if normalize_email(email) in wanted:
                try:
                    ts = int(ts_str.strip())
                except ValueError:
                    continue
                if ts > latest:
                    latest = ts
        if latest > 0:
            return latest
    try:
        head_ts = _run_git(repo, ["log", "-1", "--format=%at", target_ref, "--"]).strip()
        return int(head_ts) if head_ts else 0
    except (GitError, ValueError):
        return 0


def _reachable_commit_count(repo: Path, rev: str | None) -> int:
    """Total reachable commits from rev (default HEAD)."""
    try:
        out = _run_git(repo, ["rev-list", "--count", rev or "HEAD", "--"]).strip()
        return int(out) if out else 0
    except (GitError, ValueError):
        return 0


def _display_label_for_group(
    repo: Path,
    *,
    colliding_basenames: set[str],
    common_parent: Path | None,
    discovery_roots: tuple[Path, ...],
) -> str:
    resolved = repo.resolve()
    base = resolved.name or str(resolved)
    if base not in colliding_basenames:
        return base
    for root in discovery_roots:
        try:
            rel = resolved.relative_to(root.expanduser().resolve())
            if len(rel.parts) >= 2:
                return rel.as_posix()
        except ValueError:
            continue
    if common_parent is not None:
        try:
            rel = resolved.relative_to(common_parent)
            if len(rel.parts) >= 2:
                return rel.as_posix()
        except ValueError:
            pass
    if len(resolved.parts) >= 2:
        return f"{resolved.parent.name}/{resolved.name}"
    return resolved.as_posix()


def _common_parent(paths: Sequence[Path]) -> Path | None:
    if len(paths) < 2:
        return None
    try:
        common = Path(os.path.commonpath([str(p.resolve()) for p in paths]))
    except ValueError:
        return None
    return common if common.is_dir() else common.parent


def _one_per_history(
    repos: list[Path],
    names: list[str],
    counted: Counted,
    rev: str | None,
    *,
    emails: Sequence[str] = (),
    discovery_roots: tuple[Path, ...] = (),
) -> tuple[list[Path], list[str], Counted, list[str]]:
    """Keep one checkout per history (ADR-0008 R2, refined in v1.1.1).

    Safety guards (complete over promisor/partial clones, non-hidden paths over
    dot-prefixed scratch directories) sit above the deterministic selection key:
      1. newest latest commit timestamp for target actor (or HEAD when unmatched),
      2. highest reachable commit count,
      3. shallowest resolved path depth, then lexicographical order of resolved path.
    """

    kept: list[int] = []
    group_others: list[tuple[int, list[int]]] = []
    promisor_cache: dict[int, bool] = {}
    latest_ts_cache: dict[int, int] = {}
    total_count_cache: dict[int, int] = {}

    for members in group_by_history(repos, rev):
        if len(members) > 1:
            for i in members:
                if i not in promisor_cache:
                    promisor_cache[i] = is_promisor_repo(repos[i])
                if i not in latest_ts_cache:
                    latest_ts_cache[i] = _latest_commit_timestamp(repos[i], emails, rev)
                if i not in total_count_cache:
                    total_count_cache[i] = _reachable_commit_count(repos[i], rev)

        def _rank_key(i: int) -> tuple[int, int, int, int, int, str]:
            resolved = repos[i].resolve()
            return (
                1 if promisor_cache.get(i, False) else 0,
                1 if has_hidden_relative_segment(repos[i], discovery_roots) else 0,
                -latest_ts_cache.get(i, 0),
                -total_count_cache.get(i, 0),
                len(resolved.parts),
                str(resolved),
            )

        best = min(members, key=_rank_key)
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
        group_indices = [best, *other_indices]
        group_paths = [repos[i] for i in group_indices]
        basename_counts = Counter(p.resolve().name for p in group_paths)
        colliding = {name for name, cnt in basename_counts.items() if cnt >= 2}
        common = _common_parent(group_paths) if colliding else None
        if colliding:
            best_label = _display_label_for_group(
                repos[best],
                colliding_basenames=colliding,
                common_parent=common,
                discovery_roots=discovery_roots,
            )
            other_labels = [
                _display_label_for_group(
                    repos[i],
                    colliding_basenames=colliding,
                    common_parent=common,
                    discovery_roots=discovery_roots,
                )
                for i in other_indices
            ]
        else:
            best_label = final_name_by_index[best]
            other_labels = [names[i] for i in other_indices]
        notes.append(
            f"{best_label} と {format_merged_others(other_labels)} は根元の変更が同じ履歴なので、"
            f"1 つのプロジェクトとして数えます（数えるのは {best_label}。ほかの作業木にだけある"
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


def _emit_merged_notes(notes: list[str], *, repo_count: int, verbose: bool) -> None:
    if not notes:
        return
    if not verbose and (len(notes) > 5 or (repo_count > 10 and len(notes) > 3)):
        shown = notes[:3]
        for note in shown:
            sys.stderr.write(note + "\n")
        sys.stderr.write(
            f"ほか {len(notes) - len(shown)} 組の重複履歴を統合しました（全件表示は --verbose）。\n"
        )
        return
    for note in notes:
        sys.stderr.write(note + "\n")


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
        repos,
        names,
        counted,
        getattr(args, "rev", None),
        emails=emails,
        discovery_roots=discovery_roots,
    )
    _emit_merged_notes(
        merged,
        repo_count=len(repos),
        verbose=bool(getattr(args, "verbose", False)),
    )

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
