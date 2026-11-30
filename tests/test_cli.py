"""End-to-end CLI tests: real main() against a temp data directory."""

import json

import pytest

from deepclock import cli, store


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("DEEPCLOCK_HOME", str(tmp_path))
    return tmp_path


def test_start_stop_status_cycle(capsys, home):
    assert cli.main(["start", "--tag", "coding", "--minutes", "25"]) == 0
    out = capsys.readouterr().out
    assert "Focus started" in out

    assert cli.main(["status"]) == 0
    assert "Running since" in capsys.readouterr().out

    assert cli.main(["stop", "--note", "did the thing"]) == 0
    assert "Logged" in capsys.readouterr().out

    # second stop errors, no traceback
    assert cli.main(["stop"]) == 1
    err = capsys.readouterr().err
    assert "Nothing is running" in err
    assert "Traceback" not in err


def test_double_start_errors_cleanly(capsys, home):
    cli.main(["start"])
    assert cli.main(["start"]) == 1
    assert "already running" in capsys.readouterr().err


def test_cancel_then_start_again(capsys, home):
    cli.main(["start"])
    assert cli.main(["cancel"]) == 0
    assert cli.main(["start"]) == 0


def test_today_and_stats_on_empty_log(capsys, home):
    assert cli.main(["today"]) == 0
    assert "No sessions yet" in capsys.readouterr().out
    assert cli.main(["stats"]) == 0
    assert "0 sessions" in capsys.readouterr().out


def test_log_and_export(capsys, home, tmp_path):
    cli.main(["start", "--tag", "reading"])
    cli.main(["stop"])
    assert cli.main(["log"]) == 0
    assert "reading" in capsys.readouterr().out

    out_csv = tmp_path / "sessions.csv"
    assert cli.main(["export", "--format", "csv", "--output", str(out_csv)]) == 0
    assert "reading" in out_csv.read_text(encoding="utf-8")

    # overwrite needs --force
    assert cli.main(["export", "--format", "csv", "--output", str(out_csv)]) == 2
    assert "already exists" in capsys.readouterr().err
    assert cli.main(["export", "--format", "csv", "--output", str(out_csv), "--force"]) == 0


def test_clear_dry_run_then_force(capsys, home):
    cli.main(["start"])
    cli.main(["stop"])
    assert cli.main(["clear", "--dry-run"]) == 0
    assert "dry run" in capsys.readouterr().out
    # dry run deletes nothing
    assert len(store.load_sessions(home)) == 1

    # without --force it refuses
    assert cli.main(["clear"]) == 2
    assert " --force" in capsys.readouterr().err

    assert cli.main(["clear", "--force"]) == 0
    assert store.load_sessions(home) == []


def test_config_show_and_set(capsys, home):
    assert cli.main(["config"]) == 0
    assert "daily_goal_minutes = 60" in capsys.readouterr().out

    assert cli.main(["config", "set", "daily_goal_minutes", "90"]) == 0
    assert "daily_goal_minutes = 90" in capsys.readouterr().out
    assert store.load_config(home)["daily_goal_minutes"] == 90

    assert cli.main(["config", "set", "nope", "5"]) == 2
    assert "Unknown setting" in capsys.readouterr().err

    assert cli.main(["config", "set", "daily_goal_minutes", "abc"]) == 2
    assert "isn't a number" in capsys.readouterr().err


def test_focus_logs_a_finished_block(monkeypatch, capsys, home):
    monkeypatch.setattr(
        "deepclock.timer.run_focus", lambda w, b: (25 * 60, True)
    )
    assert cli.main(["focus", "--work", "25", "--break", "5", "--tag", "writing"]) == 0
    assert "Logged 25:00" in capsys.readouterr().out
    sessions = store.load_sessions(home)
    assert len(sessions) == 1
    assert sessions[0]["tag"] == "writing"
    assert sessions[0]["partial"] is False


def test_focus_partial_when_stopped_early(monkeypatch, capsys, home):
    monkeypatch.setattr(
        "deepclock.timer.run_focus", lambda w, b: (12 * 60 + 30, False)
    )
    assert cli.main(["focus", "--work", "25"]) == 0
    assert "partial" in capsys.readouterr().out
    sessions = store.load_sessions(home)
    assert sessions[0]["partial"] is True


def test_focus_too_short_logs_nothing(monkeypatch, capsys, home):
    monkeypatch.setattr("deepclock.timer.run_focus", lambda w, b: (2, False))
    assert cli.main(["focus", "--work", "25"]) == 0
    assert "nothing logged" in capsys.readouterr().out.lower()
    assert store.load_sessions(home) == []


def test_focus_refuses_when_session_running(monkeypatch, capsys, home):
    cli.main(["start"])
    monkeypatch.setattr(
        "deepclock.timer.run_focus", lambda w, b: (25 * 60, True)
    )
    assert cli.main(["focus", "--work", "25"]) == 1
    assert "already running" in capsys.readouterr().err


def test_bad_flag_value_errors(capsys, home):
    assert cli.main(["start", "--minutes", "0"]) == 2
    assert cli.main(["start", "--tag", "two words"]) == 2


def test_no_args_prints_help(capsys):
    assert cli.main([]) == 0
    assert "focus-session tracker" in capsys.readouterr().out
