# deepclock

A terminal focus-session tracker. Start a session, do the work, stop it — deepclock keeps the log, counts your streaks, and tells you honestly how much focused time you actually put in.

I kept starting "deep work" sessions in my head and having no idea, at the end of the day, whether I'd done 20 minutes or 3 hours. The apps I tried all wanted an account, a subscription, or a dashboard I had to open. I just wanted a command I could type and forget about until I was done. So I built this.

No account. No sync. No cloud. Your data is a JSON file under `~/.deepclock` — you can read it, back it up, or fix it by hand.

## Install

```bash
pip install git+https://github.com/codewithkrrish/deepclock.git
```

Requires Python 3.9+ and nothing else — zero dependencies.

## Usage

```bash
deepclock start --tag coding --minutes 25   # start a session
deepclock status                            # how long have I been going?
deepclock stop --note "finished the auth refactor"
deepclock today                             # today's sessions + goal progress
deepclock stats                             # totals, streaks, weekly chart
deepclock log                               # recent sessions
```

Or run a foreground timer that logs itself when the block ends:

```bash
deepclock focus --work 25 --break 5         # Pomodoro-style, Ctrl-C stops early
```

Stopping early still logs the time you did — a partial session counts, it just says so. Quitting a 25-minute block at 12 minutes isn't a failure, it's 12 minutes of focus.

### Example

```
$ deepclock start --tag coding --minutes 25
Focus started at 09:19 [coding] — planned 25m. Go.

$ deepclock status
Running since 09:19 [coding] — 0:02 in. 24:58 left of 25m.

$ deepclock stop --note "smoke test"
Stopped. [coding] Logged 0:02 of focus.

$ deepclock stats
All time: 1 session, 0:02 focused
Today: 0:02  |  This week: 0:02
Current streak: 0 day(s) (goal: 60m/day)  |  Longest: 0 day(s)
Best day: Mon 30 Nov 2026 — 0:02

Last 7 days:
    Tue  -                           0m
    Wed  -                           0m
    Thu  -                           0m
    Fri  -                           0m
    Sat  -                           0m
    Sun  -                           0m
  today  -                           0m

By tag:
  coding              0:02  (1 session)
```

### Streaks

A day counts toward your streak when your focused time meets the daily goal (default 60 minutes). If today isn't a goal day yet, the streak is allowed to start from yesterday — you haven't failed today, you just haven't finished it.

### Export and cleanup

```bash
deepclock export --format csv --output sessions.csv
deepclock export --format json --output sessions.json --force
deepclock clear --dry-run    # see what would be deleted
deepclock clear --force      # actually delete all data
```

Exports never overwrite an existing file unless you pass `--force`, and every write is atomic (temp file + rename), so a crash can't corrupt your log.

### Settings

```bash
deepclock config                                  # show current settings
deepclock config set daily_goal_minutes 90        # streak goal, in minutes
deepclock config set default_work_minutes 50      # default focus block
deepclock config set default_break_minutes 10     # default break
```

Data lives in `~/.deepclock` by default; set `DEEPCLOCK_HOME` to move it somewhere else.

## How it works

| Command | What it does |
| --- | --- |
| `start [--tag T] [--minutes N]` | Begin a session, optionally tagged and with a planned length |
| `stop [--note "..."]` | End the running session and log it |
| `cancel` | Discard the running session without logging it |
| `status` | Show the running session and elapsed time |
| `focus [--work N] [--break N] [--tag T]` | Foreground countdown timer, logs itself |
| `today` | Today's sessions and progress toward the daily goal |
| `stats` | Totals, streaks, best day, weekly chart, breakdown by tag |
| `log [--limit N]` | Recent sessions, newest first |
| `export --format csv\|json --output FILE [--force]` | Dump your sessions to a file |
| `clear [--dry-run] [--force]` | Delete all deepclock data |
| `config [show\|set KEY VALUE]` | View or change settings |

## Project structure

```
deepclock/
├── src/deepclock/
│   ├── __init__.py      # version
│   ├── __main__.py      # `python -m deepclock`
│   ├── cli.py           # argparse only — thin layer over the modules
│   ├── sessions.py      # start/stop/cancel, durations, tags
│   ├── stats.py         # totals, streaks, best day, weekly chart
│   ├── store.py         # JSON files, atomic writes, config
│   ├── timer.py         # foreground countdown
│   ├── export.py        # CSV/JSON export
│   └── errors.py        # specific errors with human messages
├── tests/
│   ├── test_sessions.py
│   ├── test_stats.py
│   ├── test_store.py
│   ├── test_export.py
│   ├── test_timer.py
│   └── test_cli.py
└── pyproject.toml
```

## Development

```bash
git clone https://github.com/codewithkrrish/deepclock.git
cd deepclock
pip install -e .[dev]   # or: pip install -e . && pip install pytest
pytest                   # 63 tests
```

The code is split so the logic is testable without the CLI: every function that touches time takes a `now` callable, and the timer takes injectable `sleep`/`out` functions. That's why the tests can run a "25-minute" timer in milliseconds.

## Limitations

- **One machine, one log.** There's no sync — if you focus on two computers, you have two logs. `export` + a file sync tool is the honest workaround for now.
- **It trusts you.** deepclock logs what you tell it; it can't tell whether you were actually working or staring at the wall. The stats are only as honest as the person typing `start`.
- **No notifications.** When a `focus` block ends, the terminal says so — but if you've switched windows, nothing pings you. A desktop notification is on my list.
- **Local days only.** Streaks use your machine's local timezone. Travel across timezones mid-streak and the day boundaries move with the clock.

## License

MIT — see [LICENSE](LICENSE).

## Author

Krrish — [github.com/codewithkrrish](https://github.com/codewithkrrish)
