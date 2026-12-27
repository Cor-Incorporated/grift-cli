"""A person's changes over time, for the work patterns (ADR-0007).

Reads the non-merge commits whose author email digest is in the person's identity
and classifies each one with grift's existing rules only: production / test paths
(`tep_core.paths`), docs by surface (`tep_core.path_surface`), and fix subjects
(`tep_core.rework.is_corrective_subject`). Days are UTC days of the author time.
The summary holds counts, so the same history always gives the same summary.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from tep_core.gitutil import GitError, _run_git, read_name_status, read_numstat
from tep_core.granularity import summarize_granularity
from tep_core.identity import email_identity_sha256, normalize_email
from tep_core.path_surface import classify_surface
from tep_core.paths import is_test_path, split_paths
from tep_core.rework import REWORK_WINDOW_DAYS, is_corrective_subject

WINDOW_DAYS = 30
RECENT_DAYS = 365


def _utc_day(value: str) -> str:
    """UTC day of a Unix author timestamp.

    The timestamp, not the ISO form, because real histories carry malformed
    offsets (pallets/werkzeug has one written as +518:00) that ISO parsing rejects.
    """
    return datetime.fromtimestamp(int(value), tz=timezone.utc).date().isoformat()


def resolve_revision(repo: Path, rev: str | None = None) -> str:
    """The commit id of `rev` (default HEAD), refusing anything that is not a commit."""

    return _run_git(
        repo, ["rev-parse", "--verify", "--end-of-options", f"{rev or 'HEAD'}^{{commit}}"]
    ).strip()


def head_day(repo: Path, rev: str | None = None) -> str:
    """UTC day of the author time of `rev` (default HEAD).

    The same day `grift actor` and `grift repo` end their window on when `--as-of` is
    not given (window_basis=legacy_head_date), so the timeline is cut where the
    reports are cut.
    """

    return _utc_day(_run_git(repo, ["log", "-1", "--format=%at", resolve_revision(repo, rev)]).strip())


def _in_range(day: str, until: str | None, since: str | None) -> bool:
    return (until is None or day <= until) and (since is None or day >= since)


def records_and_funnel_by_email(
    repo: Path, rev: str | None = None, until: str | None = None, since: str | None = None
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, dict[str, int]]]:
    """Every non-merge commit with files plus per-email exclusion counters in one git pass.

    Only commits reachable from `rev` (default HEAD) whose author UTC day falls within
    `since`..`until` (inclusive) are placed in `grouped`, as `grift actor` and `grift repo`
    cut them. Excluded non-merge commits (no files, or outside `since`..`until`) are
    counted deterministically in `funnel` without any extra git subprocess call.
    """

    resolved = resolve_revision(repo, rev)
    output = _run_git(
        repo,
        [
            "log",
            "--no-merges",
            "--reverse",
            "--format=%x1e%H%x00%ae%x00%at%x00%s",
            "--name-only",
            resolved,
            "--",
        ],
    )
    try:
        numstat_by_sha = read_numstat(repo, resolved)
    except GitError:
        numstat_by_sha = {}
    try:
        statuses_by_sha = read_name_status(repo, resolved)
    except GitError:
        statuses_by_sha = {}
    grouped: dict[str, list[dict[str, Any]]] = {}
    funnel: dict[str, dict[str, int]] = {}
    for chunk in output.split("\x1e")[1:]:
        head, _, body = chunk.partition("\n")
        parts = head.split("\x00", 3)
        if len(parts) != 4:
            continue
        sha, email, when, subject = parts
        norm = normalize_email(email)
        counters = funnel.setdefault(
            norm,
            {"nonmerge_total": 0, "empty_no_files": 0, "out_of_window": 0},
        )
        counters["nonmerge_total"] += 1
        files = [line for line in body.splitlines() if line.strip()]
        day = _utc_day(when)
        if not files:
            counters["empty_no_files"] += 1
            continue
        if not _in_range(day, until, since):
            counters["out_of_window"] += 1
            continue
        prod_paths, test_paths, _docs_paths = split_paths(files)
        has_prod = bool(prod_paths)
        has_test = bool(test_paths)
        record: dict[str, Any] = {
            "sha": sha,
            "day": day,
            "ts": int(when),
            "production": has_prod,
            "test": has_test,
            "docs_only": all(classify_surface(path) == "docs" for path in files),
            "fix": is_corrective_subject(subject),
            "areas": _areas(files),
            "files_changed": len(files),
            "prod_paths": tuple(prod_paths),
        }
        if sha in numstat_by_sha:
            record["lines_changed"] = sum(
                added + deleted for _path, added, deleted in numstat_by_sha[sha]
            )
        if sha in statuses_by_sha:
            statuses = set(statuses_by_sha[sha])
            record["has_new_file"] = bool(statuses & {"A", "C"})
            record["has_modify_existing"] = bool(statuses & {"M", "D"})
        grouped.setdefault(norm, []).append(record)
    return grouped, funnel


def records_by_email(
    repo: Path, rev: str | None = None, until: str | None = None, since: str | None = None
) -> dict[str, list[dict[str, Any]]]:
    """Every non-merge commit with files, grouped by normalized author email, oldest first.

    Only commits reachable from `rev` (default HEAD) whose author UTC day falls within
    `since`..`until` (inclusive) are read, as `grift actor` and `grift repo` cut them.
    """

    return records_and_funnel_by_email(repo, rev, until=until, since=since)[0]


def _areas(files: list[str]) -> list[str]:
    """One place per file, chosen the way the actor report's work areas are (test
    first). A file the "test" flag counts as a test is only a test, so a commit that
    only changes tests never counts as "<area> with tests"; `.tests/helpers.py` is a
    test to `is_test_path` but server-side code to `classify_surface` (review, 2026-12-07)."""

    tests = [path for path in files if is_test_path(path)]
    places = {classify_surface(path) for path in files if not is_test_path(path)} - {"other"}
    return sorted(places | ({"test"} if tests else set()))


def merge_days_and_counts_by_email(
    repo: Path, rev: str | None = None, until: str | None = None, since: str | None = None
) -> tuple[dict[str, list[str]], dict[str, dict[str, int]]]:
    """UTC days of in-window merges plus total/in-window/out-of-window merge counts per email."""

    days: dict[str, list[str]] = {}
    counts: dict[str, dict[str, int]] = {}
    output = _run_git(
        repo, ["log", "--merges", "--format=%ae%x00%at", resolve_revision(repo, rev), "--"]
    )
    for line in output.splitlines():
        email, _, when = line.partition("\x00")
        if not when.strip():
            continue
        norm = normalize_email(email)
        entry = counts.setdefault(norm, {"merges_total": 0, "merges_in_window": 0, "merges_out_of_window": 0})
        entry["merges_total"] += 1
        day = _utc_day(when)
        if _in_range(day, until, since):
            entry["merges_in_window"] += 1
            days.setdefault(norm, []).append(day)
        else:
            entry["merges_out_of_window"] += 1
    return {email: sorted(values) for email, values in days.items()}, counts


def merge_days_by_email(
    repo: Path, rev: str | None = None, until: str | None = None, since: str | None = None
) -> dict[str, list[str]]:
    """UTC days of the merge commits per normalized author email (git records who merged)."""

    return merge_days_and_counts_by_email(repo, rev, until=until, since=since)[0]


def commit_records(
    repo: Path,
    digests: set[str],
    rev: str | None = None,
    until: str | None = None,
    since: str | None = None,
) -> list[dict[str, Any]]:
    """One record per non-merge commit by the person, oldest first."""

    records: list[dict[str, Any]] = []
    for email, rows in records_by_email(repo, rev, until, since).items():
        if email_identity_sha256(email) in digests:
            records.extend(rows)
    return sorted(records, key=lambda record: record["day"])


def merge_days(
    repo: Path,
    digests: set[str],
    rev: str | None = None,
    until: str | None = None,
    since: str | None = None,
) -> list[str]:
    return sorted(
        day
        for email, values in merge_days_by_email(repo, rev, until, since).items()
        if email_identity_sha256(email) in digests
        for day in values
    )


def merge_count(
    repo: Path,
    digests: set[str],
    rev: str | None = None,
    until: str | None = None,
    since: str | None = None,
) -> int:
    return len(merge_days(repo, digests, rev, until, since))


def _months_between(first: str, last: str) -> int:
    a, b = date.fromisoformat(first), date.fromisoformat(last)
    return (b.year - a.year) * 12 + (b.month - a.month) + 1


def densest_window_span(
    days: Iterable[str], window: int = WINDOW_DAYS
) -> tuple[int, str | None, str | None]:
    """The most records inside any `window`-day span, with the first and last day of
    those records. Among equally dense spans the latest is taken, so the period a
    reader is shown is the most recent one."""

    ordered = sorted(date.fromisoformat(day) for day in days)
    best, first, last, start = 0, None, None, 0
    for end, current in enumerate(ordered):
        while (current - ordered[start]).days >= window:
            start += 1
        if end - start + 1 >= best:
            best, first, last = end - start + 1, ordered[start], current
    return best, (first.isoformat() if first else None), (last.isoformat() if last else None)


def densest_window(days: Iterable[str], window: int = WINDOW_DAYS) -> int:
    """The most records that fall inside any `window`-day span."""

    return densest_window_span(days, window)[0]


def recent_window(anchor: str, days: int = RECENT_DAYS) -> tuple[str, str]:
    """The `days` days that end on `anchor` (inclusive), as (first day, anchor)."""

    return (date.fromisoformat(anchor) - timedelta(days=days - 1)).isoformat(), anchor


def _support(days: list[str], recent: tuple[str, str] | None) -> dict[str, Any]:
    """When the changes behind a tendency happened: how many, the first and last
    day, and (with a recent window) how many fall inside it. Counts only."""

    entry: dict[str, Any] = {
        "n": len(days),
        "first": min(days) if days else None,
        "last": max(days) if days else None,
    }
    if recent is not None:
        entry["recent"] = sum(1 for day in days if day >= recent[0])
    return entry


def _supports(
    records: list[dict[str, Any]],
    production_days: list[str],
    docs_days: list[str],
    recent: tuple[str, str] | None,
) -> tuple[int, dict[str, Any]]:
    """The densest 30-day count and when each tendency's supporting changes happened."""

    densest, window_first, window_last = densest_window_span(production_days)
    window_days = [
        day for day in production_days if window_first and window_first <= day <= window_last
    ]
    tested_areas: dict[str, list[str]] = {}
    for record in records:
        if record["test"]:
            for area in record.get("areas") or ():
                tested_areas.setdefault(area, []).append(record["day"])
    return densest, {
        "all": _support([record["day"] for record in records], recent),
        "docs_only": _support(docs_days, recent),
        "sprint_window": _support(window_days, recent),
        "area_with_tests": {
            area: _support(values, recent) for area, values in sorted(tested_areas.items())
        },
    }


