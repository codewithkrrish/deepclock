"""Tests for sessions: start/stop/cancel, validation, formatting."""

from datetime import datetime, timedelta, timezone

import pytest

from deepclock import sessions
from deepclock.errors import AlreadyRunningError, NoActiveSessionError, ValidationError


def _clock(*times):
    """A fake clock that returns the given times in order, then the last."""
    it = iter(times)

    def now():
        try:
            return next(it)
        except StopIteration:
            return times[-1]

    return now


T0 = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
T1 = datetime(2026, 11, 30, 9, 25, tzinfo=timezone.utc)


def test_start_stop_happy_path(tmp_path):
    session = sessions.start(tag="coding", planned_minutes=25,
                             now=lambda: T0, directory=tmp_path)
    assert session["tag"] == "coding"
    assert session["planned_minutes"] == 25
    assert session["ended_at"] is None

    finished, seconds = sessions.stop(now=lambda: T1, directory=tmp_path)
    assert seconds == 25 * 60
    assert finished["ended_at"] == T1.isoformat()
    # active file cleared, session logged
    assert sessions.status(directory=tmp_path) is None
    from deepclock import store
    assert len(store.load_sessions(tmp_path)) == 1


def test_double_start_is_an_error(tmp_path):
    sessions.start(now=lambda: T0, directory=tmp_path)
    with pytest.raises(AlreadyRunningError):
        sessions.start(now=lambda: T0, directory=tmp_path)


def test_stop_without_start_is_an_error(tmp_path):
    with pytest.raises(NoActiveSessionError):
        sessions.stop(now=lambda: T0, directory=tmp_path)


def test_cancel_discards_without_logging(tmp_path):
    sessions.start(now=lambda: T0, directory=tmp_path)
    sessions.cancel(directory=tmp_path)
    assert sessions.status(directory=tmp_path) is None
    from deepclock import store
    assert store.load_sessions(tmp_path) == []


def test_cancel_without_running_is_an_error(tmp_path):
    with pytest.raises(NoActiveSessionError):
        sessions.cancel(directory=tmp_path)


def test_tag_validation(tmp_path):
    with pytest.raises(ValidationError):
        sessions.start(tag="two words", now=lambda: T0, directory=tmp_path)
    with pytest.raises(ValidationError):
        sessions.start(tag="   ", now=lambda: T0, directory=tmp_path)
    with pytest.raises(ValidationError):
        sessions.start(tag="x" * 31, now=lambda: T0, directory=tmp_path)
    ok = sessions.start(tag="coding", now=lambda: T0, directory=tmp_path)
    assert ok["tag"] == "coding"


def test_minutes_validation(tmp_path):
    with pytest.raises(ValidationError):
        sessions.start(planned_minutes=0, now=lambda: T0, directory=tmp_path)
    with pytest.raises(ValidationError):
        sessions.start(planned_minutes=13 * 60, now=lambda: T0, directory=tmp_path)


def test_status_reports_elapsed(tmp_path):
    sessions.start(now=lambda: T0, directory=tmp_path)
    active, elapsed = sessions.status(now=lambda: T0 + timedelta(minutes=7, seconds=30),
                                      directory=tmp_path)
    assert elapsed == 450


def test_status_none_when_idle(tmp_path):
    assert sessions.status(now=lambda: T0, directory=tmp_path) is None


def test_format_duration():
    assert sessions.format_duration(0) == "0:00"
    assert sessions.format_duration(45) == "0:45"
    assert sessions.format_duration(1500) == "25:00"
    assert sessions.format_duration(3600) == "1h 00m"
    assert sessions.format_duration(7980) == "2h 13m"


def test_duration_seconds_handles_bad_rows():
    assert sessions.duration_seconds({}) == 0
    assert sessions.duration_seconds({"started_at": "not-a-date"}) == 0
    good = {"started_at": T0.isoformat(), "ended_at": T1.isoformat()}
    assert sessions.duration_seconds(good) == 1500


def test_sessions_on_uses_local_day():
    # A session starting 23:30 UTC lands on a different local date in
    # timezones east of UTC — the function must follow the local date,
    # whichever that is on this machine.
    late = {"started_at": "2026-11-30T23:30:00+00:00",
            "ended_at": "2026-11-30T23:45:00+00:00", "tag": None}
    local_day = sessions.local_time(late["started_at"])
    assert sessions.sessions_on([late], local_day) == [late]
    assert sessions.sessions_on([late], local_day + timedelta(days=1)) == []
    assert sessions.sessions_on([late], local_day - timedelta(days=1)) == []


def test_recent_orders_newest_first():
    made = [
        {"started_at": "2026-11-28T09:00:00+00:00"},
        {"started_at": "2026-11-30T09:00:00+00:00"},
        {"started_at": "2026-11-29T09:00:00+00:00"},
    ]
    ordered = sessions.recent(made, limit=2)
    assert [s["started_at"][:10] for s in ordered] == ["2026-11-30", "2026-11-29"]
