"""Deterministic commit granularity and file-change mode statistics (1.0.2a1).

Computed solely from existing `git log --numstat` / `--name-status` metadata
without reading any file contents:

- `lines_changed`: median and interquartile range (Q1, Q3, IQR) of
  (additions + deletions) per commit (binary entries excluded by numstat).
- `files_changed`: median and interquartile range (Q1, Q3, IQR) of touched
  files per commit.
- `file_change_mode`: explicit integer counts (numerator & denominator) of
  commits that added new files (A/C) vs modified existing files (M/D).

Population < MIN_POPULATION_FOR_RATES (20) suppresses summary distribution
statistics (median/IQR) as `not_observed` (`insufficient_population`) while
retaining explicit integer counts for `file_change_mode` (ADR-0007 / ADR-0008).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from tep_core.gitutil import GitCommit
from tep_core.observation import NotObserved
from tep_core.v2_constants import MIN_POPULATION_FOR_RATES
from tep_core.version import GRANULARITY_DEFINITION_VERSION

_NEW_STATUSES = frozenset({"A", "C"})
_MODIFY_STATUSES = frozenset({"M", "D"})


def _quantile(sorted_values: Sequence[int], fraction: float) -> float:
    """Linearly interpolated quantile (inclusive R-7 method), rounded to 1 decimal."""
    n = len(sorted_values)
    if n == 1:
        return round(float(sorted_values[0]), 1)
    position = (n - 1) * fraction
    low = int(position)
    high = min(low + 1, n - 1)
    weight = position - low
    value = sorted_values[low] + (sorted_values[high] - sorted_values[low]) * weight
    return round(float(value), 1)


def _distribution_node(
    values: Sequence[int],
    *,
    unit: str,
    unavailable_reason: str,
    min_population: int = MIN_POPULATION_FOR_RATES,
) -> dict[str, Any]:
    if not values:
        return NotObserved(unavailable_reason).to_dict()
    population = len(values)
    if population < min_population:
        node = NotObserved("insufficient_population").to_dict()
        node["population"] = population
        return node
    ordered = sorted(values)
    q1 = _quantile(ordered, 0.25)
    median = _quantile(ordered, 0.50)
    q3 = _quantile(ordered, 0.75)
    iqr = round(q3 - q1, 1)
    return {
        "kind": "observed",
        "value": median,
        "unit": unit,
        "sample_size": population,
        "population": population,
        "median": median,
        "q1": q1,
        "q3": q3,
        "iqr": iqr,
    }


def _file_change_mode_node(
    *,
    denominator: int,
    new_file_commits: int | None,
    modify_existing_commits: int | None,
    mixed_commits: int | None,
) -> dict[str, Any]:
    if new_file_commits is None or modify_existing_commits is None or mixed_commits is None:
        return NotObserved("commit_paths_unavailable").to_dict()
    return {
        "kind": "observed",
        "value": denominator,
        "unit": "commits",
        "sample_size": denominator,
        "population": denominator,
        "denominator": denominator,
        "new_file_commits": new_file_commits,
        "modify_existing_commits": modify_existing_commits,
        "mixed_commits": mixed_commits,
        "limitations": [
            "Non-exclusive counts: a single commit that both adds new files (A/C) and modifies "
            "existing files (M/D) is counted in both new_file_commits and modify_existing_commits "
            "(the overlap is reported in mixed_commits)."
        ],
    }


def change_granularity(
    commits: Sequence[GitCommit],
    *,
    empty_reason: str,
    statuses_by_sha: Mapping[str, tuple[str, ...]] | None = None,
    min_population: int = MIN_POPULATION_FOR_RATES,
) -> dict[str, Any]:
    """Compute change granularity and new/modify commit counts for report-v2."""
    if not commits:
        payload = NotObserved(empty_reason).to_dict()
        payload["definition_version"] = GRANULARITY_DEFINITION_VERSION
        return payload

    population = len(commits)
    has_numstat = any(commit.numstat for commit in commits)
    line_totals = (
        [sum(added + deleted for _path, added, deleted in commit.numstat) for commit in commits]
        if has_numstat
        else []
    )

    has_files = any(commit.files or commit.numstat for commit in commits)
    file_counts = (
        [len(commit.files) if commit.files else len(commit.numstat) for commit in commits]
        if has_files
        else []
    )

    if statuses_by_sha is not None and any(commit.sha in statuses_by_sha for commit in commits):
        new_count = 0
        modify_count = 0
        mixed_count = 0
        for commit in commits:
            status_set = set(statuses_by_sha.get(commit.sha, ()))
            has_new = bool(status_set & _NEW_STATUSES)
            has_mod = bool(status_set & _MODIFY_STATUSES)
            if has_new:
                new_count += 1
            if has_mod:
                modify_count += 1
            if has_new and has_mod:
                mixed_count += 1
        mode_node = _file_change_mode_node(
            denominator=population,
            new_file_commits=new_count,
            modify_existing_commits=modify_count,
            mixed_commits=mixed_count,
        )
    else:
        mode_node = _file_change_mode_node(
            denominator=population,
            new_file_commits=None,
            modify_existing_commits=None,
            mixed_commits=None,
        )

    return {
        "kind": "observed",
        "unit": "profile",
        "definition_version": GRANULARITY_DEFINITION_VERSION,
        "sample_size": population,
        "population": population,
        "lines_changed": _distribution_node(
            line_totals,
            unit="lines",
            unavailable_reason="numstat_unavailable",
            min_population=min_population,
        ),
        "files_changed": _distribution_node(
            file_counts,
            unit="files",
            unavailable_reason="commit_paths_unavailable",
            min_population=min_population,
        ),
        "file_change_mode": mode_node,
        "limitations": [
            "Computed from git log --numstat / --name-status without reading file contents.",
            "Quartiles (q1, median, q3, iqr) use linear interpolation with inclusive endpoints (R type-7 / method='inclusive').",
            "Line counts exclude binary diffs reported as '-' by git numstat.",
            "Commit granularity reflects repository workflow (e.g. squash vs atomic commits), not skill.",
        ],
    }


def summarize_granularity(
    records: Sequence[Mapping[str, Any]],
    *,
    empty_reason: str = "no_actor_commits",
    min_population: int = MIN_POPULATION_FOR_RATES,
) -> dict[str, Any]:
    """Compute change granularity from timeline commit records (person-v1)."""
    if not records:
        payload = NotObserved(empty_reason).to_dict()
        payload["definition_version"] = GRANULARITY_DEFINITION_VERSION
        return payload

    population = len(records)
    line_values = [
        int(record["lines_changed"])
        for record in records
        if isinstance(record.get("lines_changed"), int)
        and not isinstance(record.get("lines_changed"), bool)
    ]
    file_values = [
        int(record["files_changed"])
        for record in records
        if isinstance(record.get("files_changed"), int)
        and not isinstance(record.get("files_changed"), bool)
    ]
    has_mode = any(
        "has_new_file" in record or "has_modify_existing" in record for record in records
    )
    if has_mode:
        new_count = sum(1 for record in records if record.get("has_new_file"))
        modify_count = sum(1 for record in records if record.get("has_modify_existing"))
        mixed_count = sum(
            1
            for record in records
            if record.get("has_new_file") and record.get("has_modify_existing")
        )
        mode_node = _file_change_mode_node(
            denominator=population,
            new_file_commits=new_count,
            modify_existing_commits=modify_count,
            mixed_commits=mixed_count,
        )
    else:
        mode_node = _file_change_mode_node(
            denominator=population,
            new_file_commits=None,
            modify_existing_commits=None,
            mixed_commits=None,
        )

    return {
        "kind": "observed",
        "unit": "profile",
        "definition_version": GRANULARITY_DEFINITION_VERSION,
        "sample_size": population,
        "population": population,
        "lines_changed": _distribution_node(
            line_values,
            unit="lines",
            unavailable_reason="numstat_unavailable",
            min_population=min_population,
        ),
        "files_changed": _distribution_node(
            file_values,
            unit="files",
            unavailable_reason="commit_paths_unavailable",
            min_population=min_population,
        ),
        "file_change_mode": mode_node,
        "limitations": [
            "Computed from git log --numstat / --name-status without reading file contents.",
            "Quartiles (q1, median, q3, iqr) use linear interpolation with inclusive endpoints (R type-7 / method='inclusive').",
            "Line counts exclude binary diffs reported as '-' by git numstat.",
            "Commit granularity reflects repository workflow (e.g. squash vs atomic commits), not skill.",
        ],
    }


__all__ = ["change_granularity", "summarize_granularity"]