def summarize(
    records: list[dict[str, Any]],
    *,
    merge_days: list[str] | None = None,
    recent: tuple[str, str] | None = None,
) -> dict[str, Any]:
    """Counts of the person's changes, and when the support of each tendency happened.

    `recent` is the window from `recent_window`; changes dated after its last day
    (an author clock ahead of HEAD) count as recent, never as old.
    """

    if not records:
        summary: dict[str, Any] = {"commits": 0}
        if merge_days is not None:
            summary["merge_commits"] = len(merge_days)
        return summary
    days = [record["day"] for record in records]
    production_days = [record["day"] for record in records if record["production"]]
    docs_days = [record["day"] for record in records if record["docs_only"]]
    densest, support = _supports(records, production_days, docs_days, recent)
    summary = {
        "commits": len(records),
        "first_day": min(days),
        "last_day": max(days),
        "active_months": len({day[:7] for day in days}),
        "span_months": _months_between(min(days), max(days)),
        "production_commits": len(production_days),
        "production_with_tests": sum(1 for r in records if r["production"] and r["test"]),
        "test_only_commits": sum(1 for r in records if not r["production"] and r["test"]),
        "densest_30d_production": densest,
        "docs_only_commits": len(docs_days),
        "docs_months": len({day[:7] for day in docs_days}),
        "fix_commits": sum(1 for record in records if record["fix"]),
        "fix_with_tests": sum(1 for record in records if record["fix"] and record["test"]),
        "area_commits": _area_counts(records, with_tests=False),
        "area_with_tests": _area_counts(records, with_tests=True),
        "change_granularity": summarize_granularity(records),
        "commit_intervals": _commit_intervals(records),
        "support": support,
    }
    if merge_days is not None:
        summary["merge_commits"] = len(merge_days)
        support["merges"] = _support(sorted(merge_days), recent)
    if recent is not None:
        summary["recent_window"] = {"since": recent[0], "until": recent[1]}
    return summary


