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


def records_by_email(repo: Path) -> dict[str, list[dict[str, Any]]]:
    """Every non-merge commit with files, grouped by normalized author email, oldest first."""

    output = _run_git(
        repo, ["log", "--no-merges", "--reverse", "--format=%x1e%ae%x00%at%x00%s", "--name-only"]
    )
    grouped: dict[str, list[dict[str, Any]]] = {}
    for chunk in output.split("\x1e")[1:]:
        head, _, body = chunk.partition("\n")
        parts = head.split("\x00", 2)
        if len(parts) != 3:
            continue
        email, when, subject = parts
        files = [line for line in body.splitlines() if line.strip()]
        if not files:
            continue
        grouped.setdefault(normalize_email(email), []).append(
            {
                "day": _utc_day(when),
                "production": any(is_prod_path(path) for path in files),
                "test": any(is_test_path(path) for path in files),
                "docs_only": all(classify_surface(path) == "docs" for path in files),
                "fix": is_corrective_subject(subject),
                "areas": sorted({area for path in files for area in matching_surfaces(path)}),
            }
        )
    return grouped


def merges_by_email(repo: Path) -> dict[str, int]:
    """Merge commits per normalized author email (git records who made the merge)."""

    counts: dict[str, int] = {}
    for line in _run_git(repo, ["log", "--merges", "--format=%ae"]).splitlines():
        if line.strip():
            email = normalize_email(line)
            counts[email] = counts.get(email, 0) + 1
    return counts


def commit_records(repo: Path, digests: set[str]) -> list[dict[str, Any]]:
    """One record per non-merge commit by the person, oldest first."""

    records: list[dict[str, Any]] = []
    for email, rows in records_by_email(repo).items():
        if email_identity_sha256(email) in digests:
            records.extend(rows)
    return sorted(records, key=lambda record: record["day"])


def merge_count(repo: Path, digests: set[str]) -> int:
    return sum(
        count
        for email, count in merges_by_email(repo).items()
        if email_identity_sha256(email) in digests
    )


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
    "merge_count",
    "merges_by_email",
    "person_timeline",
    "records_by_email",
    "summarize",
]
