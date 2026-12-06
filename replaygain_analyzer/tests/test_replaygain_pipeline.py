"""
test_replaygain_pipeline.py
Tests for replaygain_analyzer.core.ffmpeg_metrics  (G-30a)
         replaygain_analyzer.core.file_processor   (G-30b)
         replaygain_analyzer.utils.cli_args        (new: auto_end wiring)

Changed in 3.2.0: the multi-folder case asks for ``recursive=True`` (off is the
default now) and the scan-failure case stubs ``discover_by_folder``, the seam
the run actually calls (REC-2).

Changes vs original:
  - TestApplyReplaygainTags: adds dry-run behaviour tests (#14)
  - TestReplaygainRunAnalysis: adds dry-run propagation test (#14)
  - TestCliArgs: new class testing auto_end parsing (#16)
  - TestReplaygainProcessSingleFile: adds slot double-put regression test

Changed in 1.0.1: updates the peak/probe assertions for the linear (not dBFS) peak.
Changed in 2.1.2: get_metrics returns a third value (duration), the ebur128
fixtures carry a Duration line, and the measurement mocks supply durations so
the energy-weighted album path is exercised (audit R-01).
Changed in 2.4.2: the measurement mocks patch
``audio_suite_shared.audio_probe.run_secure_subprocess``. ReplayGain's
``ffmpeg_metrics`` now delegates to the shared probe, so the subprocess seam
moved with the implementation; leaving the old patch target would have made
every mock inert and the assertions below meaningless. The assertions
themselves are unchanged.
Changed in 2.5.0: ``TestGetFfmpegExe`` drives the shared resolver instead of
this tool's own Windows-only branch, which no longer exists (plan D-39).
Changed in 3.2.0: ``TestReplaygainRunAnalysis`` locks that a successful measure
publishes no per-file line - text mode prints one line per file, from the
folder's completion - and that a measurement failure keeps the name and reason
the processor composed for it.
"""

import os
import re
import shutil
import subprocess
import threading
from queue import Queue
from unittest.mock import MagicMock, patch

import pytest
from pydub import AudioSegment

from audio_suite_shared.exceptions import AudioFormatError
from replaygain_analyzer.core import ffmpeg_metrics
from replaygain_analyzer.core.ffmpeg_metrics import (
    _get_ffmpeg_exe,
    _get_startupinfo,
    get_metrics,
)
from replaygain_analyzer.core.file_processor import (
    apply_replaygain_tags,
    process_single_file,
    run_analysis,
)

# ── Helpers ───────────────────────────────────────────────────────────────────


def _make_audio(tmp_path, name: str = "track.mp3") -> str:
    path = tmp_path / name
    AudioSegment.silent(duration=100).export(str(path), format=name.rsplit(".", 1)[-1])
    return str(path)


def _make_slot_fixtures(n: int = 4) -> tuple[list, Queue]:
    slot_vars = [MagicMock() for _ in range(n)]
    slot_q: Queue = Queue()
    for i in range(n):
        slot_q.put(i)
    return slot_vars, slot_q


MOCK_STDERR_GOOD = (
    "  Duration: 00:00:12.34, start: 0.000000, bitrate: 128 kb/s\n"
    "  Summary:\n"
    "    Integrated loudness:\n"
    "      I:         -18.20 LUFS\n"
    "      Threshold: -28.35 LUFS\n"
    "    True peak:\n"
    "      Peak:       -1.45 dBFS\n"
)

MOCK_STDERR_NO_LUFS = "Some ffmpeg output with no ebur128 data"

MOCK_STDERR_NO_PEAK = (
    "  Summary:\n    Integrated loudness:\n      I:         -18.20 LUFS\n"
)


# ═════════════════════════════════════════════════════════════════════════════
# G-30a — ffmpeg_metrics
# ═════════════════════════════════════════════════════════════════════════════


# Changed in 2.5.0: ``TestGetResourcePath`` went with the helper it tested. Its
# two assertions said a PyInstaller lookup returned a string, which was true of
# code no run reached (plan D-41); the product value is ``FFMPEG_PATH``.
class TestGetFfmpegExe:
    """2.5.0 (plan D-39): the lookup belongs to ``audio_suite_shared.ffmpeg``.

    These tests used to pin this module's own Windows branch - a local
    ``ffmpeg.exe`` beside ``core/`` first, the bare name otherwise - which is
    exactly the duplication the reuse rule forbids. They now drive the
    delegation: a value the shared resolver supplies is what the tool runs,
    whatever the platform.
    """

    def test_returns_the_shared_resolver_value(self) -> None:
        assert isinstance(_get_ffmpeg_exe(), str)
        assert _get_ffmpeg_exe() == ffmpeg_metrics.FFMPEG_PATH

    def test_a_resolved_path_is_what_the_measurement_runs(self, tmp_path) -> None:
        binary = tmp_path / "ffmpeg"
        binary.write_bytes(b"")
        with patch.object(ffmpeg_metrics, "FFMPEG_PATH", str(binary)):
            assert _get_ffmpeg_exe() == str(binary)

    def test_the_measurement_passes_the_resolved_path_to_the_probe(self) -> None:
        with (
            patch.object(ffmpeg_metrics, "FFMPEG_PATH", "/opt/bin/ffmpeg"),
            patch(
                "replaygain_analyzer.core.ffmpeg_metrics.audio_probe.measure_loudness"
            ) as measure,
        ):
            measure.return_value = MagicMock(integrated_lufs=-9.0, true_peak_dbtp=None)
            get_metrics("song.flac")

        assert measure.call_args.kwargs["ffmpeg"] == "/opt/bin/ffmpeg"


