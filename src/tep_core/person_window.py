"""The period a person view counts and how recency is shown (ADR-0008 R3).

Three choices, one for every project of a run so the projects stay comparable:

- ``recent`` (default): tendencies are judged on the whole history; each names how
  many of its supporting changes fall in the last ``recent_days`` days that end on the
  anchor day, and takes the past form when none does.
- ``all``: the whole history, with the period of the supporting changes.
- ``period``: only changes from ``since`` to ``as_of`` (or the anchor day) count.

The anchor day is ``as_of`` when given, otherwise the latest author day (UTC) of the
HEADs passed, so a dormant repository reads as past next to an active one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from tep_core.patterns import undecidable
from tep_core.timeline import RECENT_DAYS, recent_window

MODES = ("recent", "all", "period")


@dataclass(frozen=True)
class Window:
    mode: str
    since: str | None
    as_of: str | None
    anchor: str
    recent_days: int | None

    @property
    def basis(self) -> str:
        return "explicit_as_of" if self.as_of else "latest_head_date"

    @property
    def recent(self) -> tuple[str, str] | None:
        if self.mode != "recent" or not self.recent_days:
            return None
        return recent_window(self.anchor, self.recent_days)

    @property
    def period_days(self) -> int | None:
        if self.mode != "period" or not self.since:
            return None
        return (date.fromisoformat(self.anchor) - date.fromisoformat(self.since)).days + 1

    @property
    def cannot_judge(self) -> list[str]:
        return undecidable(self.period_days)

    def record(self) -> dict[str, Any]:
        recent = self.recent
        return {
            "mode": self.mode,
            "since_day": self.since,
            "as_of": self.as_of,
            "anchor_day": self.anchor,
            "basis": self.basis,
            "recent_days": self.recent_days if recent else None,
            "recent_since": recent[0] if recent else None,
            "period_days": self.period_days,
        }


def _day(value: str | None, flag: str) -> str | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValueError(f"{flag} は YYYY-MM-DD で指定してください: {value!r}") from exc


def resolve_window(
    *,
    mode: str | None,
    since: str | None,
    as_of: str | None,
    recent_days: int | None,
    head_days: list[str],
) -> Window:
    """The run's window, or ValueError with a message for the person running it."""

    since, as_of = _day(since, "--since"), _day(as_of, "--as-of")
    if since and mode not in (None, "period"):
        raise ValueError("--since は --window all とは一緒に使えません")
    chosen = "period" if since else (mode or "recent")
    if chosen not in MODES:
        raise ValueError(f"--window は {', '.join(MODES)} のどれかです")
    if chosen == "period" and not since:
        raise ValueError("--window period には --since が要ります")
    if recent_days is not None and recent_days < 1:
        raise ValueError("--recent は 1 以上の日数です")
    anchor = as_of or max(head_days)
    if since and since > anchor:
        raise ValueError(f"--since（{since}）が、数える最後の日（{anchor}）より後です")
    return Window(
        mode=chosen,
        since=since,
        as_of=as_of,
        anchor=anchor,
        recent_days=(recent_days or RECENT_DAYS) if chosen == "recent" else None,
    )


__all__ = ["MODES", "Window", "resolve_window"]
