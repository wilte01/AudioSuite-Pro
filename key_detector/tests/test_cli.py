"""CLI contract for Key Detector's scope switch (3.2.0, REC-2).

Changed in 3.2.0: new file.  ``--recursive``/``--no-recursive`` is this tool's
own: off by default, and the chosen value reaches ``run_analysis``.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from click.testing import CliRunner

# Import the CLI module so @cli.command() decorators register on the group.
import key_detector.cli  # noqa: F401
from audio_suite_shared.cli_base import cli
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN


@pytest.fixture
def audio_dir(tmp_path):
    d = tmp_path / "music"
    d.mkdir()
    return d


def _delivered(audio_dir, *extra: str) -> dict:
    """Invoke ``audiosuite key --dry`` and return the processor kwargs."""
    from key_detector.core import file_processor

    with patch.object(file_processor, "run_analysis") as fake_run:
        result = CliRunner().invoke(cli, ["key", str(audio_dir), "--dry", *extra])
    assert result.exit_code == 0, result.output
    return fake_run.call_args.kwargs


class TestRecursiveScanOption:
    """--recursive is this tool's own: off by default, and it reaches discovery."""

    def test_the_default_run_is_flat(self, audio_dir) -> None:
        assert _delivered(audio_dir)["recursive"] is DEFAULT_RECURSIVE_SCAN

    def test_the_positive_flag_is_forwarded(self, audio_dir) -> None:
        assert _delivered(audio_dir, "--recursive")["recursive"] is True

    def test_the_negative_flag_is_forwarded(self, audio_dir) -> None:
        assert _delivered(audio_dir, "--no-recursive")["recursive"] is False


def test_json_success_carries_camelot_and_confidence(audio_dir) -> None:
    """Changed in 3.8.0: the CLI JSON publishes each success record."""
    import json

    from key_detector.core import file_processor

    def fake_run(**kwargs):
        kwargs["on_complete"](
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=0.1,
            log_entries=["[DRY RUN] a.wav | Detected: C\n"],
            results=[
                {
                    "filename": "a.wav",
                    "key": "C",
                    "camelot": "8B",
                    "key_confidence": 0.82,
                }
            ],
        )

    with patch.object(file_processor, "run_analysis", side_effect=fake_run):
        result = CliRunner().invoke(cli, ["key", str(audio_dir), "--dry", "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["succeeded"] == 1
    assert payload["results"] == [
        {
            "filename": "a.wav",
            "key": "C",
            "camelot": "8B",
            "key_confidence": 0.82,
        }
    ]
