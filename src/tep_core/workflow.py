"""How a project takes changes in, from git facts only (ADR-0008 R6).

Whether a person's integrating work is visible in git depends on the project, not on
the person: a merge commit records who merged, a squash merged on the forge's web
records the forge as committer, and a linear history records neither. Measured on 33
public repositories (2026-12-06), the integrator tendency showed for 36 of 159 people
in merge-commit projects, 8 of 121 in squash projects and 0 of 77 in linear ones.
"""

from __future__ import annotations

import re
from pathlib import Path

from tep_core.gitutil import _run_git
from tep_core.timeline import _utc_day, resolve_revision

# Committers a forge writes when a change is merged from its web interface.
FORGE_WEB_COMMITTERS = frozenset({"noreply@github.com"})
SQUASH_SUBJECT_RE = re.compile(r"\(#\d+\)\s*$")
RECENT_SECONDS = 365 * 86400
MERGE_SHARE = 0.2
SQUASH_SHARE = 0.5

STYLE_NAMES: dict[str, str] = {
    "merge_commits": "merge commit で取り込む",
    "squash_on_forge": "forge で squash して取り込む",
    "linear": "履歴が一直線",
    "no_changes": "変更が無い",
}


def integration_style(repo: Path, rev: str | None = None, until: str | None = None) -> str:
    """The way the last year of the project (ending on its latest commit, or on `until`)
    took changes in.

    merge_commits: merge commits are at least 20% of the year's commits.
    squash_on_forge: otherwise, at least half of the non-merge commits were committed by
    the forge's web with a "(#123)" subject.
    linear: neither.
    """

    output = _run_git(
        repo, ["log", "--format=%P%x00%ce%x00%ct%x00%s", resolve_revision(repo, rev), "--"]
    )
    rows = [line.split("\x00", 3) for line in output.splitlines() if line.count("\x00") == 3]
    if until is not None:  # the year ends on --as-of, as the rest of the person view
        rows = [row for row in rows if _utc_day(row[2]) <= until]
    if not rows:
        return "no_changes"
    latest = max(int(row[2]) for row in rows)
    recent = [row for row in rows if int(row[2]) >= latest - RECENT_SECONDS]
    merges = [row for row in recent if len(row[0].split()) > 1]
    if len(merges) >= MERGE_SHARE * len(recent):
        return "merge_commits"
    others = [row for row in recent if len(row[0].split()) <= 1]
    squashed = [
        row
        for row in others
        if row[1].strip().lower() in FORGE_WEB_COMMITTERS and SQUASH_SUBJECT_RE.search(row[3])
    ]
    if others and len(squashed) >= SQUASH_SHARE * len(others):
        return "squash_on_forge"
    return "linear"


__all__ = ["FORGE_WEB_COMMITTERS", "STYLE_NAMES", "integration_style"]
