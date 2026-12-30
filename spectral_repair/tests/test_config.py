"""Tests for spectral_repair.utils.config shared saved preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-2).
Locks the seven shared keys, canonical load/save round trips, the legacy
nested ``card_settings`` fallback, invalid-value defaults and non-fatal writes.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from audio_suite_shared import suite_config
from spectral_repair.core import parameters
from spectral_repair.utils import config as prefs


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Keep preference reads and writes away from the developer's config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestDefaults:
    def test_an_empty_store_returns_the_spec_defaults(self) -> None:
        assert prefs.load_operation() == str(parameters.OPERATION.default)
        assert prefs.load_band() == str(parameters.BAND.default)
        assert prefs.load_start() == str(parameters.TIME_START.default)
        assert prefs.load_end() == str(parameters.TIME_END.default)
        assert prefs.load_attenuation() == f"{parameters.ATTENUATION.default:g}"
        assert prefs.load_method() == str(parameters.METHOD.default)
        assert prefs.load_n_fft() == f"{parameters.N_FFT.default:g}"

    def test_the_saver_table_covers_every_parameter(self) -> None:
        assert set(prefs.PREFERENCE_SAVERS) == {
            spec.key for spec in parameters.PARAMETERS
        }


class TestRoundTrip:
    def test_saved_values_load_in_canonical_text(self) -> None:
        prefs.save_operation("heal")
        prefs.save_band("1200-2600")
        prefs.save_start("1.200")
        prefs.save_end("2.5")
        prefs.save_attenuation(-18)
        prefs.save_method("harmonic")
        prefs.save_n_fft(4096)

        assert prefs.load_operation() == "heal"
        assert prefs.load_band() == "1200-2600"
        assert prefs.load_start() == "1.2"
        assert prefs.load_end() == "2.5"
        assert prefs.load_attenuation() == "-18"
        assert prefs.load_method() == "harmonic"
        assert prefs.load_n_fft() == "4096"

    def test_saved_values_use_the_top_level_shared_keys(
        self, isolated_config: Path
    ) -> None:
        prefs.save_operation("heal")
        prefs.save_band("900-1100")
        prefs.save_start("0.5")
        prefs.save_end("0.9")
        prefs.save_attenuation(-18)
        prefs.save_method("spectral")
        prefs.save_n_fft(4096)

        suite_config._invalidate_cache()
        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["spectral_repair_op"] == "heal"
        assert data["spectral_repair_band"] == "900-1100"
        assert data["spectral_repair_start"] == "0.5"
        assert data["spectral_repair_end"] == "0.9"
        assert data["spectral_repair_db"] == "-18"
        assert data["spectral_repair_method"] == "spectral"
        assert data["spectral_repair_n_fft"] == "4096"

    def test_invalid_saved_values_fall_back_to_the_defaults(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "spectral_repair_op": "replace",
                    "spectral_repair_band": "60-50",
                    "spectral_repair_start": "-4",
                    "spectral_repair_end": "later",
                    "spectral_repair_db": "-99",
                    "spectral_repair_method": "junk",
                    "spectral_repair_n_fft": "99999",
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_operation() == "attenuate"
        assert prefs.load_band() == "50-60"
        assert prefs.load_start() == "0"
        assert prefs.load_end() == "0"
        assert prefs.load_attenuation() == "-12"
        assert prefs.load_method() == "interpolate"
        assert prefs.load_n_fft() == "2048"


class TestLegacyFallback:
    def test_old_nested_card_values_are_read_until_a_shared_value_is_saved(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "spectral_repair_op": "heal",
                        "spectral_repair_band": "900-1100",
                        "spectral_repair_start": "0.5",
                        "spectral_repair_end": "0.9",
                        "spectral_repair_db": "-18",
                        "spectral_repair_method": "spectral",
                        "spectral_repair_n_fft": "4096",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_operation() == "heal"
        assert prefs.load_band() == "900-1100"
        assert prefs.load_start() == "0.5"
        assert prefs.load_end() == "0.9"
        assert prefs.load_attenuation() == "-18"
        assert prefs.load_method() == "spectral"
        assert prefs.load_n_fft() == "4096"

        prefs.save_attenuation(-6)
        suite_config._invalidate_cache()
        assert prefs.load_attenuation() == "-6"
        assert prefs.load_n_fft() == "4096"

    def test_a_shared_value_wins_over_the_old_nested_copy(
        self, isolated_config: Path
    ) -> None:
        isolated_config.write_text(
            json.dumps(
                {
                    "spectral_repair_db": "-6",
                    "card_settings": {"spectral_repair_db": "-18"},
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        assert prefs.load_attenuation() == "-6"


class TestFailedWrites:
    @pytest.mark.parametrize(
        ("saver", "value"),
        [
            (prefs.save_operation, "heal"),
            (prefs.save_band, "900-1100"),
            (prefs.save_start, "0.5"),
            (prefs.save_end, "0.9"),
            (prefs.save_attenuation, -18),
            (prefs.save_method, "harmonic"),
            (prefs.save_n_fft, 4096),
        ],
    )
    def test_a_failed_preference_write_is_logged_not_raised(
        self,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
        saver: object,
        value: object,
    ) -> None:
        def _fail(key: str, saved: object) -> None:
            raise OSError("disk full")

        monkeypatch.setattr(suite_config, "save_value", _fail)
        with caplog.at_level(logging.WARNING, logger="spectral_repair.utils.config"):
            saver(value)  # type: ignore[operator]

        assert "Could not save" in caplog.text
