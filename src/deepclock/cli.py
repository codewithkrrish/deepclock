"""Command-line interface for deepclock — thin by design.

argparse only parses flags and calls into sessions/stats/timer/export.
All the real logic lives in those modules, which is what makes them
testable without spawning a subprocess.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import __version__, export, sessions, stats, store, timer
from .errors import DeepClockError, ValidationError

MIN_LOG_SECONDS = 5  # shorter than this, a focus run was an accident


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _today() -> datetime:
    return datetime.now().astimezone()


def cmd_start(args: argparse.Namespace) -> int:
    session = sessions.start(
        tag=args.tag, planned_minutes=args.minutes, now=_now
    )
    started = sessions.local_time(session["started_at"])
    tag = f" [{session['tag']}]" if session["tag"] else ""
    planned = (
        f" — planned {session['planned_minutes']}m"
        if session["planned_minutes"]
        else ""
    )
    print(f"Focus started at {started:%H:%M}{tag}{planned}. Go.")
    return 0


def cmd_stop(args: argparse.Namespace) -> int:
    session, seconds = sessions.stop(note=args.note, now=_now)
    tag = f" [{session['tag']}]" if session["tag"] else ""
    print(f"Stopped.{tag} Logged {sessions.format_duration(seconds)} of focus.")
    if seconds < sessions.MIN_SANE_SECONDS:
        print(
            "That was under a minute — probably an accidental start. "
            "It's logged anyway; `deepclock cancel` next time discards it."
        )
    return 0


def cmd_cancel(_args: argparse.Namespace) -> int:
    sessions.cancel()
    print("Discarded the running session. Nothing logged.")
    return 0


def cmd_status(_args: argparse.Namespace) -> int:
    result = sessions.status(now=_now)
    if result is None:
        print("Nothing running. `deepclock start` when you're ready.")
        return 0
    session, elapsed = result
    tag = f" [{session['tag']}]" if session["tag"] else ""
    started = sessions.local_time(session["started_at"])
    line = f"Running since {started:%H:%M}{tag} — {sessions.format_duration(elapsed)} in."
    planned = session.get("planned_minutes")
    if planned:
        remaining = planned * 60 - elapsed
        if remaining > 0:
            line += f" {sessions.format_duration(remaining)} left of {planned}m."
        else:
            line += f" Past the planned {planned}m — still going."
    print(line)
    return 0


def cmd_focus(args: argparse.Namespace) -> int:
    config = store.load_config()
    work = args.work or config["default_work_minutes"]
    break_minutes = getattr(args, "break", None)
    rest = break_minutes if break_minutes is not None else config["default_break_minutes"]
    if work < 1:
        raise ValidationError("Work block must be at least 1 minute.")
    if rest < 0:
        raise ValidationError("Break can't be negative.")
    if store.load_active() is not None:
        raise DeepClockError(
            "A session is already running. Stop it first "
            "(`deepclock stop`) or discard it (`deepclock cancel`)."
        )
    tag = sessions._validate_tag(args.tag)  # reuse the same tag rules
    started = _now()
    active = {
        "id": sessions._new_id(started),
        "started_at": started.isoformat(),
        "ended_at": None,
        "tag": tag,
        "note": None,
        "planned_minutes": work,
        "partial": False,
    }
    store.save_active(active)
    worked, finished = timer.run_focus(work * 60, rest * 60)
    ended = started + timedelta(seconds=worked)
    if worked < MIN_LOG_SECONDS:
        store.clear_active()
        print("Barely started — nothing logged.")
        return 0
    active["ended_at"] = ended.isoformat()
    active["partial"] = not finished
    all_sessions = store.load_sessions()
    all_sessions.append(active)
    store.save_sessions(all_sessions)
    store.clear_active()
    tag_text = f" [{tag}]" if tag else ""
    partial = " (partial — stopped early)" if not finished else ""
    print(
        f"Logged {sessions.format_duration(worked)} of focus{tag_text}{partial}."
    )
    return 0


def cmd_today(_args: argparse.Namespace) -> int:
    config = store.load_config()
    all_sessions = store.load_sessions()
    now = _today()
    todays = sessions.sessions_on(all_sessions, now)
    total = sum(sessions.duration_seconds(s) for s in todays)
    goal_seconds = config["daily_goal_minutes"] * 60
    print(f"Today — {now:%A, %d %b %Y}")
    print(f"  Focused: {sessions.format_duration(total)} "
          f"across {len(todays)} session(s)")
    print(f"  Daily goal: {config['daily_goal_minutes']}m "
          f"({min(100, int(total / goal_seconds * 100)) if goal_seconds else 0}% done)")
    for session in sorted(todays, key=lambda s: s["started_at"]):
        start = sessions.local_time(session["started_at"])
        tag = f" [{session['tag']}]" if session["tag"] else ""
        note = f" — {session['note']}" if session.get("note") else ""
        print(f"  {start:%H:%M}  {sessions.format_duration(sessions.duration_seconds(session)):>6}{tag}{note}")
    if not todays:
        print("  No sessions yet. `deepclock start` to begin.")
    return 0


def cmd_stats(_args: argparse.Namespace) -> int:
    config = store.load_config()
    all_sessions = store.load_sessions()
    report = stats.summary(all_sessions, config["daily_goal_minutes"])
    total = report["total_sessions"]
    print(f"All time: {total} session{'s' if total != 1 else ''}, "
          f"{sessions.format_duration(report['total_seconds'])} focused")
    print(f"Today: {sessions.format_duration(report['today_seconds'])}  |  "
          f"This week: {sessions.format_duration(report['week_seconds'])}")
    print(f"Current streak: {report['current_streak']} day(s) "
          f"(goal: {report['goal_minutes']}m/day)  |  "
          f"Longest: {report['longest_streak']} day(s)")
    if report["best_day"]:
        day, seconds = report["best_day"]
        print(f"Best day: {day:%a %d %b %Y} — {sessions.format_duration(seconds)}")
    print()
    print("Last 7 days:")
    for line in stats.week_chart(report["totals"]):
        print(f"  {line}")
    breakdown = stats.tag_breakdown(all_sessions)
    if breakdown:
        print()
        print("By tag:")
        for tag, seconds, count in breakdown:
            print(f"  {tag:<16} {sessions.format_duration(seconds):>7}  "
                  f"({count} session{'s' if count != 1 else ''})")
    if not all_sessions:
        print("No sessions yet — your first `deepclock start` is the seed.")
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    all_sessions = store.load_sessions()
    entries = sessions.recent(all_sessions, limit=args.limit)
    if not entries:
        print("No sessions logged yet.")
        return 0
    for session in entries:
        start = sessions.local_time(session["started_at"])
        tag = f" [{session['tag']}]" if session["tag"] else ""
        note = f" — {session['note']}" if session.get("note") else ""
        partial = " (partial)" if session.get("partial") else ""
        print(
            f"{start:%Y-%m-%d %H:%M}  "
            f"{sessions.format_duration(sessions.duration_seconds(session)):>6}"
            f"{tag}{partial}{note}"
        )
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    all_sessions = store.load_sessions()
    output = Path(args.output)
    export.export_to_file(all_sessions, args.format, output, force=args.force)
    print(f"Exported {len(all_sessions)} session(s) to {output}")
    return 0


def cmd_clear(args: argparse.Namespace) -> int:
    directory = store.data_dir()
    files = [name for name in
             (store.SESSIONS_FILE, store.ACTIVE_FILE, store.CONFIG_FILE)
             if (directory / name).exists()]
    if not files:
        print("Nothing to clear — no deepclock data found.")
        return 0
    if args.dry_run:
        print("Would delete (dry run, nothing removed):")
        for name in files:
            print(f"  {directory / name}")
        return 0
    if not args.force:
        raise ValidationError(
            "Clearing deletes all your sessions. Re-run with --force, "
            "or --dry-run to see what would go."
        )
    removed = store.wipe_all(directory)
    print(f"Cleared: {', '.join(removed)}")
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    config = store.load_config()
    if args.action == "show" or args.action is None:
        for key, value in config.items():
            print(f"{key} = {value}")
        print(f"data directory: {store.data_dir()}")
        return 0
    if args.action == "set":
        if args.key not in store.DEFAULT_CONFIG:
            raise ValidationError(
                f"Unknown setting '{args.key}'. Settings: "
                f"{', '.join(store.DEFAULT_CONFIG)}"
            )
        try:
            value = int(args.value)
        except ValueError:
            raise ValidationError(
                f"'{args.value}' isn't a number — {args.key} takes minutes."
            ) from None
        if value < 1:
            raise ValidationError(f"{args.key} must be at least 1.")
        config[args.key] = value
        store.save_config(config)
        print(f"{args.key} = {value}")
        return 0
    raise ValidationError(f"Unknown config action '{args.action}'.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deepclock",
        description="A terminal focus-session tracker. Start a session, "
                    "do the work, stop it — deepclock keeps the log and "
                    "counts your streaks.",
    )
    parser.add_argument("--version", action="version",
                        version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("start", help="Start a focus session.")
    p.add_argument("--tag", help="One-word label, e.g. coding.")
    p.add_argument("--minutes", type=int,
                   help="Planned length in minutes (optional).")
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("stop", help="Stop the running session and log it.")
    p.add_argument("--note", help="A short note about what you did.")
    p.set_defaults(func=cmd_stop)

    p = sub.add_parser("cancel", help="Discard the running session.")
    p.set_defaults(func=cmd_cancel)

    p = sub.add_parser("status", help="Show the running session.")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("focus", help="Run a foreground focus timer.")
    p.add_argument("--work", type=int,
                   help="Work block in minutes (default: from config).")
    p.add_argument("--break", dest="break_", type=int,
                   help="Break in minutes after the work block (default: from config).")
    p.add_argument("--tag", help="One-word label, e.g. coding.")
    p.set_defaults(func=cmd_focus)

    p = sub.add_parser("today", help="Show today's sessions and goal progress.")
    p.set_defaults(func=cmd_today)

    p = sub.add_parser("stats", help="Totals, streaks, and the weekly chart.")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("log", help="List recent sessions.")
    p.add_argument("--limit", type=int, default=10,
                   help="How many to show (default 10).")
    p.set_defaults(func=cmd_log)

    p = sub.add_parser("export", help="Export sessions to CSV or JSON.")
    p.add_argument("--format", choices=["csv", "json"], default="csv")
    p.add_argument("--output", required=True, help="File to write.")
    p.add_argument("--force", action="store_true",
                   help="Overwrite the output file if it exists.")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("clear", help="Delete all deepclock data.")
    p.add_argument("--force", action="store_true",
                   help="Actually delete (required).")
    p.add_argument("--dry-run", action="store_true",
                   help="Show what would be deleted, delete nothing.")
    p.set_defaults(func=cmd_clear)

    p = sub.add_parser("config", help="View or change settings.")
    p.add_argument("action", nargs="?", default="show",
                   choices=["show", "set"])
    p.add_argument("key", nargs="?")
    p.add_argument("value", nargs="?")
    p.set_defaults(func=cmd_config)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "func"):
        parser.print_help()
        return 0
    # `focus --break` needs its dest renamed back: argparse stores it as
    # `break_` because `break` is a keyword.
    if getattr(args, "command", None) == "focus":
        setattr(args, "break", getattr(args, "break_", None))
    try:
        return args.func(args)
    except DeepClockError as exc:
        print(f"deepclock: {exc}", file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