class TestGetStartupInfo:
    def test_windows_returns_startupinfo(self) -> None:
        with patch(
            "audio_suite_shared.subprocess_utils.os.name",
            "nt",
        ):
            si = _get_startupinfo()
        assert si is not None
        assert si.dwFlags & subprocess.STARTF_USESHOWWINDOW

    def test_non_windows_returns_none(self) -> None:
        with patch("audio_suite_shared.subprocess_utils.os.name", "posix"):
            si = _get_startupinfo()
        assert si is None


class TestGetMetrics:
    def _mock_run(self, stderr: str, returncode: int = 0) -> MagicMock:
        mock_result = MagicMock()
        mock_result.returncode = returncode
        mock_result.stderr = stderr
        mock_result.stdout = ""
        return mock_result

    def test_returns_tuple(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            return_value=self._mock_run(MOCK_STDERR_GOOD),
        ):
            result = get_metrics(str(f))
        assert isinstance(result, tuple) and len(result) == 3

    def test_parses_lufs_value(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            return_value=self._mock_run(MOCK_STDERR_GOOD),
        ):
            lufs, peak, _duration = get_metrics(str(f))
        assert lufs is not None
        assert abs(lufs - (-18.20)) < 0.01

    def test_parses_peak_value(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            return_value=self._mock_run(MOCK_STDERR_GOOD),
        ):
            lufs, peak, _duration = get_metrics(str(f))
        assert abs(peak - (-1.45)) < 0.01

    def _mock_run_with_stdout(self, stderr: str, stdout: str) -> MagicMock:
        result = self._mock_run(stderr)
        result.stdout = stdout
        return result

    def test_parses_duration_from_the_input_banner(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            return_value=self._mock_run(MOCK_STDERR_GOOD),
        ):
            _, _, duration = get_metrics(str(f))
        assert duration is not None
        assert abs(duration - 12.34) < 1e-6

    def test_missing_duration_falls_back_to_ffprobe(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        calls: list[tuple[str, list[str]]] = []

        def fake_run(exe, args, **kw):
            calls.append((exe, args))
            if exe == "ffprobe":
                return self._mock_run_with_stdout("", "5.5\n")
            return self._mock_run(MOCK_STDERR_NO_PEAK)

        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            fake_run,
        ):
            _, _, duration = get_metrics(str(f))
        assert calls[-1][0] == "ffprobe"
        assert duration == 5.5

    def test_duration_is_none_when_neither_source_reports_it(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            return_value=self._mock_run(MOCK_STDERR_NO_PEAK),
        ):
            lufs, _, duration = get_metrics(str(f))
        assert lufs == pytest.approx(-18.20)
        assert duration is None

    def test_no_lufs_output_returns_none(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            return_value=self._mock_run(MOCK_STDERR_NO_LUFS),
        ):
            lufs, peak, _duration = get_metrics(str(f))
        assert lufs is None
        assert peak == 0.0

    def test_ffmpeg_not_found_returns_none(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            side_effect=FileNotFoundError("ffmpeg not found"),
        ):
            lufs, peak, _duration = get_metrics(str(f))
        assert lufs is None
        assert peak == 0.0

    def test_timeout_returns_none(self, tmp_path) -> None:
        import subprocess

        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            side_effect=subprocess.TimeoutExpired(cmd="ffmpeg", timeout=300),
        ):
            lufs, peak, _duration = get_metrics(str(f))
        assert lufs is None
        assert peak == 0.0

    def test_unexpected_exception_returns_none(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            side_effect=OSError("unexpected"),
        ):
            lufs, peak, _duration = get_metrics(str(f))
        assert lufs is None

    def test_uses_normpath_on_file_path(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        calls: list = []

        def fake_run(ffmpeg, args, **kw):
            cmd = [ffmpeg, *args]
            calls.append(cmd)
            return self._mock_run(MOCK_STDERR_GOOD)

        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            fake_run,
        ):
            get_metrics(str(f))
        assert os.path.normpath(str(f)) in calls[0]

    def test_multiple_lufs_matches_uses_last(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        stderr = (
            "  I:  -20.00 LUFS\n"  # intermediate
            "  I:  -18.20 LUFS\n"  # final summary
        )
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            return_value=self._mock_run(stderr),
        ):
            lufs, _, _ = get_metrics(str(f))
        assert abs(lufs - (-18.20)) < 0.01

    def test_peak_defaults_to_zero_when_not_in_output(self, tmp_path) -> None:
        f = tmp_path / "t.mp3"
        f.write_bytes(b"x")
        with patch(
            "audio_suite_shared.audio_probe.run_secure_subprocess",
            return_value=self._mock_run(MOCK_STDERR_NO_PEAK),
        ):
            lufs, peak, _duration = get_metrics(str(f))
        assert abs(lufs - (-18.20)) < 0.01
        assert peak == 0.0


# ═════════════════════════════════════════════════════════════════════════════
# G-30b — file_processor.process_single_file
# ═════════════════════════════════════════════════════════════════════════════


