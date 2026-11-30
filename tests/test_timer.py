"""Tests for the foreground timer, using a fake sleep."""

from deepclock import timer


def _fake_sleep_factory(interrupt_after=None):
    """A sleep that counts calls and optionally raises KeyboardInterrupt."""
    calls = {"n": 0}

    def sleep(seconds):
        calls["n"] += 1
        if interrupt_after is not None and calls["n"] > interrupt_after:
            raise KeyboardInterrupt

    return sleep, calls


def test_full_work_block_finishes():
    lines = []
    worked, finished = timer.run_focus(
        5, 0, sleep=lambda s: None, out=lines.append
    )
    assert finished is True
    assert worked == 5
    assert any("00:00" in line for line in lines)


def test_interrupt_logs_elapsed():
    sleep, _ = _fake_sleep_factory(interrupt_after=3)
    worked, finished = timer.run_focus(
        60, 0, sleep=sleep, out=lambda s: None
    )
    assert finished is False
    assert worked == 3  # three ticks elapsed before the interrupt


def test_break_runs_after_finished_work():
    labels = []
    sleep, _ = _fake_sleep_factory()
    worked, finished = timer.run_focus(
        2, 2, sleep=sleep, out=lambda s: labels.append(s)
    )
    assert finished is True
    assert worked == 2
    joined = "".join(labels)
    assert "Break" in joined


def test_no_break_when_interrupted():
    labels = []
    sleep, _ = _fake_sleep_factory(interrupt_after=1)
    worked, finished = timer.run_focus(
        60, 60, sleep=sleep, out=lambda s: labels.append(s)
    )
    assert finished is False
    assert "Break" not in "".join(labels)
