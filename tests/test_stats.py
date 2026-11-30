"""Tests for stats: totals, streaks, best day, chart, tags."""

from datetime import date, timedelta

from deepclock import stats


def _session(day, minutes, tag=None):
    from datetime import datetime

    start = datetime(day.year, day.month, day.day, 9, 0)
    end = start + timedelta(minutes=minutes)
    return {
        "started_at": start.isoformat(),
        "ended_at": end.isoformat(),
        "tag": tag,
        "note": None,
        "partial": False,
    }


D = date(2026, 11, 30)  # a Monday


def test_day_totals_sums_same_day():
    totals = stats.day_totals([_session(D, 25), _session(D, 40)])
    assert totals[D] == 65 * 60


def test_day_totals_empty():
    assert stats.day_totals([]) == {}


def test_current_streak_three_days():
    days = [D - timedelta(days=i) for i in range(3)]
    totals = stats.day_totals([_session(d, 70) for d in days])
    assert stats.current_streak(totals, 60 * 60, today=D) == 3


def test_current_streak_allows_unfinished_today():
    # Yesterday and the day before hit the goal; today is still empty.
    days = [D - timedelta(days=1), D - timedelta(days=2)]
    totals = stats.day_totals([_session(d, 70) for d in days])
    assert stats.current_streak(totals, 60 * 60, today=D) == 2


def test_current_streak_breaks_on_gap():
    days = [D, D - timedelta(days=2)]  # yesterday missing
    totals = stats.day_totals([_session(d, 70) for d in days])
    assert stats.current_streak(totals, 60 * 60, today=D) == 1


def test_current_streak_zero_when_no_recent_goal_day():
    totals = stats.day_totals([_session(D - timedelta(days=5), 70)])
    assert stats.current_streak(totals, 60 * 60, today=D) == 0


def test_goal_threshold_matters():
    totals = stats.day_totals([_session(D, 30), _session(D - timedelta(days=1), 30)])
    assert stats.current_streak(totals, 60 * 60, today=D) == 0
    assert stats.current_streak(totals, 30 * 60, today=D) == 2


def test_longest_streak_finds_run_anywhere():
    days = [D - timedelta(days=i) for i in range(10)]
    # Goal days: 5 in a row, a gap, then 2 in a row.
    hit = {0, 1, 2, 3, 4, 7, 8}
    totals = stats.day_totals(
        [_session(D - timedelta(days=i), 70) for i in hit]
    )
    assert stats.longest_streak(totals, 60 * 60) == 5


def test_longest_streak_empty():
    assert stats.longest_streak({}, 3600) == 0


def test_best_day():
    totals = stats.day_totals(
        [_session(D, 30), _session(D - timedelta(days=1), 90)]
    )
    day, seconds = stats.best_day(totals)
    assert day == D - timedelta(days=1)
    assert seconds == 90 * 60


def test_best_day_none_when_empty():
    assert stats.best_day({}) is None


def test_week_total_only_last_seven_days():
    sessions = [_session(D - timedelta(days=i), 60) for i in range(10)]
    totals = stats.day_totals(sessions)
    assert stats.week_total(totals, today=D) == 7 * 3600


def test_tag_breakdown_orders_by_time():
    sessions = [
        _session(D, 25, tag="coding"),
        _session(D, 40, tag="coding"),
        _session(D, 90, tag="reading"),
        _session(D, 10),
    ]
    rows = stats.tag_breakdown(sessions)
    assert rows[0][0] == "reading" and rows[0][1] == 90 * 60
    assert rows[1][0] == "coding" and rows[1][2] == 2
    assert rows[2][0] == "(no tag)"


def test_week_chart_shows_empty_days():
    totals = stats.day_totals([_session(D, 60)])
    lines = stats.week_chart(totals, today=D)
    assert len(lines) == 7
    assert lines[-1].startswith("today")
    assert "60m" in lines[-1]
    assert lines[0].endswith("0m")  # six days ago: nothing


def test_summary_empty_log():
    report = stats.summary([], 60, today=D)
    assert report["total_sessions"] == 0
    assert report["current_streak"] == 0
    assert report["best_day"] is None
