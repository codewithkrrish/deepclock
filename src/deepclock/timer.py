"""The foreground focus timer (`deepclock focus`).

Runs a countdown in the terminal: work block, then an optional break
block. The work block is logged as a session when it finishes. If you
hit Ctrl-C mid-work, the elapsed time is still logged as a partial
session — stopping early is still focused time, and pretending it
didn't happen would make the stats lie.

The sleep and print functions are injectable so tests can run a
"25-minute" timer in milliseconds without waiting.
"""

from __future__ import annotations

import sys
import time
from typing import Callable

# How often the countdown line refreshes.
TICK_SECONDS = 1


def _countdown(
    total_seconds: int,
    label: str,
    sleep: Callable[[float], None],
    out: Callable[[str], None],
) -> tuple[bool, int]:
    """Count down, redrawing one line.

    Returns (finished, elapsed_seconds). ``finished`` is False when the
    user hit Ctrl-C; elapsed is then the time actually spent.
    """
    elapsed = 0
    remaining = total_seconds
    try:
        while remaining > 0:
            minutes, seconds = divmod(remaining, 60)
            out(f"\r{label}  {minutes:02d}:{seconds:02d}  (Ctrl-C to stop early)")
            sleep(TICK_SECONDS)
            elapsed += TICK_SECONDS
            remaining -= TICK_SECONDS
        out(f"\r{label}  00:00\n")
        return True, elapsed
    except KeyboardInterrupt:
        out("\n")
        return False, elapsed


def run_focus(
    work_seconds: int,
    break_seconds: int = 0,
    sleep: Callable[[float], None] = time.sleep,
    out: Callable[[str], None] | None = None,
) -> tuple[int, bool]:
    """Run work block then break block.

    Returns (worked_seconds, work_finished). ``worked_seconds`` is the
    full work block when it completes, or the elapsed time when the
    user stopped early. Break time is never counted as work.
    """
    printer = out or (lambda text: (sys.stdout.write(text), sys.stdout.flush()))
    finished, worked = _countdown(work_seconds, "Focus", sleep, printer)
    if finished and break_seconds > 0:
        printer("Work block done. Take a break — I'll keep time.\n")
        _countdown(break_seconds, "Break", sleep, printer)
        printer("Break over. Back to it when you're ready.\n")
    return worked, finished
