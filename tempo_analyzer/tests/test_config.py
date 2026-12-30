"""Tests for tempo_analyzer.utils.config shared preferences.

Changed in 2.4.3: C-I7 removed the ignored ``config_path`` argument from the
calls under test.
Changed in 4.1.0: W3-9 moves both settings to the shared store and reads an old
nested ``card_settings`` copy until a shared key is saved.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest

import audio_suite_shared.suite_config as suite_config
from tempo_analyzer.core import parameters
from tempo_analyzer.utils import config as tempo_config


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Keep every test away from the developer's suite config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestDefaults:
    def test_fresh_config_reads_the_canonical_defaults(self) -> None:
        assert tempo_config.load_scheme() == "Italian"
        assert tempo_config.load_recursive() is False

    def test_unusable_stored_values_fall_back_to_the_defaults(
        self, isolated_config: Path
    ) -> None:
        suite_config.save_value(parameters.SCHEME.saved_key, "Klingon")
        suite_config.save_value(parameters.RECURSIVE.saved_key, "not-a-boolean")
        suite_config._invalidate_cache()

        assert tempo_config.load_scheme() == "Italian"
        assert tempo_config.load_recursive() is False

    @pytest.mark.parametrize("stored", [None, 42, True, [], ""])
    def test_non_text_schemes_degrade_to_italian(
        self, stored: object, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps({"tempo_scheme": stored}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        assert tempo_config.load_scheme() == "Italian"


class TestSharedRoundTrip:
    def test_every_setting_round_trips_under_its_shared_key(
        self, isolated_config: Path
    ) -> None:
        tempo_config.save_scheme("English")
        tempo_config.save_recursive(True)

        assert tempo_config.load_scheme() == "English"
        assert tempo_config.load_recursive() is True
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["tempo_scheme"] == "English"
        assert data["tempo_recursive"] is True

    def test_an_unknown_scheme_saves_as_italian(self, isolated_config: Path) -> None:
        tempo_config.save_scheme("Klingon")

        assert tempo_config.load_scheme() == "Italian"
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["tempo_scheme"] == "Italian"

    def test_a_failed_scheme_write_does_not_raise(self) -> None:
        with patch(
            "tempo_analyzer.utils.config.suite_config.save_value",
            side_effect=PermissionError("mock"),
        ):
            tempo_config.save_scheme("Italian")

    def test_every_parameter_has_a_saver(self) -> None:
        assert set(tempo_config.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }
        for spec in parameters.PARAMETERS:
            assert callable(tempo_config.PREFERENCE_SAVERS[spec.key])


class TestLegacyCardFallback:
    def test_old_nested_card_values_are_read_until_a_shared_key_saves(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "tempo_scheme": "English",
                        "tempo_recursive": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        before = isolated_config.read_text(encoding="utf-8")

        assert tempo_config.load_scheme() == "English"
        assert tempo_config.load_recursive() is True
        assert isolated_config.read_text(encoding="utf-8") == before
        data = json.loads(before)
        assert "tempo_scheme" not in data

        tempo_config.save_scheme("Dance")
        assert tempo_config.load_scheme() == "Dance"
        assert tempo_config.load_recursive() is True

    def test_shared_top_level_value_wins_over_a_stale_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "tempo_scheme": "English",
                    "card_settings": {"tempo_scheme": "Italian"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert tempo_config.load_scheme() == "English"