class TestReplaygainProcessSingleFile:
    def _call(
        self,
        tmp_path,
        name: str,
        lufs_return: tuple,
        album_data: dict | None = None,
    ) -> tuple:
        slot_vars, slot_q = _make_slot_fixtures()
        lock = threading.Lock()
        album_lock = threading.Lock()
        album_data = album_data if album_data is not None else {}
        progress: list = []

        with patch(
            "replaygain_analyzer.core.file_processor.get_metrics",
            return_value=lufs_return,
        ):
            process_single_file(
                file_name=name,
                folder_path=str(tmp_path),
                target_lufs=-16.0,
                slot_vars=slot_vars,
                slot_queue=slot_q,
                lock=lock,
                album_lock=album_lock,
                album_data=album_data,
                on_progress=lambda **kw: progress.append(kw),
            )
        return progress, album_data, slot_q

    def test_successful_measurement_stored_in_album_data(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, album_data, _ = self._call(tmp_path, "t.mp3", (-18.0, -0.5, 10.0))
        assert str(tmp_path) in album_data
        assert len(album_data[str(tmp_path)]) == 1

    def test_track_gain_calculated_correctly(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, album_data, _ = self._call(tmp_path, "t.mp3", (-18.0, -0.5, 10.0))
        entry = album_data[str(tmp_path)][0]
        assert abs(entry["track_gain"] - 2.0) < 1e-9

    def test_null_lufs_reports_error(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        progress, _, _ = self._call(tmp_path, "t.mp3", (None, 0.0, None))
        assert any(r.get("n_errors", 0) == 1 for r in progress)

    def test_null_duration_reports_error_and_stores_nothing(self, tmp_path) -> None:
        """A missing duration must be an error, never a zero weight (R-01)."""
        _make_audio(tmp_path, "t.mp3")
        progress, album_data, _ = self._call(tmp_path, "t.mp3", (-18.0, -0.5, None))
        assert any(r.get("n_errors", 0) == 1 for r in progress)
        assert album_data == {}

    def test_duration_stored_with_the_measurement(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, album_data, _ = self._call(tmp_path, "t.mp3", (-18.0, -0.5, 12.5))
        assert album_data[str(tmp_path)][0]["duration_s"] == 12.5

    def test_slot_returned_on_success(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, _, slot_q = self._call(tmp_path, "t.mp3", (-18.0, -0.5, 10.0))
        assert slot_q.qsize() == 4

    def test_slot_returned_on_null_lufs(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, _, slot_q = self._call(tmp_path, "t.mp3", (None, 0.0, None))
        assert slot_q.qsize() == 4

    def test_slot_not_double_put_on_null_lufs(self, tmp_path) -> None:
        """Regression: original code had a manual slot_queue.put() before return
        AND a finally block that also put — causing qsize() > 4."""
        _make_audio(tmp_path, "t.mp3")
        _, _, slot_q = self._call(tmp_path, "t.mp3", (None, 0.0, None))
        assert slot_q.qsize() == 4, "Slot was double-put (qsize > 4)"

    def test_album_data_key_is_folder_path(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, album_data, _ = self._call(tmp_path, "t.mp3", (-20.0, -1.0, 10.0))
        assert str(tmp_path) in album_data

    def test_multiple_files_accumulate_in_album_data(self, tmp_path) -> None:
        album_data: dict = {}
        for i, name in enumerate(["a.mp3", "b.mp3", "c.mp3"]):
            _make_audio(tmp_path, name)
            slot_vars, slot_q = _make_slot_fixtures()
            with patch(
                "replaygain_analyzer.core.file_processor.get_metrics",
                return_value=(-18.0 - i, -0.5, 10.0),
            ):
                process_single_file(
                    file_name=name,
                    folder_path=str(tmp_path),
                    target_lufs=-16.0,
                    slot_vars=slot_vars,
                    slot_queue=slot_q,
                    lock=threading.Lock(),
                    album_lock=threading.Lock(),
                    album_data=album_data,
                    on_progress=lambda **kw: None,
                )
        assert len(album_data[str(tmp_path)]) == 3

    def test_unexpected_exception_reports_error(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        slot_vars, slot_q = _make_slot_fixtures()
        progress: list = []
        with patch(
            "replaygain_analyzer.core.file_processor.get_metrics",
            side_effect=OSError("ffmpeg crash"),
        ):
            process_single_file(
                file_name="t.mp3",
                folder_path=str(tmp_path),
                target_lufs=-16.0,
                slot_vars=slot_vars,
                slot_queue=slot_q,
                lock=threading.Lock(),
                album_lock=threading.Lock(),
                album_data={},
                on_progress=lambda **kw: progress.append(kw),
            )
        assert any(r.get("n_errors", 0) == 1 for r in progress)
        assert slot_q.qsize() == 4  # slot still released in finally


# ═════════════════════════════════════════════════════════════════════════════
# G-30b — file_processor.apply_replaygain_tags
# ═════════════════════════════════════════════════════════════════════════════


class TestApplyReplaygainTags:
    def _make_files_data(self, tmp_path, count: int = 2) -> list:
        files_data: list = []
        for i in range(count):
            name = f"t{i}.mp3"
            _make_audio(tmp_path, name)
            files_data.append(
                {
                    "name": name,
                    "path": str(tmp_path / name),
                    "lufs": -18.0,
                    "peak": -0.5,
                    "duration_s": 10.0,
                    "track_gain": 2.0,
                }
            )
        return files_data

    def test_on_folder_complete_called(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path, 2)
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
        )
        assert len(completions) == 1

    def test_on_folder_complete_has_album_gain_str(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path)
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
        )
        assert "album_gain_str" in completions[0]
        assert " dB" in completions[0]["album_gain_str"]

    def test_tag_results_length_matches_files(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path, 3)
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
        )
        assert len(completions[0]["tag_results"]) == 3

    def test_all_files_tagged_in_live_mode(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path, 2)
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
        )
        statuses = [r[1] for r in completions[0]["tag_results"]]
        assert all(s == "TAGGED" for s in statuses)

    def test_empty_files_data_skipped(self, tmp_path) -> None:
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=[],
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
        )
        assert len(completions) == 0

    def test_log_header_contains_folder_path(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path, 1)
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
        )
        assert str(tmp_path) in completions[0]["log_header"]

    # ── New: dry-run behaviour tests (finding #14) ────────────────────────────

    def test_dry_run_status_is_dry_run(self, tmp_path) -> None:
        """In dry-run mode all statuses must be 'DRY RUN', never 'TAGGED'."""
        files_data = self._make_files_data(tmp_path, 2)
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=True,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
        )
        statuses = [r[1] for r in completions[0]["tag_results"]]
        assert all(s == "DRY RUN" for s in statuses)

    def test_dry_run_does_not_call_write_replaygain_tags(self, tmp_path) -> None:
        """Verify that tag_writer.write_replaygain_tags is NEVER called in dry-run."""
        files_data = self._make_files_data(tmp_path, 2)
        on_complete = MagicMock()
        with patch(
            "replaygain_analyzer.core.file_processor.write_replaygain_tags"
        ) as mock_write:
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=True,
                on_folder_complete=on_complete,
                lock=threading.Lock(),
            )
        on_complete.assert_called_once()
        statuses = [r[1] for r in on_complete.call_args.kwargs["tag_results"]]
        assert all(s == "DRY RUN" for s in statuses)
        mock_write.assert_not_called()

    def test_live_mode_does_call_write_replaygain_tags(self, tmp_path) -> None:
        """Verify that tag_writer.write_replaygain_tags IS called in live mode."""
        files_data = self._make_files_data(tmp_path, 2)
        with patch(
            "replaygain_analyzer.core.file_processor.write_replaygain_tags",
            return_value=(True, "TAGGED"),
        ) as mock_write:
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: None,
                lock=threading.Lock(),
            )
        assert mock_write.call_count == len(files_data)

    def test_dry_run_result_still_includes_track_gain_str(self, tmp_path) -> None:
        """tag_results tuples must still carry gain/peak strings in dry-run."""
        files_data = self._make_files_data(tmp_path, 1)
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=True,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
        )
        _, status, track_gain_str, track_peak_str = completions[0]["tag_results"][0]
        assert " dB" in track_gain_str
        assert "." in track_peak_str

    # ── New: one bad file must not abort the folder/run ───────────────────────
    #
    # Regression coverage: _write_tags_for_file previously re-raised after
    # recording an ERROR result, which propagated out of apply_replaygain_tags
    # uncaught — aborting the entire folder (and, one level up, the entire
    # run_analysis loop over all remaining folders) on a single tag-write
    # failure, with no error dialog and a frozen GUI.

    def test_one_failed_file_does_not_raise(self, tmp_path) -> None:
        """A single write_replaygain_tags failure must not propagate."""
        files_data = self._make_files_data(tmp_path, 2)
        with patch(
            "replaygain_analyzer.core.file_processor.write_replaygain_tags",
            side_effect=[(False, "simulated failure"), (True, "TAGGED")],
        ):
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: None,
                lock=threading.Lock(),
            )  # must not raise

    def test_one_failed_file_still_processes_remaining_files(self, tmp_path) -> None:
        """The second file in the same folder must still be TAGGED."""
        files_data = self._make_files_data(tmp_path, 2)
        completions: list = []
        with patch(
            "replaygain_analyzer.core.file_processor.write_replaygain_tags",
            side_effect=[(False, "simulated failure"), (True, "TAGGED")],
        ):
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: completions.append(kw),
                lock=threading.Lock(),
            )
        statuses = [r[1] for r in completions[0]["tag_results"]]
        assert statuses == ["ERROR", "TAGGED"]

    def test_failed_file_result_retains_computed_gain_and_peak(self, tmp_path) -> None:
        """An ERROR row from a normal write failure still shows real gain/peak,
        not blank values — the file was measured, only the tag write failed."""
        files_data = self._make_files_data(tmp_path, 1)
        completions: list = []
        with patch(
            "replaygain_analyzer.core.file_processor.write_replaygain_tags",
            return_value=(False, "simulated failure"),
        ):
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: completions.append(kw),
                lock=threading.Lock(),
            )
        _, status, track_gain_str, track_peak_str = completions[0]["tag_results"][0]
        assert status == "ERROR"
        assert " dB" in track_gain_str
        assert track_peak_str != ""

    def test_on_folder_complete_still_called_after_failure(self, tmp_path) -> None:
        """on_folder_complete must still fire even when one file errors,
        so the run proceeds to the next folder instead of hanging."""
        files_data = self._make_files_data(tmp_path, 2)
        completions: list = []
        with patch(
            "replaygain_analyzer.core.file_processor.write_replaygain_tags",
            side_effect=[(False, "simulated failure"), (True, "TAGGED")],
        ):
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: completions.append(kw),
                lock=threading.Lock(),
            )
        assert len(completions) == 1

    def test_unexpected_tag_write_exception_records_error(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path, 1)
        completions: list = []
        with patch(
            "replaygain_analyzer.core.file_processor.write_replaygain_tags",
            side_effect=OSError("unexpected write error"),
        ):
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: completions.append(kw),
                lock=threading.Lock(),
            )
        assert len(completions) == 1
        _, status, _, _ = completions[0]["tag_results"][0]
        assert status == "ERROR"


