"""
tests/test_config.py
Unit tests for file_reorganizer.utils.config. Changed in 4.1.0: W2-2 preferences.

``suite_config.load_value`` / ``suite_config.save_value`` are mocked so that
tests never touch the real ``audio_suite_config.json`` on disk.  The one-time
legacy-migration path is exercised against real temp files.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from audio_suite_shared import suite_config
from file_reorganizer.core.defaults import DEFAULT_SPECIFIC, DEFAULT_VARIOUS
from file_reorganizer.utils import config
from file_reorganizer.utils.config import load_settings, save_settings

_DEST = "file_reorganizer_dest_dir"
_ACTION = "file_reorganizer_action"
_SPECIFIC = "file_reorganizer_specific_pattern"
_VARIOUS = "file_reorganizer_various_pattern"


class FakeStore:
    """In-memory stand-in for suite_config load/save."""

    def __init__(self) -> None:
        self.data: dict[str, object] = {}

    def load(self, key: str, default: object = None, *, legacy_key: str = "") -> object:
        if key in self.data:
            return self.data[key]
        cards = self.data.get("card_settings")
        if isinstance(cards, dict) and (legacy_key or key) in cards:
            return cards[legacy_key or key]
        return default

    def save(self, key: str, value: object) -> None:
        self.data[key] = value


# ---------------------------------------------------------------------------
# load_settings / save_settings
# ---------------------------------------------------------------------------


class TestLoadSettings:
    def test_returns_saved_values(self) -> None:
        store = FakeStore()
        store.data = {
            _DEST: "/music/out",
            _ACTION: "move",
            _SPECIFIC: "sp",
            _VARIOUS: "va",
        }
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            result = load_settings()
        assert result == {
            "dest_dir": "/music/out",
            "action": "move",
            "specific_pattern": "sp",
            "various_pattern": "va",
        }

    def test_defaults_when_nothing_saved(self) -> None:
        store = FakeStore()
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            result = load_settings()
        assert result == {
            "dest_dir": "",
            "action": "copy",
            "specific_pattern": DEFAULT_SPECIFIC,
            "various_pattern": DEFAULT_VARIOUS,
        }

    def test_non_string_values_fall_back_to_defaults(self) -> None:
        store = FakeStore()
        store.data = {
            _DEST: 123,
            _ACTION: None,
            _SPECIFIC: ["not", "a", "string"],
            _VARIOUS: b"bytes",
        }
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            result = load_settings()
        assert result == {
            "dest_dir": "",
            "action": "copy",
            "specific_pattern": DEFAULT_SPECIFIC,
            "various_pattern": DEFAULT_VARIOUS,
        }


class TestSaveSettings:
    def test_writes_all_keys(self) -> None:
        store = FakeStore()
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            save_settings(
                dest_dir="/out",
                action="move",
                specific_pattern="sp",
                various_pattern="va",
            )
        assert store.data[_DEST] == "/out"
        assert store.data[_ACTION] == "move"
        assert store.data[_SPECIFIC] == "sp"
        assert store.data[_VARIOUS] == "va"

    def test_does_not_persist_source_dir(self) -> None:
        store = FakeStore()
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            save_settings(dest_dir="/out", action="copy")
        assert set(store.data) == {_DEST, _ACTION, _SPECIFIC, _VARIOUS}
        assert "source_dir" not in store.data


# ---------------------------------------------------------------------------
# Legacy migration
# ---------------------------------------------------------------------------


def _write_legacy(tmp_path: Path, payload: dict | None = None) -> Path:
    legacy = tmp_path / "reorganizer_config.json"
    legacy.write_text(json.dumps(payload or {}), encoding="utf-8")
    return legacy


class TestMigrateLegacy:
    def test_no_legacy_file_is_noop(self, tmp_path: Path) -> None:
        store = FakeStore()
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            result = load_settings(str(tmp_path / "missing_config.json"))
        assert store.data == {}
        assert result["action"] == "copy"

    def test_legacy_values_migrated_into_shared(self, tmp_path: Path) -> None:
        legacy = _write_legacy(
            tmp_path,
            {
                "dest_dir": "/legacy/out",
                "action": "move",
                "specific_pattern": "legacy_sp",
                "various_pattern": "legacy_va",
            },
        )
        store = FakeStore()
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            result = load_settings(str(legacy))
        assert store.data == {
            _DEST: "/legacy/out",
            _ACTION: "move",
            _SPECIFIC: "legacy_sp",
            _VARIOUS: "legacy_va",
        }
        assert not legacy.exists()
        assert result["dest_dir"] == "/legacy/out"

    def test_existing_shared_value_wins_over_legacy(self, tmp_path: Path) -> None:
        legacy = _write_legacy(tmp_path, {"action": "move"})
        store = FakeStore()
        store.data[_ACTION] = "copy"  # already persisted in shared config
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            result = load_settings(str(legacy))
        assert store.data[_ACTION] == "copy"
        assert result["action"] == "copy"

    def test_corrupt_legacy_file_left_untouched(self, tmp_path: Path) -> None:
        legacy = tmp_path / "reorganizer_config.json"
        legacy.write_text("{ not valid json ", encoding="utf-8")
        store = FakeStore()
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            result = load_settings(str(legacy))
        assert store.data == {}
        assert legacy.exists()
        assert result["action"] == "copy"

    def test_non_object_legacy_file_ignored(self, tmp_path: Path) -> None:
        legacy = _write_legacy(tmp_path)
        legacy.write_text(json.dumps(["not", "a", "mapping"]), encoding="utf-8")
        store = FakeStore()
        with (
            patch.object(
                suite_config, "load_shared_preference", side_effect=store.load
            ),
            patch.object(suite_config, "save_value", side_effect=store.save),
        ):
            result = load_settings(str(legacy))
        assert store.data == {}
        assert legacy.exists()
        assert result["action"] == "copy"


# ---------------------------------------------------------------------------
# W2-2: per-setting shared preferences, defaults and legacy card fallback
# ---------------------------------------------------------------------------


class TestPerSettingPreferences:
    """The window and card save each setting through the shared key."""

    def test_defaults_when_nothing_saved(self, tmp_path: Path) -> None:
        config_file = tmp_path / "audio_suite_config.json"
        with (
            patch.object(suite_config, "CONFIG_PATH", config_file),
            patch.object(
                suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
            ),
        ):
            suite_config._invalidate_cache()
            try:
                assert config.load_dest_dir() == ""
                assert config.load_action() == "copy"
                assert config.load_specific_pattern() == DEFAULT_SPECIFIC
                assert config.load_various_pattern() == DEFAULT_VARIOUS
            finally:
                suite_config._invalidate_cache()

    def test_all_four_preferences_round_trip(self, tmp_path: Path) -> None:
        import json

        config_file = tmp_path / "audio_suite_config.json"
        with (
            patch.object(suite_config, "CONFIG_PATH", config_file),
            patch.object(
                suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
            ),
        ):
            suite_config._invalidate_cache()
            try:
                config.save_dest_dir("D:/Out")
                config.save_action("move")
                config.save_specific_pattern("A/%album%\nB/%artist%")
                config.save_various_pattern("Various/%album%")
                assert config.load_dest_dir() == "D:/Out"
                assert config.load_action() == "move"
                assert config.load_specific_pattern() == "A/%album%\nB/%artist%"
                assert config.load_various_pattern() == "Various/%album%"
                data = json.loads(config_file.read_text(encoding="utf-8"))
                assert data[_DEST] == "D:/Out"
                assert data[_ACTION] == "move"
                assert data[_SPECIFIC] == "A/%album%\nB/%artist%"
                assert data[_VARIOUS] == "Various/%album%"
            finally:
                suite_config._invalidate_cache()

    def test_unusable_stored_values_fall_back_to_defaults(self, tmp_path: Path) -> None:
        import json

        config_file = tmp_path / "audio_suite_config.json"
        config_file.write_text(
            json.dumps(
                {
                    _DEST: 123,
                    _ACTION: "delete",
                    _SPECIFIC: ["not", "text"],
                    _VARIOUS: None,
                }
            ),
            encoding="utf-8",
        )
        with (
            patch.object(suite_config, "CONFIG_PATH", config_file),
            patch.object(
                suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
            ),
        ):
            suite_config._invalidate_cache()
            try:
                assert config.load_dest_dir() == ""
                assert config.load_action() == "copy"
                assert config.load_specific_pattern() == DEFAULT_SPECIFIC
                assert config.load_various_pattern() == DEFAULT_VARIOUS
            finally:
                suite_config._invalidate_cache()

    def test_old_nested_card_values_are_read_until_saved(self, tmp_path: Path) -> None:
        import json

        config_file = tmp_path / "audio_suite_config.json"
        config_file.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "file_reorg_output_dir": "D:/Old",
                        "file_reorg_action": "move",
                        "file_reorg_specific_pattern": "old sp",
                        "file_reorg_various_pattern": "old va",
                    }
                }
            ),
            encoding="utf-8",
        )
        with (
            patch.object(suite_config, "CONFIG_PATH", config_file),
            patch.object(
                suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
            ),
        ):
            suite_config._invalidate_cache()
            try:
                assert config.load_dest_dir() == "D:/Old"
                assert config.load_action() == "move"
                assert config.load_specific_pattern() == "old sp"
                assert config.load_various_pattern() == "old va"
                data = json.loads(config_file.read_text(encoding="utf-8"))
                assert _DEST not in data
                config.save_dest_dir("D:/New")
                data = json.loads(config_file.read_text(encoding="utf-8"))
                assert data[_DEST] == "D:/New"
            finally:
                suite_config._invalidate_cache()
