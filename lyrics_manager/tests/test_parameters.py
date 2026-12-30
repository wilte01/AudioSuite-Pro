"""Tests for ``lyrics_manager.core.parameters`` (W3-8).

Changed in 4.1.0: new module.  Locks the seven shared parameter specs, saved
keys, variable names and canonical normalisers against the plan's W3-8 row.
"""

from __future__ import annotations

from audio_suite_shared.constants import (
    DEFAULT_RECURSIVE_SCAN,
    MAX_WORKERS_CEILING,
    default_max_workers,
)
from lyrics_manager.core import parameters


class TestCanonicalContract:
    def test_the_parameters_are_in_canonical_order(self) -> None:
        assert [spec.key for spec in parameters.PARAMETERS] == [
            "recursive",
            "provider",
            "request_timeout",
            "skip_existing",
            "plain_fallback",
            "parallel_mode",
            "max_workers",
        ]

    def test_labels_and_kinds_match_the_plan(self) -> None:
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Include subfolders",
            "Lyric Source:",
            "Request Timeout (s):",
            "Skip files that already have lyrics",
            "Store unsynced lyrics when no synced lyrics are available",
            "Parallel Processing",
            "Workers:",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "switch",
            "choice",
            "slider",
            "switch",
            "switch",
            "switch",
            "slider",
        ]

    def test_defaults_match_the_shared_constants(self) -> None:
        assert parameters.RECURSIVE.default is DEFAULT_RECURSIVE_SCAN
        assert parameters.PROVIDER.default == "lrclib"
        assert parameters.PROVIDER.display_values() == ("lrclib", "sidecar")
        assert parameters.PROVIDER.stored_values() == ("lrclib", "sidecar")
        assert parameters.TIMEOUT.default == 10.0
        assert parameters.SKIP_EXISTING.default is True
        assert parameters.PLAIN_FALLBACK.default is True
        assert parameters.PARALLEL.default is False
        assert parameters.WORKERS.default == default_max_workers()

    def test_slider_bounds_match_the_plan(self) -> None:
        assert (
            parameters.TIMEOUT.minimum,
            parameters.TIMEOUT.maximum,
            parameters.TIMEOUT.step,
        ) == (1, 60, 1)
        assert (
            parameters.WORKERS.minimum,
            parameters.WORKERS.maximum,
            parameters.WORKERS.step,
        ) == (1, MAX_WORKERS_CEILING, 1)

    def test_saved_keys_and_variable_maps_cover_every_parameter(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "lyrics_recursive",
            "lyrics_provider",
            "lyrics_request_timeout",
            "lyrics_skip_existing",
            "lyrics_plain_fallback",
            "lyrics_parallel_mode",
            "lyrics_max_workers",
        ]
        assert parameters.STATE_VARIABLES == {
            "recursive": "lyrics_recursive",
            "provider": "lyrics_provider",
            "request_timeout": "lyrics_request_timeout",
            "skip_existing": "lyrics_skip_existing",
            "plain_fallback": "lyrics_plain_fallback",
            "parallel_mode": "lyrics_parallel",
            "max_workers": "lyrics_workers",
        }
        assert parameters.WINDOW_VARIABLES == {
            "recursive": "recursive",
            "provider": "provider",
            "request_timeout": "request_timeout",
            "skip_existing": "skip_existing",
            "plain_fallback": "plain_fallback",
            "parallel_mode": "parallel_mode",
            "max_workers": "max_workers",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "lyrics_recursive",
            "lyrics_provider",
            "lyrics_request_timeout",
            "lyrics_skip_existing",
            "lyrics_plain_fallback",
            "lyrics_parallel",
            "lyrics_workers",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            "lyrics_recursive": "lyrics_recursive",
            "lyrics_provider": "lyrics_provider",
            "lyrics_request_timeout": "lyrics_request_timeout",
            "lyrics_skip_existing": "lyrics_skip_existing",
            "lyrics_plain_fallback": "lyrics_plain_fallback",
            "lyrics_parallel": "lyrics_parallel_mode",
            "lyrics_workers": "lyrics_max_workers",
        }


class TestProviderRegistry:
    def test_provider_choices_follow_the_live_registry(self, monkeypatch) -> None:
        from lyrics_manager.core.providers.registry import _registry

        monkeypatch.setitem(_registry, "fake_probe", object)
        spec = parameters.provider_spec()
        assert spec.display_values() == ("fake_probe", "lrclib", "sidecar")
        assert spec.display_for_stored("fake_probe") == "fake_probe"
        assert parameters.PROVIDER.display_values() == ("lrclib", "sidecar")

    def test_saved_unregistered_provider_stays_visible(self) -> None:
        spec = parameters.provider_spec("custom")
        assert spec.display_values() == ("lrclib", "sidecar", "custom")
        assert spec.display_for_stored("custom") == "custom"


class TestNormalisers:
    def test_provider_keeps_trimmed_nonempty_text(self) -> None:
        assert parameters.normalize_provider("  sidecar ") == "sidecar"
        assert parameters.normalize_provider("custom") == "custom"
        assert parameters.normalize_provider("   ") == "lrclib"
        assert parameters.normalize_provider(123) == "lrclib"

    def test_timeout_is_canonical_seconds(self) -> None:
        assert parameters.normalize_timeout("10.0") == "10"
        assert parameters.normalize_timeout(15) == "15"
        assert parameters.normalize_timeout(None) == "10"
        assert parameters.normalize_timeout("abc") == "10"
        assert parameters.normalize_timeout(0) == "10"
        assert parameters.normalize_timeout(61) == "10"
        assert parameters.normalize_timeout(True) == "10"

    def test_workers_are_canonical_whole_numbers(self) -> None:
        assert parameters.normalize_workers("4") == "4"
        assert parameters.normalize_workers(2.0) == "2"
        assert parameters.normalize_workers("many") == str(default_max_workers())
        assert parameters.normalize_workers(0) == str(default_max_workers())
        assert parameters.normalize_workers(9) == str(default_max_workers())
        assert parameters.normalize_workers(True) == str(default_max_workers())