# ═════════════════════════════════════════════════════════════════════════════
# G-30b — apply_lossless_gain post-tag application
# ═════════════════════════════════════════════════════════════════════════════


class TestReplaygainPeakTagOutcome:
    """H1 outcome: written REPLAYGAIN_*_PEAK tags carry linear amplitude.

    These read the tags back off a real file so the assertion measures the
    transformed outcome, not the internal value the code just formatted.
    """

    def _make_file(self, tmp_path, name: str, peak_dbfs: float) -> dict:
        path = _make_audio(tmp_path, name)
        return {
            "name": name,
            "path": path,
            "lufs": -18.0,
            "peak": peak_dbfs,
            "duration_s": 10.0,
            "track_gain": 2.0,
        }

    @staticmethod
    def _read_peaks(path: str) -> dict[str, str]:
        import mutagen
        from mutagen.id3 import TXXX

        audio = mutagen.File(path)
        return {f.desc: f.text[0] for f in audio.tags.values() if isinstance(f, TXXX)}

    def test_track_peak_written_as_linear_amplitude(self, tmp_path) -> None:
        files_data = [self._make_file(tmp_path, "a.mp3", -6.0)]
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: None,
            lock=threading.Lock(),
        )
        tags = self._read_peaks(str(tmp_path / "a.mp3"))
        assert round(float(tags["REPLAYGAIN_TRACK_PEAK"]), 6) == 0.501187
        assert round(float(tags["REPLAYGAIN_ALBUM_PEAK"]), 6) == 0.501187

    def test_album_peak_is_loudest_linear_peak(self, tmp_path) -> None:
        files_data = [
            self._make_file(tmp_path, "a.mp3", -6.0),
            self._make_file(tmp_path, "b.mp3", -0.5),
        ]
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: None,
            lock=threading.Lock(),
        )
        tags = self._read_peaks(str(tmp_path / "b.mp3"))
        assert round(float(tags["REPLAYGAIN_ALBUM_PEAK"]), 6) == 0.944061


