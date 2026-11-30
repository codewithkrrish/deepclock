"""Storage for deepclock: sessions, the active session, and config.

Everything lives under one directory (``~/.deepclock`` by default,
``$DEEPCLOCK_HOME`` when set — handy for tests and for people who keep
their dotfiles in sync). Files are plain JSON so the data is never
locked inside the tool: you can read it, back it up, or fix it by hand.

Writes are atomic: write to a temp file in the same directory, then
rename over the real file. A crash mid-write can leave a stale temp
file behind, never a half-written log.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .errors import StoreError

SESSIONS_FILE = "sessions.json"
ACTIVE_FILE = "active.json"
CONFIG_FILE = "config.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "daily_goal_minutes": 60,
    "default_work_minutes": 25,
    "default_break_minutes": 5,
}


def data_dir() -> Path:
    """Where deepclock keeps its files."""
    override = os.environ.get("DEEPCLOCK_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".deepclock"


def ensure_data_dir(path: Path | None = None) -> Path:
    """Create the data directory if needed and return it."""
    directory = path or data_dir()
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StoreError(
            f"Couldn't create the data directory {directory}: {exc.strerror or exc}"
        ) from exc
    return directory


def _read_json(path: Path, what: str) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StoreError(
            f"Your {what} file looks corrupt ({path}): {exc.msg} at line "
            f"{exc.lineno}. Rename it aside and deepclock will start fresh — "
            f"or fix the JSON by hand, your sessions are plain text."
        ) from exc
    except OSError as exc:
        raise StoreError(
            f"Couldn't read {what} ({path}): {exc.strerror or exc}"
        ) from exc


def _write_json_atomic(path: Path, payload: Any) -> None:
    """Write JSON via temp file + rename so a crash can't corrupt data."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile(
            "w", dir=path.parent, prefix=path.name + ".", suffix=".tmp",
            encoding="utf-8", delete=False,
        ) as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            tmp_path = Path(handle.name)
        os.replace(tmp_path, path)
    except OSError as exc:
        raise StoreError(
            f"Couldn't save {path.name}: {exc.strerror or exc}"
        ) from exc


def load_sessions(directory: Path | None = None) -> list[dict[str, Any]]:
    """All finished sessions, oldest first. Missing file means none yet."""
    directory = ensure_data_dir(directory)
    data = _read_json(directory / SESSIONS_FILE, "sessions")
    if data is None:
        return []
    if not isinstance(data, list):
        raise StoreError(
            f"Your sessions file ({directory / SESSIONS_FILE}) should hold a "
            "list of sessions — it holds something else. Rename it aside and "
            "deepclock will start fresh."
        )
    return data


def save_sessions(
    sessions: list[dict[str, Any]], directory: Path | None = None
) -> None:
    directory = ensure_data_dir(directory)
    _write_json_atomic(directory / SESSIONS_FILE, sessions)


def load_active(directory: Path | None = None) -> dict[str, Any] | None:
    directory = ensure_data_dir(directory)
    data = _read_json(directory / ACTIVE_FILE, "active session")
    if data is None:
        return None
    if not isinstance(data, dict):
        raise StoreError(
            f"Your active-session file ({directory / ACTIVE_FILE}) is not a "
            "session. Delete it and deepclock will start fresh."
        )
    return data


def save_active(session: dict[str, Any], directory: Path | None = None) -> None:
    directory = ensure_data_dir(directory)
    _write_json_atomic(directory / ACTIVE_FILE, session)


def clear_active(directory: Path | None = None) -> None:
    directory = ensure_data_dir(directory)
    try:
        (directory / ACTIVE_FILE).unlink(missing_ok=True)
    except OSError as exc:
        raise StoreError(
            f"Couldn't clear the active session: {exc.strerror or exc}"
        ) from exc


def load_config(directory: Path | None = None) -> dict[str, Any]:
    """Config with defaults filled in for any missing keys."""
    directory = ensure_data_dir(directory)
    data = _read_json(directory / CONFIG_FILE, "config")
    if data is None:
        return dict(DEFAULT_CONFIG)
    if not isinstance(data, dict):
        raise StoreError(
            f"Your config file ({directory / CONFIG_FILE}) should hold an "
            "object of settings. Rename it aside and deepclock will use "
            "the defaults."
        )
    merged = dict(DEFAULT_CONFIG)
    merged.update({k: v for k, v in data.items() if k in DEFAULT_CONFIG})
    return merged


def save_config(config: dict[str, Any], directory: Path | None = None) -> None:
    directory = ensure_data_dir(directory)
    _write_json_atomic(directory / CONFIG_FILE, config)


def wipe_all(directory: Path | None = None) -> list[str]:
    """Delete every deepclock data file. Returns the names removed."""
    directory = ensure_data_dir(directory)
    removed = []
    for name in (SESSIONS_FILE, ACTIVE_FILE, CONFIG_FILE):
        path = directory / name
        if path.exists():
            try:
                path.unlink()
            except OSError as exc:
                raise StoreError(
                    f"Couldn't delete {name}: {exc.strerror or exc}"
                ) from exc
            removed.append(name)
    return removed
