"""Tests for tempo_analyzer.cli.

Changed in 3.1.0: new file.  ``audiosuite tempo`` resolved an omitted
``--scheme`` to the Italian default and never read ``tempo_scheme``, so a
headless run wrote different markings from the window for the same file.

Changed in 3.2.0: the sub-folder scope switch is asserted to be offered,
bound and pre-filled from the window's own variable (REC-2).
Changed in 4.1.0: W3-9 makes an omitted --recursive use the shared saved scope
while an explicit flag still overrides it for that run.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
from click.testing import CliRunner

import audio_suite_shared.suite_config as suite_config
import tempo_analyzer.cli  # noqa: F401 - registers the tempo command
from audio_suite_shared.cli_base import cli
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from tempo_analyzer.core.tempo_schemes import DEFAULT_SCHEME, TEMPO_SCHEMES

RUN_ANALYSIS = "tempo_analyzer.core.file_processor.run_analysis"


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    """Keep the command away from the developer's real suite config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _invoke(tmp_path, *extra: str) -> tuple[Any, list[dict[str, Any]]]:
    """Run ``audiosuite tempo --dry`` and capture what reached the processor."""
    calls: list[dict[str, Any]] = []

    def _fake_run(**kwargs: Any) -> None:
        calls.append(kwargs)
        kwargs["on_complete"](
            total=0,
            processed=0,
            skipped=0,
            errors=0,
            duration_secs=0.0,
            log_entries=[],
        )

    with patch(RUN_ANALYSIS, side_effect=_fake_run):
        result = CliRunner().invoke(cli, ["tempo", str(tmp_path), "--dry", *extra])
    return result, calls


class TestSavedScheme:
    def test_the_scheme_the_window_saved_is_the_default(
        self, tmp_path, isolated_config
    ) -> None:
        other = next(name for name in TEMPO_SCHEMES if name != DEFAULT_SCHEME)
        isolated_config.write_text(
            '{"tempo_scheme": "' + other + '"}', encoding="utf-8"
        )
        suite_config._invalidate_cache()

        result, calls = _invoke(tmp_path)

        assert result.exit_code == 0, result.output
        assert calls[0]["scheme_name"] == other

    def test_no_saved_scheme_falls_back_to_italian(
        self, tmp_path, isolated_config
    ) -> None:
        result, calls = _invoke(tmp_path)

        assert result.exit_code == 0, result.output
        assert calls[0]["scheme_name"] == DEFAULT_SCHEME

    def test_an_unknown_saved_scheme_falls_back_to_italian(
        self, tmp_path, isolated_config
    ) -> None:
        isolated_config.write_text('{"tempo_scheme": "Klingon"}', encoding="utf-8")
        suite_config._invalidate_cache()

        result, calls = _invoke(tmp_path)

        assert result.exit_code == 0, result.output
        assert calls[0]["scheme_name"] == DEFAULT_SCHEME

    def test_an_explicit_scheme_beats_the_saved_one(
        self, tmp_path, isolated_config
    ) -> None:
        other = next(name for name in TEMPO_SCHEMES if name != DEFAULT_SCHEME)
        isolated_config.write_text(
            '{"tempo_scheme": "' + other + '"}', encoding="utf-8"
        )
        suite_config._invalidate_cache()

        result, calls = _invoke(tmp_path, "--scheme", DEFAULT_SCHEME)

        assert result.exit_code == 0, result.output
        assert calls[0]["scheme_name"] == DEFAULT_SCHEME


class TestRecursiveScanOption:
    """--recursive is this tool's own: off by default, and it reaches discovery."""

    def test_the_default_run_is_flat(self, tmp_path, isolated_config) -> None:
        result, calls = _invoke(tmp_path)
        assert result.exit_code == 0, result.output
        assert calls[0]["recursive"] is DEFAULT_RECURSIVE_SCAN

    def test_the_positive_flag_is_forwarded(self, tmp_path, isolated_config) -> None:
        result, calls = _invoke(tmp_path, "--recursive")
        assert result.exit_code == 0, result.output
        assert calls[0]["recursive"] is True

    def test_the_negative_flag_is_forwarded(self, tmp_path, isolated_config) -> None:
        result, calls = _invoke(tmp_path, "--no-recursive")
        assert result.exit_code == 0, result.output
        assert calls[0]["recursive"] is False

    def test_the_saved_scope_is_the_default(self, tmp_path, isolated_config) -> None:
        isolated_config.write_text('{"tempo_recursive": true}', encoding="utf-8")
        suite_config._invalidate_cache()

        result, calls = _invoke(tmp_path)

        assert result.exit_code == 0, result.output
        assert calls[0]["recursive"] is True

    def test_an_explicit_scope_beats_the_saved_one(
        self, tmp_path, isolated_config
    ) -> None:
        isolated_config.write_text('{"tempo_recursive": true}', encoding="utf-8")
        suite_config._invalidate_cache()

        result, calls = _invoke(tmp_path, "--no-recursive")

        assert result.exit_code == 0, result.output
        assert calls[0]["recursive"] is False
