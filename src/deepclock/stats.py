"""Stats: totals, streaks, best days, and the weekly chart.

All of this is pure functions over the session list, so it's the
easiest part of the codebase to test — and the part most likely to be
wrong if the date math is sloppy. Rules:

- A "day" is a local calendar day (your timezone, not UTC).
- A day counts toward a streak when its focused time meets the daily
  goal (default 60 minutes, settable in config).
- Streaks count backwards from today; if today isn't a goal day yet,
  the current streak is allowed to start from yesterday (you haven't
  failed today, you just haven't finished it).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from .sessions import duration_seconds, local_time

# One block in the weekly bar chart.
CHART_BLOCK_MINUTES = 15
CHART_MAX_BLOCKS = 24  # 6 hours at 15-minute blocks keeps the chart readable


def day_totals(sessions: list[dict]) -> dict[date, int]:
    """Total focused seconds per local calendar day."""
    totals: dict[date, int] = defaultdict(int)
    for session in sessions:
        try:
            day = local_time(session["started_at"]).date()
        except (KeyError, ValueError, TypeError):
            continue
        totals[day] += duration_seconds(session)
    return dict(totals)


def _goal_days(totals: dict[date, int], goal_seconds: int) -> set[date]:
    return {day for day, seconds in totals.items() if seconds >= goal_seconds}


def current_streak(
    totals: dict[date, int], goal_seconds: int, today: date | None = None
) -> int:
    """Consecutive goal days ending today (or yesterday, if today is
    still in progress). 0 when there is no recent goal day."""
    today = today or date.today()
    goal_days = _goal_days(totals, goal_seconds)
    if today not in goal_days:
        today = today - timedelta(days=1)
    streak = 0
    day = today
    while day in goal_days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def longest_streak(totals: dict[date, int], goal_seconds: int) -> int:
    """Longest run of consecutive goal days anywhere in the log."""
    goal_days = sorted(_goal_days(totals, goal_seconds))
    best = run = 0
    previous: date | None = None
    for day in goal_days:
        if previous is not None and day == previous + timedelta(days=1):
            run += 1
        else:
            run = 1
        best = max(best, run)
        previous = day
    return best


def best_day(totals: dict[date, int]) -> tuple[date, int] | None:
    """The (day, seconds) with the most focused time, or None."""
    if not totals:
        return None
    return max(totals.items(), key=lambda item: item[1])


def week_total(totals: dict[date, int], today: date | None = None) -> int:
    """Focused seconds over the last 7 days including today."""
    today = today or date.today()
    start = today - timedelta(days=6)
    return sum(
        seconds for day, seconds in totals.items() if start <= day <= today
    )


def tag_breakdown(sessions: list[dict]) -> list[tuple[str, int, int]]:
    """(tag, seconds, session count) per tag, most time first.
    Untagged sessions are grouped under "(no tag)"."""
    seconds: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for session in sessions:
        tag = session.get("tag") or "(no tag)"
        seconds[tag] += duration_seconds(session)
        counts[tag] += 1
    return sorted(
        ((tag, seconds[tag], counts[tag]) for tag in seconds),
        key=lambda row: row[1],
        reverse=True,
    )


def week_chart(
    totals: dict[date, int], today: date | None = None
) -> list[str]:
    """One ASCII bar per day for the last 7 days, oldest first.

    Each block is 15 minutes of focus. A day with no sessions shows an
    empty bar, not a missing row — gaps should be visible, not hidden.
    """
    today = today or date.today()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    lines = []
    for day in days:
        seconds = totals.get(day, 0)
        minutes = seconds // 60
        blocks = min(CHART_MAX_BLOCKS, minutes // CHART_BLOCK_MINUTES)
        bar = "#" * blocks if blocks else "-"
        label = "today" if day == today else day.strftime("%a")
        lines.append(f"{label:>5}  {bar:<24} {minutes:>4}m")
    return lines


def summary(
    sessions: list[dict], goal_minutes: int, today: date | None = None
) -> dict:
    """Everything `deepclock stats` prints, in one dict."""
    today = today or date.today()
    totals = day_totals(sessions)
    goal_seconds = goal_minutes * 60
    total_seconds = sum(duration_seconds(s) for s in sessions)
    best = best_day(totals)
    return {
        "total_sessions": len(sessions),
        "total_seconds": total_seconds,
        "today_seconds": totals.get(today, 0),
        "week_seconds": week_total(totals, today),
        "current_streak": current_streak(totals, goal_seconds, today),
        "longest_streak": longest_streak(totals, goal_seconds),
        "best_day": best,
        "goal_minutes": goal_minutes,
        "totals": totals,
    }
