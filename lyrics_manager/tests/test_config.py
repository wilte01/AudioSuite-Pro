"""Tests for ``lyrics_manager.utils.config`` (W3-8).

Changed in 4.1.0: new module.  Locks the seven shared preferences, their
canonical values, the saver table and legacy nested card fallback.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared.constants import (
    DEFAULT_RECURSIVE_SCAN,
    MAX_WORKERS_CEILING,
    default_max_workers,
)
from lyrics_manager.core import parameters
from lyrics_manager.utils import config as prefs


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep preference reads and writes away from the real config file."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestDefaults:
    def test_every_loader_returns_the_spec_default(self) -> None:
        assert prefs.load_provider() == "lrclib"
        assert prefs.load_request_timeout() == "10"
        assert prefs.load_skip_existing() is True
        assert prefs.load_plain_fallback() is True
        assert prefs.load_recursive() is DEFAULT_RECURSIVE_SCAN
        assert prefs.load_parallel() is False
        assert prefs.load_workers() == str(default_max_workers())

    def test_backward_compatible_constants_follow_the_specs(self) -> None:
        assert prefs.PROVIDER_KEY == "lyrics_provider"
        assert prefs.REQUEST_TIMEOUT_KEY == "lyrics_request_timeout"
        assert prefs.SKIP_EXISTING_KEY == "lyrics_skip_existing"
        assert prefs.PLAIN_FALLBACK_KEY == "lyrics_plain_fallback"
        assert prefs.RECURSIVE_KEY == "lyrics_recursive"
        assert prefs.PARALLEL_KEY == "lyrics_parallel_mode"
        assert prefs.WORKERS_KEY == "lyrics_max_workers"
        assert prefs.DEFAULT_PROVIDER == "lrclib"
        assert prefs.DEFAULT_REQUEST_TIMEOUT == 10.0
        assert prefs.DEFAULT_SKIP_EXISTING is True
        assert prefs.DEFAULT_PLAIN_FALLBACK is True
        assert prefs.DEFAULT_RECURSIVE is DEFAULT_RECURSIVE_SCAN
        assert prefs.DEFAULT_PARALLEL is False


class TestUnusableStoredValues:
    @pytest.mark.parametrize(
        "stored",
        ["", "   ", None, True, [], "notanumber", "0", "61", "-1"],
    )
    def test_unusable_timeout_degrades_to_default(
        self, stored: object, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps({"lyrics_request_timeout": stored}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        assert prefs.load_request_timeout() == "10"

    @pytest.mark.parametrize(
        "stored",
        [None, "many", 0, 9, -1, True],
    )
    def test_unusable_workers_degrade_to_default(
        self, stored: object, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps({"lyrics_max_workers": stored}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        assert prefs.load_workers() == str(default_max_workers())

    def test_provider_returns_nonempty_trimmed_text(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps({"lyrics_provider": "  sidecar  "}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        assert prefs.load_provider() == "sidecar"

    @pytest.mark.parametrize("stored", ["", "   ", 12, None, True])
    def test_unusable_provider_degrades_to_default(
        self, stored: object, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps({"lyrics_provider": stored}), encoding="utf-8"
        )
        suite_config._invalidate_cache()
        assert prefs.load_provider() == "lrclib"

    def test_slider_values_are_normalised_on_load(self, isolated_config: Path) -> None:
        isolated_config.write_text(
            json.dumps({"lyrics_request_timeout": 12.0, "lyrics_max_workers": "2"}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        assert prefs.load_request_timeout() == "12"
        assert prefs.load_workers() == "2"


class TestRoundTrip:
    def test_every_saver_writes_the_shared_key_and_loader_reads_it(
        self, isolated_config: Path
    ) -> None:
        prefs.save_provider("sidecar")
        prefs.save_request_timeout(15)
        prefs.save_skip_existing(False)
        prefs.save_plain_fallback(False)
        prefs.save_recursive(True)
        prefs.save_parallel(True)
        prefs.save_workers(2)

        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["lyrics_provider"] == "sidecar"
        assert data["lyrics_request_timeout"] == "15"
        assert data["lyrics_skip_existing"] is False
        assert data["lyrics_plain_fallback"] is False
        assert data["lyrics_recursive"] is True
        assert data["lyrics_parallel_mode"] is True
        assert data["lyrics_max_workers"] == "2"

        suite_config._invalidate_cache()
        assert prefs.load_provider() == "sidecar"
        assert prefs.load_request_timeout() == "15"
        assert prefs.load_skip_existing() is False
        assert prefs.load_plain_fallback() is False
        assert prefs.load_recursive() is True
        assert prefs.load_parallel() is True
        assert prefs.load_workers() == "2"

    def test_preference_savers_cover_every_parameter(self) -> None:
        assert set(prefs.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }
        for spec in parameters.PARAMETERS:
            assert callable(prefs.PREFERENCE_SAVERS[spec.key])


class TestLegacyCardFallback:
    def test_old_nested_card_values_are_read_until_a_shared_key_saves(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "lyrics_provider": "sidecar",
                        "lyrics_request_timeout": "20",
                        "lyrics_skip_existing": False,
                        "lyrics_plain_fallback": False,
                        "lyrics_recursive": True,
                        "lyrics_parallel": True,
                        "lyrics_workers": "2",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_provider() == "sidecar"
        assert prefs.load_request_timeout() == "20"
        assert prefs.load_skip_existing() is False
        assert prefs.load_plain_fallback() is False
        assert prefs.load_recursive() is True
        assert prefs.load_parallel() is True
        assert prefs.load_workers() == "2"

        prefs.save_workers(MAX_WORKERS_CEILING)
        suite_config._invalidate_cache()
        assert prefs.load_workers() == str(MAX_WORKERS_CEILING)
