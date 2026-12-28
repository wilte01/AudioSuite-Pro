"""Saved Channel Tools preferences: defaults, round trips and migration.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md CT-1, CT-5).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from channel_tools.utils import config


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the shared config at a temp file for every test."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestDefaults:
    """A fresh profile reads the product defaults."""

    def test_every_preference_starts_at_its_default(self) -> None:
        assert config.load_operation() == "mono_mean"
        assert config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        assert config.load_width() == "100"
        assert config.load_source_channel() == "left"
        assert config.load_invert_target() == "both"


class TestRoundTrip:
    """Each preference saves under its shared key and reads back."""

    def test_operation_round_trip(self, isolated_config: Path) -> None:
        config.save_operation("dual_mono")
        assert config.load_operation() == "dual_mono"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["channel_tools_operation"] == "dual_mono"

    def test_scope_round_trip(self, isolated_config: Path) -> None:
        config.save_recursive(True)
        assert config.load_recursive() is True
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["channel_tools_recursive"] is True

    def test_width_round_trip_as_text(self, isolated_config: Path) -> None:
        config.save_width("150")
        assert config.load_width() == "150"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["channel_tools_width"] == "150"

    def test_source_channel_round_trip(self, isolated_config: Path) -> None:
        config.save_source_channel("right")
        assert config.load_source_channel() == "right"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["channel_tools_source_channel"] == "right"

    def test_invert_target_round_trip(self, isolated_config: Path) -> None:
        config.save_invert_target("left")
        assert config.load_invert_target() == "left"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["channel_tools_invert"] == "left"

    def test_the_five_keys_coexist(self, isolated_config: Path) -> None:
        config.save_operation("width")
        config.save_recursive(True)
        config.save_width("200")
        config.save_source_channel("right")
        config.save_invert_target("right")
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["channel_tools_operation"] == "width"
        assert data["channel_tools_recursive"] is True
        assert data["channel_tools_width"] == "200"
        assert data["channel_tools_source_channel"] == "right"
        assert data["channel_tools_invert"] == "right"


class TestInvalidStoredValues:
    """A value this build cannot use falls back to the default."""

    def test_unknown_ids_fall_back(self, isolated_config: Path) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "channel_tools_operation": "bogus",
                    "channel_tools_source_channel": "middle",
                    "channel_tools_invert": "neither",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert config.load_operation() == "mono_mean"
        assert config.load_source_channel() == "left"
        assert config.load_invert_target() == "both"

    @pytest.mark.parametrize("stored", ["wide", "401", "-1", "", 500, None])
    def test_a_bad_width_falls_back(
        self, isolated_config: Path, stored: object
    ) -> None:
        isolated_config.write_text(
            json.dumps({"channel_tools_width": stored}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        assert config.load_width() == "100"


class TestMigrationFromCardSettings:
    """The old nested card copy is read until the shared keys are saved."""

    def test_old_card_values_seed_the_shared_keys(self, isolated_config: Path) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "channel_tools_operation": "width",
                        "channel_tools_recursive": True,
                        "channel_tools_width": "150",
                        "channel_tools_source_channel": "right",
                        "channel_tools_invert": "left",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert config.load_operation() == "width"
        assert config.load_recursive() is True
        assert config.load_width() == "150"
        assert config.load_source_channel() == "right"
        assert config.load_invert_target() == "left"

        # A read does not rewrite the file; the first save lands the key.
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert "channel_tools_width" not in data
        config.save_width("200")
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["channel_tools_width"] == "200"

    def test_a_shared_key_wins_over_the_old_card_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "channel_tools_operation": "dual_mono",
                    "card_settings": {"channel_tools_operation": "width"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert config.load_operation() == "dual_mono"


class TestWidthCanonicalText:
    """Audit: legacy decimal width text loads as whole-step canonical text."""

    def test_decimal_width_loads_whole(self, isolated_config: Path) -> None:
        isolated_config.write_text(
            json.dumps({"channel_tools_width": "150.0"}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        assert config.load_width() == "150"

    def test_save_snaps_to_step_and_falls_back_outside_bounds(self) -> None:
        config.save_width("153")
        assert config.load_width() == "155"
        config.save_width("-10")
        assert config.load_width() == "100"
        config.save_width("500")
        assert config.load_width() == "100"
