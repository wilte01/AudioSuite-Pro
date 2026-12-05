# Changed in 3.2.0: the recursive scan pair (REC-2).
"""``audiosuite channels``, driven through the real click group.

Changed in 2.5.0: new file (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E6).

Changed in 3.1.0: covers the saved operation: an omitted ``--operation`` applies the
window's last rule, an explicit flag wins, and an unknown stored value falls back to the
default.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner
from pydub.generators import Sine

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared.cli_app import cli


def _stereo_wav(path: Path) -> Path:
    left = Sine(440).to_audio_segment(duration=200, volume=-10)
    right = Sine(220).to_audio_segment(duration=200, volume=-10)
    from pydub import AudioSegment

    AudioSegment.from_mono_audiosegments(left, right).export(str(path), format="wav")
    return path


class TestChannelsCommand:
    def test_dry_run_publishes_the_documented_payload(self, tmp_path: Path) -> None:
        _stereo_wav(tmp_path / "song.wav")
        result = CliRunner().invoke(cli, ["channels", str(tmp_path), "--dry", "--json"])
        assert result.exit_code == 0, result.output + str(result.exception)
        # Click's runner merges the tool's stderr progress lines into output;
        # the JSON document starts at the first brace.
        payload = json.loads(result.output[result.output.index("{") :])
        assert payload["tool"] == "channel_tools"
        assert payload["command"] == "channels"
        assert payload["dry_run"] is True
        assert payload["succeeded"] == 1
        assert (tmp_path / "channel_tools_dry_run_log.txt").is_file()

    def test_a_live_run_writes_the_downmix(self, tmp_path: Path) -> None:
        source = _stereo_wav(tmp_path / "song.wav")
        result = CliRunner().invoke(
            cli,
            ["channels", str(tmp_path), "--live", "--operation", "mono_mean"],
        )
        assert result.exit_code == 0, result.output + str(result.exception)
        from pydub import AudioSegment

        assert AudioSegment.from_file(str(source)).channels == 1
        assert (tmp_path / "channel_tools_sync_log.txt").is_file()

    @pytest.mark.parametrize("width", ["-1", "401"])
    def test_a_width_outside_the_range_is_a_usage_error(
        self, tmp_path: Path, width: str
    ) -> None:
        result = CliRunner().invoke(cli, ["channels", str(tmp_path), "--width", width])
        assert result.exit_code == 2


class TestSavedOperationPreference:
    """The window remembers the last operation; the CLI must apply it too.

    Built from the same preference the Setup tab restores, so omitting
    ``--operation`` cannot silently fall back to the downmix while the user's
    last run was, say, a width change.
    """

    @pytest.fixture(autouse=True)
    def isolated_config(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        suite_config._invalidate_cache()
        yield config_file
        suite_config._invalidate_cache()

    def _save_operation(self, config_file: Path, operation: str) -> None:
        config_file.write_text(
            json.dumps({"channel_tools_operation": operation}), encoding="utf-8"
        )
        suite_config._invalidate_cache()

    def test_the_saved_operation_is_applied_without_a_flag(
        self, tmp_path: Path, isolated_config: Path
    ) -> None:
        self._save_operation(isolated_config, "dual_mono")
        source = _stereo_wav(tmp_path / "song.wav")

        result = CliRunner().invoke(cli, ["channels", str(tmp_path), "--live"])

        assert result.exit_code == 0, result.output + str(result.exception)
        from pydub import AudioSegment

        audio = AudioSegment.from_file(str(source))
        assert audio.channels == 2, "the saved dual_mono rule did not run"
        left, right = audio.split_to_mono()
        assert left.rms == pytest.approx(right.rms, rel=0.01)

    def test_an_explicit_operation_beats_the_saved_one(
        self, tmp_path: Path, isolated_config: Path
    ) -> None:
        self._save_operation(isolated_config, "dual_mono")
        source = _stereo_wav(tmp_path / "song.wav")

        result = CliRunner().invoke(
            cli,
            ["channels", str(tmp_path), "--live", "--operation", "mono_mean"],
        )

        assert result.exit_code == 0, result.output + str(result.exception)
        from pydub import AudioSegment

        assert AudioSegment.from_file(str(source)).channels == 1


class TestRecursiveScanOption:
    """The scope is the command's own, and the report shows it (REC-2)."""

    @staticmethod
    def _tree(tmp_path: Path) -> Path:
        _stereo_wav(tmp_path / "top.wav")
        (tmp_path / "album").mkdir()
        _stereo_wav(tmp_path / "album" / "deep.wav")
        return tmp_path

    @staticmethod
    def _report(tmp_path: Path, *extra: str) -> str:
        from channel_tools.core.processor import REPORT_NAMES

        result = CliRunner().invoke(cli, ["channels", str(tmp_path), "--dry", *extra])
        assert result.exit_code == 0, result.output
        return (tmp_path / REPORT_NAMES[True]).read_text(encoding="utf-8")

    def test_the_default_scans_one_level(self, tmp_path: Path) -> None:
        report = self._report(self._tree(tmp_path))
        assert "Sub-folders: no" in report
        assert "deep.wav" not in report

    def test_the_positive_flag_reads_the_tree(self, tmp_path: Path) -> None:
        report = self._report(self._tree(tmp_path), "--recursive")
        assert "Sub-folders: yes" in report
        assert "deep.wav" in report

    def test_the_negative_flag_keeps_one_level(self, tmp_path: Path) -> None:
        report = self._report(self._tree(tmp_path), "--no-recursive")
        assert "Sub-folders: no" in report
        assert "deep.wav" not in report
