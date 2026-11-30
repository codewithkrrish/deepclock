"""Tests for export: CSV/JSON rendering and overwrite protection."""

import csv
import io
import json

import pytest

from deepclock import export
from deepclock.errors import ValidationError

SESSIONS = [
    {
        "id": "20261130-090000-ab12",
        "started_at": "2026-11-30T09:00:00+00:00",
        "ended_at": "2026-11-30T09:25:00+00:00",
        "tag": "coding",
        "note": "auth refactor",
        "partial": False,
    },
    {
        "id": "20261130-110000-cd34",
        "started_at": "2026-11-30T11:00:00+00:00",
        "ended_at": "2026-11-30T11:10:00+00:00",
        "tag": None,
        "note": None,
        "partial": True,
    },
]


def test_render_csv():
    text = export.render_csv(SESSIONS)
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 2
    assert rows[0]["tag"] == "coding"
    assert rows[0]["minutes"] == "25.0"
    assert rows[1]["partial"] == "True"
    assert rows[1]["tag"] == ""


def test_render_csv_empty():
    text = export.render_csv([])
    assert text.startswith("id,started_at")
    assert len(text.strip().splitlines()) == 1


def test_render_json():
    payload = json.loads(export.render_json(SESSIONS))
    assert len(payload) == 2
    assert payload[0]["minutes"] == 25.0
    assert payload[0]["tag"] == "coding"


def test_export_writes_file(tmp_path):
    out = tmp_path / "out.csv"
    export.export_to_file(SESSIONS, "csv", out)
    assert out.exists()
    assert "coding" in out.read_text(encoding="utf-8")


def test_export_refuses_overwrite_without_force(tmp_path):
    out = tmp_path / "out.csv"
    out.write_text("existing", encoding="utf-8")
    with pytest.raises(ValidationError):
        export.export_to_file(SESSIONS, "csv", out)


def test_export_force_overwrites(tmp_path):
    out = tmp_path / "out.csv"
    out.write_text("existing", encoding="utf-8")
    export.export_to_file(SESSIONS, "csv", out, force=True)
    assert "coding" in out.read_text(encoding="utf-8")


def test_export_bad_format(tmp_path):
    with pytest.raises(ValidationError):
        export.export_to_file(SESSIONS, "xml", tmp_path / "out.xml")
