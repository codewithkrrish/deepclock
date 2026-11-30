"""Export finished sessions to CSV or JSON (`deepclock export`).

Exports never overwrite an existing file unless you pass --force, and
they're written atomically (temp file + rename), same as the store.
"""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
from pathlib import Path

from .errors import ValidationError
from .sessions import duration_seconds

CSV_COLUMNS = ["id", "started_at", "ended_at", "minutes", "tag", "note", "partial"]


def _rows(sessions: list[dict]) -> list[dict]:
    rows = []
    for session in sessions:
        rows.append(
            {
                "id": session.get("id", ""),
                "started_at": session.get("started_at", ""),
                "ended_at": session.get("ended_at", ""),
                "minutes": round(duration_seconds(session) / 60, 1),
                "tag": session.get("tag") or "",
                "note": session.get("note") or "",
                "partial": bool(session.get("partial")),
            }
        )
    return rows


def render_csv(sessions: list[dict]) -> str:
    """Sessions as CSV text (header + one row each)."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    writer.writerows(_rows(sessions))
    return buffer.getvalue()


def render_json(sessions: list[dict]) -> str:
    """Sessions as indented JSON, with a computed minutes field."""
    payload = []
    for session, row in zip(sessions, _rows(sessions)):
        entry = dict(session)
        entry["minutes"] = row["minutes"]
        payload.append(entry)
    return json.dumps(payload, indent=2) + "\n"


def export_to_file(
    sessions: list[dict],
    fmt: str,
    output: Path,
    force: bool = False,
) -> Path:
    """Render sessions in `fmt` and write to `output` (atomic)."""
    if fmt == "csv":
        text = render_csv(sessions)
    elif fmt == "json":
        text = render_json(sessions)
    else:
        raise ValidationError(f"Unknown export format '{fmt}' — use csv or json.")
    if output.exists() and not force:
        raise ValidationError(
            f"{output} already exists. Pass --force to overwrite it, or pick "
            "a different --output path."
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", dir=output.parent, prefix=output.name + ".", suffix=".tmp",
        encoding="utf-8", delete=False,
    ) as handle:
        handle.write(text)
        tmp_path = Path(handle.name)
    os.replace(tmp_path, output)
    return output
