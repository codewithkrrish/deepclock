"""Tests for the store: round-trips, corrupt files, config, wipe."""

import json

import pytest

from deepclock import store
from deepclock.errors import StoreError


def test_save_load_round_trip(tmp_path):
    data = [{"id": "a", "tag": "coding"}, {"id": "b", "tag": None}]
    store.save_sessions(data, tmp_path)
    assert store.load_sessions(tmp_path) == data


def test_load_missing_sessions_is_empty(tmp_path):
    assert store.load_sessions(tmp_path) == []


def test_corrupt_sessions_file_errors(tmp_path):
    (tmp_path / store.SESSIONS_FILE).write_text("{not json", encoding="utf-8")
    with pytest.raises(StoreError) as exc:
        store.load_sessions(tmp_path)
    assert "corrupt" in str(exc.value)


def test_non_list_sessions_file_errors(tmp_path):
    (tmp_path / store.SESSIONS_FILE).write_text('{"a": 1}', encoding="utf-8")
    with pytest.raises(StoreError):
        store.load_sessions(tmp_path)


def test_active_round_trip(tmp_path):
    assert store.load_active(tmp_path) is None
    store.save_active({"id": "x"}, tmp_path)
    assert store.load_active(tmp_path) == {"id": "x"}
    store.clear_active(tmp_path)
    assert store.load_active(tmp_path) is None


def test_config_defaults(tmp_path):
    assert store.load_config(tmp_path) == store.DEFAULT_CONFIG


def test_config_merges_partial_file(tmp_path):
    (tmp_path / store.CONFIG_FILE).write_text(
        json.dumps({"daily_goal_minutes": 90}), encoding="utf-8"
    )
    config = store.load_config(tmp_path)
    assert config["daily_goal_minutes"] == 90
    assert config["default_work_minutes"] == store.DEFAULT_CONFIG["default_work_minutes"]


def test_config_ignores_unknown_keys(tmp_path):
    (tmp_path / store.CONFIG_FILE).write_text(
        json.dumps({"nonsense": 1}), encoding="utf-8"
    )
    assert "nonsense" not in store.load_config(tmp_path)


def test_config_round_trip(tmp_path):
    config = dict(store.DEFAULT_CONFIG, daily_goal_minutes=120)
    store.save_config(config, tmp_path)
    assert store.load_config(tmp_path)["daily_goal_minutes"] == 120


def test_wipe_all(tmp_path):
    store.save_sessions([{"id": "a"}], tmp_path)
    store.save_active({"id": "b"}, tmp_path)
    store.save_config(dict(store.DEFAULT_CONFIG), tmp_path)
    removed = store.wipe_all(tmp_path)
    assert sorted(removed) == sorted(
        [store.SESSIONS_FILE, store.ACTIVE_FILE, store.CONFIG_FILE]
    )
    assert store.load_sessions(tmp_path) == []
    assert store.load_active(tmp_path) is None


def test_wipe_all_when_empty(tmp_path):
    assert store.wipe_all(tmp_path) == []
