"""Focus sessions: start, stop, cancel, and the running-session status.

A session is a plain dict so it survives JSON round-trips untouched:

    {
      "id": "20261130-090512",
      "started_at": "2026-11-30T09:05:12+00:00",
      "ended_at": "2026-11-30T09:31:04+00:00",
      "tag": "coding",
      "note": "finished the auth refactor",
      "planned_minutes": 25,
      "partial": false,
    }

Times are stored in UTC and shown in local time. The ``now`` argument
on every function is a callable returning the current time — the CLI
passes ``datetime.now(timezone.utc)`` and the tests pass a fake clock,
so session math is testable without sleeping.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from . import store
from .errors import AlreadyRunningError, NoActiveSessionError, ValidationError

# A session shorter than this is almost certainly an accidental
# start/stop, so `stop` warns instead of silently logging 4 seconds.
MIN_SANE_SECONDS = 60

# Tags are just labels — keep them short and shell-friendly.
MAX_TAG_LENGTH = 30


def _new_id(now: datetime) -> str:
    return now.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(2)


def _validate_tag(tag: str | None) -> str | None:
    if tag is None:
        return None
    tag = tag.strip()
    if not tag:
        raise ValidationError("A tag can't be empty — drop the --tag flag or give it a word.")
    if len(tag) > MAX_TAG_LENGTH:
        raise ValidationError(f"Tag too long ({len(tag)} chars, max {MAX_TAG_LENGTH}).")
    if any(ch.isspace() for ch in tag):
        raise ValidationError("Tags can't contain spaces — use one word, like 'coding'.")
    return tag


def _validate_minutes(value: int, what: str) -> int:
    if value < 1:
        raise ValidationError(f"{what} must be at least 1 minute, got {value}.")
    if value > 12 * 60:
        raise ValidationError(f"{what} can't be more than 12 hours ({12 * 60} minutes).")
    return value


def start(
    tag: str | None = None,
    planned_minutes: int | None = None,
    now: Callable[[], datetime] | None = None,
    directory: Path | None = None,
) -> dict:
    """Begin a focus session. Errors if one is already running."""
    clock = now or (lambda: datetime.now(timezone.utc))
    tag = _validate_tag(tag)
    if planned_minutes is not None:
        _validate_minutes(planned_minutes, "Planned length")

    if store.load_active(directory) is not None:
        raise AlreadyRunningError(
            "A session is already running. Stop it first "
            "(`deepclock stop`) or discard it (`deepclock cancel`)."
        )

    started = clock()
    session = {
        "id": _new_id(started),
        "started_at": started.isoformat(),
        "ended_at": None,
        "tag": tag,
        "note": None,
        "planned_minutes": planned_minutes,
        "partial": False,
    }
    store.save_active(session, directory)
    return session


def stop(
    note: str | None = None,
    now: Callable[[], datetime] | None = None,
    directory: Path | None = None,
) -> tuple[dict, int]:
    """End the running session, log it, and return (session, seconds)."""
    clock = now or (lambda: datetime.now(timezone.utc))
    active = store.load_active(directory)
    if active is None:
        raise NoActiveSessionError(
            "Nothing is running. Start one first with `deepclock start`."
        )

    ended = clock()
    started = datetime.fromisoformat(active["started_at"])
    seconds = max(0, int((ended - started).total_seconds()))
    active["ended_at"] = ended.isoformat()
    active["note"] = note.strip() if note else None

    sessions = store.load_sessions(directory)
    sessions.append(active)
    store.save_sessions(sessions, directory)
    store.clear_active(directory)
    return active, seconds


def cancel(directory: Path | None = None) -> dict:
    """Discard the running session without logging it."""
    active = store.load_active(directory)
    if active is None:
        raise NoActiveSessionError("Nothing is running, so nothing to cancel.")
    store.clear_active(directory)
    return active


def status(
    now: Callable[[], datetime] | None = None,
    directory: Path | None = None,
) -> tuple[dict, int] | None:
    """The running session and its elapsed seconds, or None."""
    clock = now or (lambda: datetime.now(timezone.utc))
    active = store.load_active(directory)
    if active is None:
        return None
    started = datetime.fromisoformat(active["started_at"])
    elapsed = max(0, int((clock() - started).total_seconds()))
    return active, elapsed


def duration_seconds(session: dict) -> int:
    """Length of a finished session in seconds (0 if malformed)."""
    try:
        start = datetime.fromisoformat(session["started_at"])
        end = datetime.fromisoformat(session["ended_at"])
    except (KeyError, ValueError, TypeError):
        return 0
    return max(0, int((end - start).total_seconds()))


def format_duration(total_seconds: int) -> str:
    """48:05 for under an hour, 2h 13m beyond it. 0s stays honest."""
    total_seconds = max(0, int(total_seconds))
    hours, rest = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    return f"{minutes}:{seconds:02d}"


def local_time(iso_timestamp: str) -> datetime:
    """Parse a stored UTC timestamp into local time for display."""
    return datetime.fromisoformat(iso_timestamp).astimezone()


def sessions_on(sessions: list[dict], day: datetime) -> list[dict]:
    """Sessions whose local start date is the given day."""
    target = day.date()
    out = []
    for session in sessions:
        try:
            if local_time(session["started_at"]).date() == target:
                out.append(session)
        except (KeyError, ValueError, TypeError):
            continue  # a hand-edited bad row shouldn't kill the report
    return out


def recent(sessions: list[dict], limit: int = 10) -> list[dict]:
    """Most recent sessions first, capped at `limit`."""
    return sorted(
        sessions, key=lambda s: s.get("started_at", ""), reverse=True
    )[:limit]