def _commit_intervals(records: list[dict[str, Any]]) -> dict[str, int]:
    """Consecutive commit-interval counts over the exact timeline population."""
    if len(records) < 2:
        return {"gaps": 0, "le_2d": 0, "ge_30d": 0}
    if all(isinstance(r.get("ts"), int) and not isinstance(r.get("ts"), bool) for r in records):
        ordered_ts = sorted((int(r["ts"]), str(r.get("sha") or "")) for r in records)
        gaps = [(right[0] - left[0]) / 86400.0 for left, right in zip(ordered_ts, ordered_ts[1:])]
    else:
        ordered_days = sorted(date.fromisoformat(str(r["day"])) for r in records)
        gaps = [float((right - left).days) for left, right in zip(ordered_days, ordered_days[1:])]
    return {
        "gaps": len(gaps),
        "le_2d": sum(1 for gap in gaps if gap <= 2.0),
        "ge_30d": sum(1 for gap in gaps if gap >= 30.0),
    }


def rework_counts_from_records(records: Iterable[dict[str, Any]]) -> tuple[int, int, int]:
    """21-day path retouch & corrective-fix counts on the exact deduplicated records.

    Matches `tep_core.rework.rework_metrics` on one repository's production commits,
    returning `(population, corrective_commits, retouch_commits)` with zero extra git calls.
    """
    prod_records = [r for r in records if r.get("production")]
    if not prod_records:
        return 0, 0, 0
    chrono = sorted(
        prod_records,
        key=lambda r: (str(r.get("day") or ""), int(r.get("ts") or 0), str(r.get("sha") or "")),
    )
    last_touch: dict[str, date] = {}
    retouch = 0
    corrective = 0
    for record in chrono:
        day = date.fromisoformat(str(record["day"]))
        recent_path = False
        for path in record.get("prod_paths") or ():
            prev = last_touch.get(path)
            if prev is not None and (day - prev).days <= REWORK_WINDOW_DAYS:
                recent_path = True
            last_touch[path] = day
        if recent_path:
            retouch += 1
            if record.get("fix"):
                corrective += 1
    return len(prod_records), corrective, retouch


def _area_counts(records: list[dict[str, Any]], *, with_tests: bool) -> dict[str, int]:
    counts: dict[str, int] = {}
    for record in records:
        if with_tests and not record["test"]:
            continue
        for area in record.get("areas") or ():
            counts[area] = counts.get(area, 0) + 1
    return dict(sorted(counts.items()))


__all__ = [
    "WINDOW_DAYS",
    "commit_records",
    "RECENT_DAYS",
    "densest_window",
    "densest_window_span",
    "head_day",
    "merge_count",
    "merge_days",
    "merge_days_and_counts_by_email",
    "merge_days_by_email",
    "recent_window",
    "records_and_funnel_by_email",
    "records_by_email",
    "resolve_revision",
    "rework_counts_from_records",
    "summarize",
]
