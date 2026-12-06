"""A person's changes over time, for the work patterns (ADR-0007).

Reads the non-merge commits whose author email digest is in the person's identity
and classifies each one with grift's existing rules only: production / test paths
(`tep_core.paths`), docs by surface (`tep_core.path_surface`), and fix subjects
(`tep_core.rework.is_corrective_subject`). Days are UTC days of the author time.
The summary holds counts, so the same history always gives the same summary.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from tep_core.gitutil import _run_git
from tep_core.identity import email_identity_sha256, normalize_email
from tep_core.path_surface import classify_surface, matching_surfaces
from tep_core.paths import is_prod_path, is_test_path
from tep_core.rework import is_corrective_subject

WINDOW_DAYS = 30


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


def records_by_email(
    repo: Path, rev: str | None = None, until: str | None = None, since: str | None = None
) -> dict[str, list[dict[str, Any]]]:
    """Every non-merge commit with files, grouped by normalized author email, oldest first.

    Only commits reachable from `rev` (default HEAD) whose author UTC day falls within
    `since`..`until` (inclusive) are read, as `grift actor` and `grift repo` cut them.
    """

    output = _run_git(
        repo,
        [
            "log",
            "--no-merges",
            "--reverse",
            "--format=%x1e%H%x00%ae%x00%at%x00%s",
            "--name-only",
            resolve_revision(repo, rev),
            "--",
        ],
    )
    grouped: dict[str, list[dict[str, Any]]] = {}
    for chunk in output.split("\x1e")[1:]:
        head, _, body = chunk.partition("\n")
        parts = head.split("\x00", 3)
        if len(parts) != 4:
            continue
        sha, email, when, subject = parts
        files = [line for line in body.splitlines() if line.strip()]
        day = _utc_day(when)
        if not files or not _in_range(day, until, since):
            continue
        grouped.setdefault(normalize_email(email), []).append(
            {
                "sha": sha,
                "day": day,
                "production": any(is_prod_path(path) for path in files),
                "test": any(is_test_path(path) for path in files),
                "docs_only": all(classify_surface(path) == "docs" for path in files),
                "fix": is_corrective_subject(subject),
                "areas": sorted({area for path in files for area in matching_surfaces(path)}),
            }
        )
    return grouped


def merge_days_by_email(
    repo: Path, rev: str | None = None, until: str | None = None, since: str | None = None
) -> dict[str, list[str]]:
    """UTC days of the merge commits per normalized author email (git records who merged)."""

    days: dict[str, list[str]] = {}
    output = _run_git(
        repo, ["log", "--merges", "--format=%ae%x00%at", resolve_revision(repo, rev), "--"]
    )
    for line in output.splitlines():
        email, _, when = line.partition("\x00")
        if not when.strip():
            continue
        day = _utc_day(when)
        if _in_range(day, until, since):
            days.setdefault(normalize_email(email), []).append(day)
    return {email: sorted(values) for email, values in days.items()}


def merges_by_email(
    repo: Path, rev: str | None = None, until: str | None = None, since: str | None = None
) -> dict[str, int]:
    """Merge commits per normalized author email (git records who made the merge)."""

    return {
        email: len(values)
        for email, values in merge_days_by_email(repo, rev, until, since).items()
    }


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


def densest_window(days: Iterable[str], window: int = WINDOW_DAYS) -> int:
    """The most records that fall inside any `window`-day span."""

    ordered = sorted(date.fromisoformat(day) for day in days)
    best, start = 0, 0
    for end, current in enumerate(ordered):
        while (current - ordered[start]).days >= window:
            start += 1
        best = max(best, end - start + 1)
    return best


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {"commits": 0}
    days = [record["day"] for record in records]
    production_days = [record["day"] for record in records if record["production"]]
    docs_days = [record["day"] for record in records if record["docs_only"]]
    return {
        "commits": len(records),
        "first_day": min(days),
        "last_day": max(days),
        "active_months": len({day[:7] for day in days}),
        "span_months": _months_between(min(days), max(days)),
        "production_commits": len(production_days),
        "production_with_tests": sum(1 for r in records if r["production"] and r["test"]),
        "densest_30d_production": densest_window(production_days),
        "docs_only_commits": len(docs_days),
        "docs_months": len({day[:7] for day in docs_days}),
        "fix_commits": sum(1 for record in records if record["fix"]),
        "area_commits": _area_counts(records, with_tests=False),
        "area_with_tests": _area_counts(records, with_tests=True),
    }


def _area_counts(records: list[dict[str, Any]], *, with_tests: bool) -> dict[str, int]:
    counts: dict[str, int] = {}
    for record in records:
        if with_tests and not record["test"]:
            continue
        for area in record.get("areas") or ():
            counts[area] = counts.get(area, 0) + 1
    return dict(sorted(counts.items()))


def person_timeline(repo: Path, digests: set[str]) -> dict[str, Any]:
    summary = summarize(commit_records(repo, digests))
    summary["merge_commits"] = merge_count(repo, digests)
    return summary


__all__ = [
    "WINDOW_DAYS",
    "commit_records",
    "densest_window",
    "head_day",
    "merge_count",
    "merge_days",
    "merge_days_by_email",
    "merges_by_email",
    "person_timeline",
    "records_by_email",
    "resolve_revision",
    "summarize",
]