class TestApplyReplaygainTagsLosslessGain:
    """apply_lossless_gain flag: bake track gain into MP3 files after tagging."""

    def _make_files_data(self, tmp_path, name: str = "track.mp3") -> list:
        path = _make_audio(tmp_path, name)
        return [
            {
                "name": name,
                "path": path,
                "lufs": -18.0,
                "peak": -0.5,
                "duration_s": 10.0,
                "track_gain": 2.0,
            }
        ]

    def test_mp3_gain_applied_status(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path)
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
            apply_lossless_gain=True,
        )
        assert completions[0]["tag_results"][0][1] == "TAGGED + GAIN APPLIED"

    def test_non_mp3_not_applied(self, tmp_path) -> None:
        """FLAC files get tags but not lossless gain (no lossless path)."""
        flac = tmp_path / "track.flac"
        AudioSegment.silent(duration=100).export(str(flac), format="flac")
        files_data = [
            {
                "name": "track.flac",
                "path": str(flac),
                "lufs": -18.0,
                "peak": -0.5,
                "duration_s": 10.0,
                "track_gain": 2.0,
            }
        ]
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=False,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
            apply_lossless_gain=True,
        )
        assert completions[0]["tag_results"][0][1] == "TAGGED"

    def test_dry_run_skips_apply(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path)
        completions: list = []
        apply_replaygain_tags(
            folder_path=str(tmp_path),
            files_data=files_data,
            target_lufs=-16.0,
            is_dry_run=True,
            on_folder_complete=lambda **kw: completions.append(kw),
            lock=threading.Lock(),
            apply_lossless_gain=True,
        )
        assert completions[0]["tag_results"][0][1] == "DRY RUN"

    def test_apply_failure_sets_error_status(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path)
        completions: list = []
        with (
            patch(
                "replaygain_analyzer.core.file_processor.apply_track_gain",
                side_effect=AudioFormatError("no frames"),
            ),
        ):
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: completions.append(kw),
                lock=threading.Lock(),
                apply_lossless_gain=True,
            )
        assert completions[0]["tag_results"][0][1] == "ERROR"

    def test_apply_not_called_when_flag_false(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path)
        with (
            patch(
                "replaygain_analyzer.core.file_processor.write_replaygain_tags"
            ) as mock_write_tags,
            patch(
                "replaygain_analyzer.core.file_processor.apply_track_gain"
            ) as mock_apply,
        ):
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: None,
                lock=threading.Lock(),
                apply_lossless_gain=False,
            )
        mock_write_tags.assert_called()
        mock_apply.assert_not_called()

    def test_apply_receives_track_gain_value(self, tmp_path) -> None:
        files_data = self._make_files_data(tmp_path)
        with patch(
            "replaygain_analyzer.core.file_processor.apply_track_gain",
            return_value=1,
        ) as mock_apply:
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: None,
                lock=threading.Lock(),
                apply_lossless_gain=True,
            )
        mock_apply.assert_called_once_with(files_data[0]["path"], 2.0)

    def test_tag_write_failure_skips_gain_application(self, tmp_path) -> None:
        """When tag write fails, gain must not be applied."""
        files_data = self._make_files_data(tmp_path)
        completions: list = []
        with (
            patch(
                "replaygain_analyzer.core.file_processor.write_replaygain_tags",
                return_value=(False, "tag write failed"),
            ),
            patch(
                "replaygain_analyzer.core.file_processor.apply_track_gain"
            ) as mock_apply,
        ):
            apply_replaygain_tags(
                folder_path=str(tmp_path),
                files_data=files_data,
                target_lufs=-16.0,
                is_dry_run=False,
                on_folder_complete=lambda **kw: completions.append(kw),
                lock=threading.Lock(),
                apply_lossless_gain=True,
            )
        mock_apply.assert_not_called()
        assert completions[0]["tag_results"][0][1] == "ERROR"


# ═════════════════════════════════════════════════════════════════════════════
# G-30b — file_processor.run_analysis
# ═════════════════════════════════════════════════════════════════════════════


class TestReplaygainRunAnalysis:
    def _run(
        self,
        tmp_path,
        lufs_return: tuple = (-18.0, -0.5, 10.0),
        is_dry_run: bool = False,
    ) -> tuple:
        slot_vars, slot_q = _make_slot_fixtures()
        file_progress: list = []
        folder_complete: list = []
        complete: list = []
        errors: list = []

        with patch(
            "replaygain_analyzer.core.file_processor.get_metrics",
            return_value=lufs_return,
        ):
            run_analysis(
                dir_path=str(tmp_path),
                target_lufs=-16.0,
                is_dry_run=is_dry_run,
                slot_vars=slot_vars,
                slot_queue=slot_q,
                on_progress=lambda **kw: file_progress.append(kw),
                on_folder_complete=lambda **kw: folder_complete.append(kw),
                on_complete=lambda **kw: complete.append(kw),
                on_error=lambda msg: errors.append(msg),
            )
        return file_progress, folder_complete, complete, errors

    def test_empty_directory_calls_on_error(self, tmp_path) -> None:
        _, _, _, errors = self._run(tmp_path)
        assert len(errors) == 1
        assert "No audio" in errors[0]

    def test_on_complete_called(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, _, complete, _ = self._run(tmp_path)
        assert len(complete) == 1

    def test_total_matches_file_count(self, tmp_path) -> None:
        for i in range(3):
            _make_audio(tmp_path, f"t{i}.mp3")
        _, _, complete, _ = self._run(tmp_path)
        assert complete[0]["total"] == 3

    def test_on_folder_complete_called_per_folder(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, folder_complete, _, _ = self._run(tmp_path)
        assert len(folder_complete) == 1

    def test_null_lufs_counted_as_error(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, _, complete, _ = self._run(tmp_path, lufs_return=(None, 0.0, None))
        assert complete[0]["errors"] == 1

    def test_a_measured_file_publishes_no_line_of_its_own(self, tmp_path) -> None:
        """A success reports progress only; its line belongs to the folder.

        A second named line here would make text mode print every file twice,
        so the measure phase stays a counter and the folder block carries the
        file's name and values.
        """
        _make_audio(tmp_path, "t.mp3")
        file_progress, _, _, _ = self._run(tmp_path)
        assert file_progress
        assert file_progress[0]["display_text"] == ""

    def test_error_progress_line_names_the_file_and_reason(self, tmp_path) -> None:
        """A measurement failure keeps the name and reason it composed.

        A failed file never reaches a folder block, so this is the only line
        that can name it - and it used to be dropped.
        """
        _make_audio(tmp_path, "t.mp3")
        file_progress, _, _, _ = self._run(tmp_path, lufs_return=(None, 0.0, None))
        assert file_progress[0]["display_text"].startswith("[ERROR] t.mp3")

    def test_nonexistent_directory_calls_on_error(self, tmp_path) -> None:
        slot_vars, slot_q = _make_slot_fixtures()
        errors: list = []
        run_analysis(
            dir_path=str(tmp_path / "missing"),
            target_lufs=-16.0,
            is_dry_run=False,
            slot_vars=slot_vars,
            slot_queue=slot_q,
            on_progress=lambda **kw: None,
            on_folder_complete=lambda **kw: None,
            on_complete=lambda **kw: None,
            on_error=errors.append,
        )
        assert len(errors) == 1

    def test_log_entries_populated(self, tmp_path) -> None:
        _make_audio(tmp_path, "t.mp3")
        _, _, complete, _ = self._run(tmp_path)
        assert isinstance(complete[0]["log_entries"], list)
        assert len(complete[0]["log_entries"]) > 0

    def test_dry_run_propagated_to_tag_results(self, tmp_path) -> None:
        """run_analysis with is_dry_run=True must produce DRY RUN statuses."""
        _make_audio(tmp_path, "t.mp3")
        _, folder_complete, _, _ = self._run(tmp_path, is_dry_run=True)
        assert len(folder_complete) == 1
        statuses = [r[1] for r in folder_complete[0]["tag_results"]]
        assert all(s == "DRY RUN" for s in statuses)

    def test_multiple_folders_each_get_on_folder_complete(self, tmp_path) -> None:
        sub1 = tmp_path / "sub1"
        sub1.mkdir()
        sub2 = tmp_path / "sub2"
        sub2.mkdir()
        _make_audio(sub1, "a.mp3")
        _make_audio(sub1, "b.mp3")
        _make_audio(sub2, "c.mp3")

        slot_vars, slot_q = _make_slot_fixtures()
        folder_complete: list = []
        complete: list = []
        errors: list = []

        with patch(
            "replaygain_analyzer.core.file_processor.get_metrics",
            return_value=(-18.0, -0.5, 10.0),
        ):
            run_analysis(
                dir_path=str(tmp_path),
                target_lufs=-16.0,
                is_dry_run=False,
                slot_vars=slot_vars,
                slot_queue=slot_q,
                on_progress=lambda **kw: None,
                on_folder_complete=lambda **kw: folder_complete.append(kw),
                on_complete=lambda **kw: complete.append(kw),
                on_error=errors.append,
                recursive=True,
            )
        assert len(errors) == 0
        assert len(folder_complete) == 2
        assert complete[0]["total"] == 3

    def test_scan_failure_calls_on_error(self, tmp_path) -> None:
        """A root the scan cannot read is a fatal error, not an empty run."""
        slot_vars, slot_q = _make_slot_fixtures()
        errors: list = []
        with patch(
            "replaygain_analyzer.core.file_processor.discover_by_folder",
            side_effect=PermissionError("access denied"),
        ):
            run_analysis(
                dir_path=str(tmp_path),
                target_lufs=-16.0,
                is_dry_run=False,
                slot_vars=slot_vars,
                slot_queue=slot_q,
                on_progress=lambda **kw: None,
                on_folder_complete=lambda **kw: None,
                on_complete=lambda **kw: None,
                on_error=errors.append,
            )
        assert len(errors) == 1
        assert errors[0]

    def test_apply_lossless_gain_forwarded_to_write_worker(self, tmp_path) -> None:
        """apply_lossless_gain=True triggers apply_track_gain for MP3 files."""
        _make_audio(tmp_path, "t.mp3")
        with (
            patch(
                "replaygain_analyzer.core.file_processor.get_metrics",
                return_value=(-18.0, -0.5, 10.0),
            ),
            patch(
                "replaygain_analyzer.core.file_processor.apply_track_gain",
                return_value=1,
            ) as mock_apply,
        ):
            run_analysis(
                dir_path=str(tmp_path),
                target_lufs=-16.0,
                is_dry_run=False,
                slot_vars=_make_slot_fixtures()[0],
                slot_queue=_make_slot_fixtures()[1],
                on_progress=lambda **kw: None,
                on_folder_complete=lambda **kw: None,
                on_complete=lambda **kw: None,
                on_error=lambda msg: None,
                apply_lossless_gain=True,
            )
        mock_apply.assert_called_once()


# ═════════════════════════════════════════════════════════════════════════════
# G-30b — Undo-batch recording (record side of undo feature)
# ═════════════════════════════════════════════════════════════════════════════


class TestUndoBatchRecording:
    def test_live_run_records_snapshots_from_worker_threads(self, tmp_path) -> None:
        """run_analysis must record tag snapshots from its Phase 2 worker
        thread into the active undo batch (via use_batch)."""
        from audio_suite_shared.batch_undo import active_batch, list_recent_batches

        undo_db = tmp_path / "undo_log.db"
        _make_audio(tmp_path, "t1.mp3")
        _make_audio(tmp_path, "t2.mp3")

        slot_vars, slot_q = _make_slot_fixtures()
        handler = MagicMock()
        handler.get_raw_tags.return_value = {"REPLAYGAIN_TRACK_GAIN": "old"}

        # record_tag_edit_snapshot resolves TagHandlerFactory lazily from
        # tag_helper_base on the worker thread; patch it so the snapshot
        # reads hit the mock handler deterministically.
        shared_factory = MagicMock()
        shared_factory.get_handler.return_value = handler
        with (
            patch(
                "replaygain_analyzer.core.file_processor.get_metrics",
                return_value=(-18.0, -0.5, 10.0),
            ),
            patch(
                "audio_suite_shared.tag_helper_base.TagHandlerFactory",
                shared_factory,
            ),
        ):
            with active_batch("replaygain_analyzer", "tag_edit", db_path=undo_db):
                run_analysis(
                    dir_path=str(tmp_path),
                    target_lufs=-16.0,
                    is_dry_run=False,
                    slot_vars=slot_vars,
                    slot_queue=slot_q,
                    on_progress=lambda **kw: None,
                    on_folder_complete=lambda **kw: None,
                    on_complete=lambda **kw: None,
                    on_error=lambda msg: None,
                )

        batches = list_recent_batches(limit=10, db_path=undo_db)
        assert len(batches) == 1
        assert batches[0].tool_name == "replaygain_analyzer"
        assert batches[0].operation_type == "tag_edit"
        assert batches[0].record_count == 2

    def test_apply_lossless_gain_bake_is_undo_recorded(self, tmp_path) -> None:
        """--apply-gain bake must leave the file in the undo batch.

        record_tag_edit keeps only the FIRST snapshot per (batch, file), so
        the bake's lossless_gain_track snapshot dedupes into the
        write_replaygain record the tag writer took moments earlier.  Assert
        on the file's presence and snapshot — not the operation name.
        """
        from audio_suite_shared.batch_undo import (
            BatchUndoLog,
            active_batch,
            list_recent_batches,
        )

        undo_db = tmp_path / "undo_log.db"
        _make_audio(tmp_path, "t1.mp3")

        slot_vars, slot_q = _make_slot_fixtures()
        handler = MagicMock()
        handler.get_raw_tags.return_value = {"REPLAYGAIN_TRACK_GAIN": "old"}

        shared_factory = MagicMock()
        shared_factory.get_handler.return_value = handler
        with (
            patch(
                "replaygain_analyzer.core.file_processor.get_metrics",
                return_value=(-18.0, -0.5, 10.0),
            ),
            patch(
                "audio_suite_shared.tag_helper_base.TagHandlerFactory",
                shared_factory,
            ),
        ):
            with active_batch("replaygain_analyzer", "tag_edit", db_path=undo_db):
                run_analysis(
                    dir_path=str(tmp_path),
                    target_lufs=-16.0,
                    is_dry_run=False,
                    slot_vars=slot_vars,
                    slot_queue=slot_q,
                    on_progress=lambda **kw: None,
                    on_folder_complete=lambda **kw: None,
                    on_complete=lambda **kw: None,
                    on_error=lambda msg: None,
                    apply_lossless_gain=True,
                )

        batches = list_recent_batches(limit=10, db_path=undo_db)
        assert len(batches) == 1
        with BatchUndoLog(db_path=undo_db) as opened:
            records = opened.get_batch_records(batches[0].batch_id)
        baked = [r for r in records if r.file_path.endswith("t1.mp3")]
        assert baked, "baked file has no undo record"
        assert all(r.has_snapshot for r in baked)

    def test_dry_run_creates_no_batch_records(self, tmp_path) -> None:
        """A dry run performs no writes, so the batch is pruned on exit."""
        from audio_suite_shared.batch_undo import active_batch, list_recent_batches

        undo_db = tmp_path / "undo_log.db"
        _make_audio(tmp_path, "t1.mp3")

        slot_vars, slot_q = _make_slot_fixtures()
        with patch(
            "replaygain_analyzer.core.file_processor.get_metrics",
            return_value=(-18.0, -0.5, 10.0),
        ):
            with active_batch("replaygain_analyzer", "tag_edit", db_path=undo_db):
                run_analysis(
                    dir_path=str(tmp_path),
                    target_lufs=-16.0,
                    is_dry_run=True,
                    slot_vars=slot_vars,
                    slot_queue=slot_q,
                    on_progress=lambda **kw: None,
                    on_folder_complete=lambda **kw: None,
                    on_complete=lambda **kw: None,
                    on_error=lambda msg: None,
                )

        assert list_recent_batches(limit=10, db_path=undo_db) == []


# ═════════════════════════════════════════════════════════════════════════════
# CLI args — auto_end wiring (finding #16)
# ═════════════════════════════════════════════════════════════════════════════


class TestCliArgs:
    """Verify that auto_end is correctly parsed from argv[5] (finding #16)."""

    def test_auto_end_set_true_when_end_flag_present(self, tmp_path) -> None:
        from replaygain_analyzer.utils.cli_args import parse

        argv = [
            "prog",
            str(tmp_path),
            "-16.0",
            "--live",
            "--start",
            "--end",
        ]
        args = parse(argv)
        assert args.auto_end is True

    def test_auto_end_set_false_when_no_end_flag(self, tmp_path) -> None:
        from replaygain_analyzer.utils.cli_args import parse

        argv = [
            "prog",
            str(tmp_path),
            "-16.0",
            "--live",
            "--start",
            "--no-end",
        ]
        args = parse(argv)
        assert args.auto_end is False

    def test_auto_end_defaults_false_when_argv_short(self, tmp_path) -> None:
        from replaygain_analyzer.utils.cli_args import parse

        # Only folder path supplied — auto_end must remain the dataclass default
        args = parse(["prog", str(tmp_path)])
        assert args.auto_end is False

    def test_target_lufs_parsed_correctly(self, tmp_path) -> None:
        from replaygain_analyzer.utils.cli_args import parse

        args = parse(
            ["prog", str(tmp_path), "-23.0", "--dry", "--no-start", "--no-end"]
        )
        assert abs(args.target_lufs - (-23.0)) < 1e-9

    def test_invalid_lufs_keeps_default(self, tmp_path) -> None:
        from replaygain_analyzer.utils.cli_args import parse

        # Non-float argv[2] should silently keep the default
        args = parse(["prog", str(tmp_path), "not-a-float"])
        assert args.target_lufs == -16.0

    def test_non_preset_lufs_value_exits(self, tmp_path) -> None:
        from replaygain_analyzer.utils.cli_args import parse

        # -20.0 is a valid float but not one of the 5 supported presets
        # (-12.0, -14.0, -16.0, -18.0, -23.0); validate_target_lufs must
        # reject it rather than silently accepting any in-range float.
        with pytest.raises(SystemExit):
            parse(["prog", str(tmp_path), "-20.0"])

    def test_validate_args_returns_empty_for_defaults(self) -> None:
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs, validate_args

        args = ReplayGainArgs()
        errors = validate_args(args)

        # Empty folder_path + default -16.0 are both valid
        assert errors == []

    def test_validate_args_reports_invalid_path_and_lufs(self) -> None:
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs, validate_args

        args = ReplayGainArgs(folder_path="/no/such/path_xyz", target_lufs=-20.0)
        errors = validate_args(args)

        assert len(errors) == 2
        assert any("not exist" in e for e in errors)
        assert any("Target LUFS" in e for e in errors)


# ═════════════════════════════════════════════════════════════════════════════
# R-01 outcome - the album tag must match the combined signal's loudness
# ═════════════════════════════════════════════════════════════════════════════


class TestAlbumGainOutcome:
    """Write real tags, then compare them with a concatenated measurement.

    The two tones sit within EBU R128's relative gate, so FFmpeg's one-pass
    measurement of the joined signal is a valid reference for the album value.
    The audit's extreme pair (10 s at -10 LUFS against 30 s at -30 LUFS) is
    pinned in the pure-function test instead: a real measurement would gate the
    quiet track out and stop being the same quantity.
    """

    @staticmethod
    def _ffmpeg() -> str:
        exe = shutil.which("ffmpeg")
        if exe is None:
            pytest.skip("ffmpeg is not installed")
        return exe

    @staticmethod
    def _tone(ffmpeg: str, path, seconds: int, freq: int, volume_db: int) -> None:
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency={freq}:sample_rate=44100:duration={seconds}",
                "-af",
                f"volume={volume_db}dB",
                "-c:a",
                "flac",
                str(path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )

    @staticmethod
    def _concat_lufs(ffmpeg: str, list_path) -> float:
        result = subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_path),
                "-af",
                "ebur128=peak=true",
                "-f",
                "null",
                "-",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        matches = re.findall(r"I:\s+([-+]?\d+\.?\d*)\s+LUFS", result.stderr)
        assert matches, result.stderr[-500:]
        return float(matches[-1])

    def test_album_tag_matches_the_combined_signal(self, tmp_path) -> None:
        ffmpeg = self._ffmpeg()
        loud = tmp_path / "loud.flac"
        long_quiet = tmp_path / "long_quiet.flac"
        self._tone(ffmpeg, loud, 10, 1000, 0)
        self._tone(ffmpeg, long_quiet, 240, 250, -8)

        slot_vars, slot_q = _make_slot_fixtures()
        completions: list = []
        errors: list = []
        run_analysis(
            dir_path=str(tmp_path),
            target_lufs=-16.0,
            is_dry_run=False,
            slot_vars=slot_vars,
            slot_queue=slot_q,
            on_progress=lambda **kw: None,
            on_folder_complete=lambda **kw: completions.append(kw),
            on_complete=lambda **kw: None,
            on_error=errors.append,
        )
        assert errors == []
        assert len(completions) == 1

        from mutagen.flac import FLAC

        tags_loud = FLAC(str(loud)).tags
        tags_quiet = FLAC(str(long_quiet)).tags
        assert tags_loud is not None and tags_quiet is not None
        album_tag = tags_loud["REPLAYGAIN_ALBUM_GAIN"][0]
        assert tags_quiet["REPLAYGAIN_ALBUM_GAIN"][0] == album_tag
        tagged_gain = float(album_tag.replace(" dB", ""))

        list_path = tmp_path / "album.txt"
        list_path.write_text(
            "file '%s'\nfile '%s'\n" % (loud.as_posix(), long_quiet.as_posix()),
            encoding="utf-8",
        )
        measured_gain = -16.0 - self._concat_lufs(ffmpeg, list_path)
        assert abs(tagged_gain - measured_gain) <= 0.2, (
            f"tag {tagged_gain:+.2f} dB vs measured {measured_gain:+.2f} dB"
        )

        track_gains = [
            float(tags_loud["REPLAYGAIN_TRACK_GAIN"][0].replace(" dB", "")),
            float(tags_quiet["REPLAYGAIN_TRACK_GAIN"][0].replace(" dB", "")),
        ]
        mean_gain = sum(track_gains) / len(track_gains)
        assert abs(mean_gain - measured_gain) > 2.0, (
            "the test must distinguish the energy-weighted value from the "
            f"arithmetic mean ({mean_gain:+.2f} dB)"
        )
