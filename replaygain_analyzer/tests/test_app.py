"""
Tests for replaygain_analyzer.app — ReplayGainAnalyzerApp orchestrator.

Changed in 3.2.0: the shells carry the *Include subfolders* variable, the
pre-flight audio check is stubbed at ``find_audio_files`` (it scans the run's
scope now) and the snapshot case asserts the scope is captured (REC-2).

Validates that callback signatures between app.py and
core/file_processor.py match, preventing kwarg mismatch bugs.

Changed in 1.4.1: ``TestCompletionSeam`` drives the real ``run_analysis``
through the lambda wiring ``_run`` installs and reads the report it writes; the
success count was ``processed - errors`` while ``processed`` already counted
successes, so a mixed batch under-reported (and a lone failure read as -1), and
the completion counts that used to default are now required payload fields.
Changed in 2.1.2: the measurement mock returns the third metric (duration),
which album gain now needs (audit R-01).

Changed in 2.9.0: the window is a ``SuiteApp`` (C1 stage 2), so the tests build
shells with ``object.__new__`` instead of mocking a whole hand-built window, the
completion renders through the shell's results frame, the error handler is the
shell's, and the run's inputs are the snapshot ``start_processing`` takes on the
main thread.
Changed in 2.9.0: covers the shell's Auto End close - the marker it writes,
the status sentence it shows, and a checkbox-only launch (D60).
Changed in 3.0.0: the input-validation cases answer the folder claim.  A
stubbed worker never reaches the release, so a real claim would hold the
case's literal folder and refuse the next case in this process.
Changed in 3.8.0: the shell carries the Tag format variable and snapshots it
(plan WP-11).
Changed in 4.1.0: covers the four shared preferences, the run-only CLI
overrides and the deferred auto-start that must keep the explicit values
without writing the saved store (PLAN_2026-12-26_parameter_consistency.md
W3-2).
"""

from __future__ import annotations

import json
import sys
import time
import tkinter as tk
from pathlib import Path
from queue import Queue
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared import suite_app
from replaygain_analyzer.app import ReplayGainAnalyzerApp
from replaygain_analyzer.utils import config as replaygain_config
from tests.tk_cleanup import destroy_tk_tree


@pytest.fixture()
def app_root(root: tk.Tk) -> Any:
    top = tk.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


@pytest.fixture(autouse=True)
def isolated_preferences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep every test away from the developer's suite config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _completion_shell(log_path: Path) -> ReplayGainAnalyzerApp:
    """Build a ReplayGainAnalyzerApp shell carrying only what _on_complete reads."""
    app = object.__new__(ReplayGainAnalyzerApp)
    app.root = MagicMock()
    app._run_mode = "Dry Run"
    app._run_path = str(log_path.parent)
    app.time_label = MagicMock()
    app.summary_label = MagicMock()
    app.completion_label = MagicMock()
    app.notebook = MagicMock()
    app.results_frame = MagicMock()
    app.start_btn = MagicMock()
    app.auto_end = False
    app.auto_end_var = MagicMock(**{"get.return_value": False})
    app._log_path = str(log_path)
    return app


def _write_silent_wav(folder: Path) -> None:
    """Write one analysable file; measurement is stubbed in these tests."""
    from pydub import AudioSegment

    AudioSegment.silent(duration=100).export(str(folder / "track.wav"), format="wav")


def _flush(root: MagicMock) -> None:
    """Run the widget updates the handler marshalled through ``root.after``."""
    for call in root.after.call_args_list:
        if len(call.args) > 1 and callable(call.args[1]):
            call.args[1](*call.args[2:])


# ── Completion seam: the processor payload must reach this handler ───────


class TestCompletionSeam:
    """``run_analysis`` publishes into the handler app.py actually binds."""

    def test_the_real_payload_reaches_the_report(self, tmp_path: Path) -> None:
        """Regression: the counts defaulted, so a run could print zeros.

        ``errors`` and the rest were optional, so a payload that omitted the
        error count wrote ``Errors: 0`` and ``Time: 00:00`` into a finished
        report.  Drive the real orchestrator through the same lambda wiring
        ``_run`` uses and read the file it wrote.
        """
        from replaygain_analyzer.core import file_processor

        _write_silent_wav(tmp_path)
        app = _completion_shell(tmp_path / "replaygain_dry_run_log.txt")
        slot_queue: Queue = Queue()
        slot_queue.put(0)

        with patch.object(
            file_processor, "get_metrics", return_value=(None, 0.0, None)
        ):
            file_processor.run_analysis(
                dir_path=str(tmp_path),
                target_lufs=-16.0,
                is_dry_run=True,
                slot_vars=[MagicMock()],
                slot_queue=slot_queue,
                on_progress=MagicMock(),
                on_folder_complete=MagicMock(),
                on_complete=lambda **kw: app._on_complete(header=["REPORT\n"], **kw),
                on_error=MagicMock(),
            )

        report = Path(app._log_path).read_text(encoding="utf-8")
        assert "Total files: 1" in report
        assert "Errors: 1" in report

        _flush(app.root)
        app.summary_label.config.assert_called_with(
            text="Total: 1 files\nSuccessfully processed: 0\nErrors: 1"
        )

    def test_successes_are_not_reduced_by_the_error_count(self, tmp_path: Path) -> None:
        """Regression: the summary subtracted errors from an already-clean count.

        ``processed`` only counts files that measured successfully, so
        ``processed - errors`` understated every mixed batch and went negative
        once errors outnumbered successes.
        """
        app = _completion_shell(tmp_path / "log.txt")

        app._on_complete(
            header=["REPORT\n"],
            total=3,
            processed=2,
            skipped=0,
            errors=1,
            duration_secs=75.0,
            log_entries=["[DONE] a.wav\n", "[DONE] b.wav\n"],
        )

        report = (tmp_path / "log.txt").read_text(encoding="utf-8")
        assert "Total files: 3" in report
        assert "Successfully processed: 2" in report
        assert "Errors: 1" in report
        assert "Time: 01:15" in report

    @pytest.mark.parametrize(
        "field", ["skipped", "errors", "duration_secs", "log_entries"]
    )
    def test_a_missing_count_raises_instead_of_rendering_zero(
        self, tmp_path: Path, field: str
    ) -> None:
        """Each count is required, so its absence names itself in the error."""
        app = _completion_shell(tmp_path / "log.txt")
        payload = {
            "header": ["REPORT\n"],
            "total": 3,
            "processed": 2,
            "skipped": 0,
            "errors": 2,
            "duration_secs": 75.0,
            "log_entries": ["[DONE] track.mp3\n"],
        }
        del payload[field]

        with pytest.raises(TypeError) as caught:
            app._on_complete(**payload)
        assert field in str(caught.value)
        assert not (tmp_path / "log.txt").exists()


# ── The completion renders through the shell ─────────────────────────────


class TestCompletionRender:
    """A finished run points the shell at this run's heading and results."""

    def test_a_dry_run_labels_itself_analysis(self, tmp_path: Path) -> None:
        app = _completion_shell(tmp_path / "log.txt")

        app._on_complete(
            header=["REPORT\n"],
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=1.0,
            log_entries=[],
        )
        _flush(app.root)

        app.completion_label.config.assert_called_with(text="Analysis Complete!")
        app.notebook.select.assert_called_with(app.results_frame)
        app.start_btn.config.assert_called_with(state="normal")

    def test_a_live_run_labels_itself_tagging(self, tmp_path: Path) -> None:
        app = _completion_shell(tmp_path / "log.txt")
        app._run_mode = "Live Update"

        app._on_complete(
            header=["REPORT\n"],
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=1.0,
            log_entries=[],
        )
        _flush(app.root)

        app.completion_label.config.assert_called_with(
            text="ReplayGain Tagging Complete!"
        )

    def test_auto_end_closes_the_window(self, tmp_path: Path) -> None:
        app = _completion_shell(tmp_path / "log.txt")
        app.auto_end = True

        app._on_complete(
            header=["REPORT\n"],
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=1.0,
            log_entries=[],
        )
        _flush(app.root)

        destroy_calls = [
            call
            for call in app.root.after.call_args_list
            if len(call.args) >= 2 and call.args[1] == app.root.destroy
        ]
        assert len(destroy_calls) == 1

    def test_auto_end_checkbox_alone_closes_the_window(self, tmp_path: Path) -> None:
        """A standalone launch arms Auto End from the Setup checkbox (D60)."""
        app = _completion_shell(tmp_path / "log.txt")
        app.auto_end = False
        app.auto_end_var = MagicMock(**{"get.return_value": True})

        app._on_complete(
            header=["REPORT\n"],
            total=1,
            processed=1,
            skipped=0,
            errors=0,
            duration_secs=1.0,
            log_entries=[],
        )
        _flush(app.root)

        destroy_calls = [
            call
            for call in app.root.after.call_args_list
            if len(call.args) >= 2 and call.args[1] == app.root.destroy
        ]
        assert len(destroy_calls) == 1
        text = (tmp_path / "log.txt").read_text(encoding="utf-8")
        assert "[Auto End enabled - closing in 2 seconds...]" in text

    def test_a_failed_report_write_is_logged_not_raised(self, tmp_path: Path) -> None:
        app = _completion_shell(tmp_path / "log.txt")

        with patch("builtins.open", side_effect=OSError(13, "denied")):
            app._on_complete(
                header=["REPORT\n"],
                total=1,
                processed=1,
                skipped=0,
                errors=0,
                duration_secs=1.0,
                log_entries=[],
            )


# ── Progress and per-file lines ──────────────────────────────────────────


class TestProgressCallbacks:
    """The progress seam and the per-file lines the run publishes."""

    @staticmethod
    @pytest.fixture
    def app() -> ReplayGainAnalyzerApp:
        root = MagicMock()
        scheduled: list = []
        root.after.side_effect = lambda delay, fn, *a, **kw: scheduled.append((fn, a))
        app = object.__new__(ReplayGainAnalyzerApp)
        app.root = root
        app._scheduled = scheduled
        app.progress = MagicMock()
        app.stats_label = MagicMock()
        app.file_listbox = MagicMock()
        return app

    def test_on_progress_schedules_the_tick(self, app: ReplayGainAnalyzerApp) -> None:
        app._on_progress(3, 10, 1)
        fn, args = app._scheduled[0]
        assert fn == app._update_progress_ui
        assert args == (3, 10, 1)

    def test_the_tick_moves_the_bar_and_the_counters(
        self, app: ReplayGainAnalyzerApp
    ) -> None:
        app._update_progress_ui(4, 9, 1)
        assert app.progress.__setitem__.call_args_list[0] == (("maximum", 9),)
        assert app.progress.__setitem__.call_args_list[1] == (("value", 4),)
        app.stats_label.config.assert_called_once_with(text="Processed: 4 | Errors: 1")

    def test_a_tick_publishes_no_per_file_line(
        self, app: ReplayGainAnalyzerApp
    ) -> None:
        """This processor's progress payload has no line, so none is written."""
        app._update_progress_ui(1, 1, 0)
        app.file_listbox.insert.assert_not_called()

    def test_a_folder_line_carries_its_measurements(
        self, app: ReplayGainAnalyzerApp
    ) -> None:
        app._on_folder_complete(
            folder_path="/music",
            files_data=[],
            album_gain_str="-1.80 dB",
            album_peak_str="0.987654",
            tag_results=[
                (
                    {"name": "a.mp3", "lufs": -14.234},
                    "TAGGED",
                    "+2.10 dB",
                    "0.950000",
                )
            ],
            log_header="FOLDER: /music\n",
        )
        _flush(app.root)

        app.file_listbox.insert.assert_called_once_with(
            "end", "a.mp3 | LUFS -14.23 | Track +2.10 dB | Album -1.80 dB | TAGGED"
        )


# ── Shell seams ──────────────────────────────────────────────────────────


class TestShellSeams:
    """Help, View Log and Browse reach the shell's helpers."""

    def test_browse_folder_calls_helper(self) -> None:
        app = object.__new__(ReplayGainAnalyzerApp)
        app.folder_path = MagicMock()
        app._browse_folder_standard = MagicMock()
        app._browse_folder()
        app._browse_folder_standard.assert_called_once()

    def test_open_help_opens_the_tools_guide(self) -> None:
        app = object.__new__(ReplayGainAnalyzerApp)
        app._open_help_standard = MagicMock()
        app._open_help()
        app._open_help_standard.assert_called_once_with(
            "ReplayGain_Analyzer_User_Guide.docx"
        )

    def test_open_log_calls_helper(self) -> None:
        app = object.__new__(ReplayGainAnalyzerApp)
        app._open_log_standard = MagicMock()
        app._open_log()
        app._open_log_standard.assert_called_once()

    def test_on_error_shows_error_and_reenables_button(self) -> None:
        """The error seam is the shell's; this window inherits it."""
        app = object.__new__(ReplayGainAnalyzerApp)
        app.start_btn = MagicMock()
        with patch("audio_suite_shared.suite_app.messagebox") as mock_mb:
            app._on_error("something broke")
        mock_mb.showerror.assert_called_once_with("Error", "something broke")
        app.start_btn.config.assert_called_once_with(state="normal")


# ── Run Controls panel wiring ────────────────────────────────────────────
# Shell instances via object.__new__ + MagicMock (AGENTS.md GUI pattern).


def _make_shell_app() -> ReplayGainAnalyzerApp:
    """Build a ReplayGainAnalyzerApp shell with mock attributes."""
    app = object.__new__(ReplayGainAnalyzerApp)
    app.root = MagicMock()
    app.folder_path = MagicMock()
    app.run_mode = MagicMock()
    app.target_lufs = MagicMock()
    app.auto_end = False
    app.auto_start_var = MagicMock()
    app.auto_end_var = MagicMock()
    app.clear_logs_var = MagicMock()
    app.parallel_var = MagicMock()
    app.apply_lossless_gain_var = MagicMock()
    app.recursive = MagicMock()
    app.tag_mode = MagicMock()
    return app


class TestApplyCliArgsDriven:
    """A driver launch populates the Run Controls values before applying."""

    def _run(self, parsed, driven=True):
        app = _make_shell_app()
        handler = MagicMock()
        handler.apply_cli_args.return_value = False
        handler_cls = MagicMock(return_value=handler)
        with (
            patch("replaygain_analyzer.utils.cli_args.parse", return_value=parsed),
            patch(
                "replaygain_analyzer.utils.cli_args.was_launched_from_driver",
                return_value=driven,
            ),
            patch(
                "replaygain_analyzer.app.UniversalCLIHandler",
                handler_cls,
            ),
        ):
            app._apply_cli_args()
        return app, handler

    def test_inherited_values_applied_to_panel_vars(self):
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs

        app, _ = self._run(
            ReplayGainArgs(
                folder_path="D:/Music",
                live_mode=True,
                auto_start=True,
                auto_end=True,
                clear_logs=True,
                parallel_run=True,
                apply_lossless_gain=True,
                apply_lossless_gain_given=True,
                recursive_given=True,
                tag_mode_given=True,
            )
        )
        app.run_mode.set.assert_called_once_with("Live Update")
        app.auto_start_var.set.assert_called_once_with(True)
        app.auto_end_var.set.assert_called_once_with(True)
        app.clear_logs_var.set.assert_called_once_with(True)
        app.parallel_var.set.assert_called_once_with(True)
        app.apply_lossless_gain_var.set.assert_called_once_with(True)
        app.recursive.set.assert_called_once_with(False)
        app.tag_mode.set.assert_called_once_with("Auto")

    def test_inherited_tag_mode_is_shown_as_a_label(self):
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs

        app, _ = self._run(
            ReplayGainArgs(folder_path="D:/Music", tag_mode="r128", tag_mode_given=True)
        )

        app.tag_mode.set.assert_called_once_with("R128")

    def test_handler_invoked_with_folder(self):
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs

        parsed = ReplayGainArgs(folder_path="D:/Music")
        app, handler = self._run(parsed)
        handler.apply_cli_args.assert_called_once_with(
            parsed,
            folder_var=app.folder_path,
            auto_start_func=app.start_processing,
            apply_app_specific=False,
        )

    def test_inherited_target_lufs_is_applied_only_when_given(self):
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs

        app, _ = self._run(
            ReplayGainArgs(
                folder_path="D:/Music",
                target_lufs=-14.0,
                target_lufs_given=True,
            )
        )
        app.target_lufs.set.assert_called_once_with("-14.0")

    def test_fallback_target_lufs_is_not_written_over_the_saved_value(self):
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs

        app, _ = self._run(ReplayGainArgs(folder_path="D:/Music"))

        app.target_lufs.set.assert_not_called()
        app.apply_lossless_gain_var.set.assert_not_called()
        app.recursive.set.assert_not_called()
        app.tag_mode.set.assert_not_called()

    def test_auto_start_schedules_processing(self):
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs

        app = _make_shell_app()
        handler = MagicMock()
        handler.apply_cli_args.return_value = True
        handler_cls = MagicMock(return_value=handler)
        with (
            patch(
                "replaygain_analyzer.utils.cli_args.parse",
                return_value=ReplayGainArgs(folder_path="D:/Music"),
            ),
            patch(
                "replaygain_analyzer.utils.cli_args.was_launched_from_driver",
                return_value=True,
            ),
            patch("replaygain_analyzer.app.UniversalCLIHandler", handler_cls),
        ):
            app._apply_cli_args()

        after_delays = [call.args[0] for call in app.root.after.call_args_list]
        assert 1500 in after_delays


class TestApplyCliArgsStandalone:
    """Standalone start: defaults applied, no handler/after scheduling."""

    def test_defaults_applied_to_panel_vars(self):
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs

        app = _make_shell_app()
        handler_cls = MagicMock()
        with (
            patch(
                "replaygain_analyzer.utils.cli_args.parse",
                return_value=ReplayGainArgs(),
            ),
            patch(
                "replaygain_analyzer.utils.cli_args.was_launched_from_driver",
                return_value=False,
            ),
            patch("replaygain_analyzer.app.UniversalCLIHandler", handler_cls),
        ):
            app._apply_cli_args()

        app.run_mode.set.assert_called_once_with("Dry Run")
        app.auto_start_var.set.assert_called_once_with(False)
        app.auto_end_var.set.assert_called_once_with(False)
        app.clear_logs_var.set.assert_called_once_with(False)
        app.parallel_var.set.assert_called_once_with(False)
        app.apply_lossless_gain_var.set.assert_not_called()
        app.tag_mode.set.assert_not_called()
        app.target_lufs.set.assert_not_called()

    def test_no_handler_or_scheduling_without_folder(self):
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs

        app = _make_shell_app()
        handler_cls = MagicMock()
        with (
            patch(
                "replaygain_analyzer.utils.cli_args.parse",
                return_value=ReplayGainArgs(),
            ),
            patch(
                "replaygain_analyzer.utils.cli_args.was_launched_from_driver",
                return_value=False,
            ),
            patch("replaygain_analyzer.app.UniversalCLIHandler", handler_cls),
        ):
            app._apply_cli_args()

        app.run_mode.set.assert_called_once_with("Dry Run")
        handler_cls.return_value.apply_cli_args.assert_not_called()
        app.root.after.assert_not_called()


# ── start_processing validation and the run snapshot ─────────────────────


def _make_processing_app() -> ReplayGainAnalyzerApp:
    """Build a minimal app for start_processing tests."""
    app = object.__new__(ReplayGainAnalyzerApp)
    app.root = MagicMock()
    app.folder_path = MagicMock()
    app.start_btn = MagicMock()
    app.file_listbox = MagicMock()
    app.notebook = MagicMock()
    app.overall_status = MagicMock()
    app.progress = MagicMock()
    app.stats_label = MagicMock()
    app.processing_frame = MagicMock()
    app.run_mode = MagicMock()
    app.run_mode.get.return_value = "Dry Run"
    app.target_lufs = MagicMock()
    app.target_lufs.get.return_value = "-16.0"
    app.apply_lossless_gain_var = MagicMock()
    app.apply_lossless_gain_var.get.return_value = False
    app.recursive = MagicMock()
    app.recursive.get.return_value = False
    app.tag_mode = MagicMock()
    app.tag_mode.get.return_value = "Auto"
    return app


class TestStartProcessingValidation:
    """start_processing() validates the folder and the target before a run."""

    @pytest.fixture(autouse=True)
    def _answer_the_folder_claim(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """These cases validate input; the folder lock is another suite's subject.

        The worker is stubbed here, so nothing would reach the release that
        gives a claimed folder back: the real claim would hold ``/music`` for
        the rest of this process and refuse the next case in this class.
        """
        monkeypatch.setattr(
            suite_app.SuiteApp, "claim_folder_run", MagicMock(return_value=True)
        )

    def test_empty_folder_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "   "
        with patch("replaygain_analyzer.app.messagebox") as mock_mb:
            app.start_processing()
        mock_mb.showerror.assert_called_once_with(
            "No Directory Selected",
            "Please select a music directory containing audio files.",
        )
        app.start_btn.config.assert_not_called()

    def test_nonexistent_folder_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/no/such/dir"
        with (
            patch("replaygain_analyzer.app.os.path.exists", return_value=False),
            patch("replaygain_analyzer.app.messagebox") as mock_mb,
        ):
            app.start_processing()
        mock_mb.showerror.assert_called_once()
        assert "does not exist" in mock_mb.showerror.call_args[0][1]

    def test_not_a_directory_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/some/file.mp3"
        with (
            patch("replaygain_analyzer.app.os.path.exists", return_value=True),
            patch("replaygain_analyzer.app.os.path.isdir", return_value=False),
            patch("replaygain_analyzer.app.messagebox") as mock_mb,
        ):
            app.start_processing()
        mock_mb.showerror.assert_called_once()
        assert "not a valid directory" in mock_mb.showerror.call_args[0][1]

    def test_no_audio_files_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/empty/dir"
        with (
            patch("replaygain_analyzer.app.os.path.exists", return_value=True),
            patch("replaygain_analyzer.app.os.path.isdir", return_value=True),
            patch("replaygain_analyzer.app.find_audio_files", return_value=[]),
            patch("replaygain_analyzer.app.messagebox") as mock_mb,
        ):
            app.start_processing()
        mock_mb.showerror.assert_called_once()
        assert "No supported audio files" in mock_mb.showerror.call_args[0][1]

    def test_an_out_of_range_target_shows_error(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/music"
        app.target_lufs.get.return_value = "-100"
        with (
            patch("replaygain_analyzer.app.os.path.exists", return_value=True),
            patch("replaygain_analyzer.app.os.path.isdir", return_value=True),
            patch("replaygain_analyzer.app.find_audio_files", return_value=["a.mp3"]),
            patch("replaygain_analyzer.app.messagebox") as mock_mb,
        ):
            app.start_processing()
        mock_mb.showerror.assert_called_once()
        assert mock_mb.showerror.call_args[0][0] == "Invalid LUFS Target"

    def test_success_snapshots_the_run_inputs(self) -> None:
        """The worker must never call .get() on a Tk variable."""
        app = _make_processing_app()
        app.folder_path.get.return_value = "/music"
        app.run_mode.get.return_value = "Live Update"
        app.target_lufs.get.return_value = "-14.0"
        app.apply_lossless_gain_var.get.return_value = True
        with (
            patch("replaygain_analyzer.app.os.path.exists", return_value=True),
            patch("replaygain_analyzer.app.os.path.isdir", return_value=True),
            patch("replaygain_analyzer.app.find_audio_files", return_value=["a.mp3"]),
            patch("replaygain_analyzer.app.suite_config.save_value"),
            patch("replaygain_analyzer.app.threading.Thread"),
        ):
            app.start_processing()

        assert app._run_path == "/music"
        assert app._run_mode == "Live Update"
        assert app._run_target_lufs == -14.0
        assert app._run_apply_lossless_gain is True
        assert app._run_recursive is False
        assert app._run_tag_mode == "auto"

    def test_success_snapshots_the_r128_tag_mode(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/music"
        app.tag_mode.get.return_value = "R128"
        with (
            patch("replaygain_analyzer.app.os.path.exists", return_value=True),
            patch("replaygain_analyzer.app.os.path.isdir", return_value=True),
            patch("replaygain_analyzer.app.find_audio_files", return_value=["a.opus"]),
            patch("replaygain_analyzer.app.suite_config.save_value"),
            patch("replaygain_analyzer.app.threading.Thread"),
        ):
            app.start_processing()

        assert app._run_tag_mode == "r128"

    def test_start_processing_does_not_save_preferences(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/music"
        with (
            patch("replaygain_analyzer.app.os.path.exists", return_value=True),
            patch("replaygain_analyzer.app.os.path.isdir", return_value=True),
            patch("replaygain_analyzer.app.find_audio_files", return_value=["a.mp3"]),
            patch("replaygain_analyzer.app.suite_config.save_value") as save_value,
            patch("replaygain_analyzer.app.threading.Thread"),
        ):
            app.start_processing()

        save_value.assert_not_called()

    def test_success_resets_the_processing_tab(self) -> None:
        app = _make_processing_app()
        app.folder_path.get.return_value = "/music"
        with (
            patch("replaygain_analyzer.app.os.path.exists", return_value=True),
            patch("replaygain_analyzer.app.os.path.isdir", return_value=True),
            patch("replaygain_analyzer.app.find_audio_files", return_value=["a.mp3"]),
            patch("replaygain_analyzer.app.suite_config.save_value"),
            patch("replaygain_analyzer.app.threading.Thread") as mock_thread,
        ):
            app.start_processing()

        app.start_btn.config.assert_called_once_with(state="disabled")
        app.file_listbox.delete.assert_called_once_with(0, "end")
        app.notebook.select.assert_called_once_with(app.processing_frame)
        app.overall_status.set.assert_called_once_with("Analyzing ReplayGain values...")
        mock_thread.assert_called_once()
        assert mock_thread.call_args[1]["daemon"] is True
        assert mock_thread.call_args[1]["target"] == app._run


# ── Shared preferences and run-only CLI overrides (W3-2) ─────────────────


class TestSharedPreferencesAndCliWiring:
    """Changed in 4.1.0: W3-2 shares the four settings and keeps overrides run-only."""

    @staticmethod
    def _snapshot(cfg_path: Path) -> dict[str, Any]:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        data.pop("last_directory", None)
        data.pop("replaygain_analyzer_window", None)
        return data

    @staticmethod
    def _pinned_app(app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch) -> Any:
        from replaygain_analyzer.app import ReplayGainAnalyzerApp

        monkeypatch.setattr(
            "replaygain_analyzer.app.suite_config.load_last_directory", lambda: ""
        )
        monkeypatch.setattr(sys, "argv", ["replaygain_analyzer"])
        return ReplayGainAnalyzerApp(app_root)

    def test_window_opens_on_all_saved_preferences(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        replaygain_config.save_recursive(True)
        replaygain_config.save_target_lufs("-23.0")
        replaygain_config.save_tag_mode("r128")
        replaygain_config.save_apply_lossless_gain(True)
        before = self._snapshot(isolated_preferences)

        app = self._pinned_app(app_root, monkeypatch)

        assert app.recursive.get() is True
        assert app.target_lufs.get() == "-23.0"
        assert app.tag_mode.get() == "R128"
        assert app.apply_lossless_gain_var.get() is True
        assert self._snapshot(isolated_preferences) == before

    def test_folder_only_launch_keeps_saved_preferences_with_real_handler(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        replaygain_config.save_recursive(True)
        replaygain_config.save_target_lufs("-23.0")
        replaygain_config.save_tag_mode("replaygain")
        replaygain_config.save_apply_lossless_gain(True)
        before = self._snapshot(isolated_preferences)
        monkeypatch.setattr(
            "replaygain_analyzer.app.suite_config.load_last_directory", lambda: ""
        )
        monkeypatch.setattr(sys, "argv", ["replaygain_analyzer", str(tmp_path)])

        app = ReplayGainAnalyzerApp(app_root)
        app_root.update()

        assert app.folder_path.get() == str(tmp_path)
        assert app.recursive.get() is True
        assert app.target_lufs.get() == "-23.0"
        assert app.tag_mode.get() == "ReplayGain"
        assert app.apply_lossless_gain_var.get() is True
        assert self._snapshot(isolated_preferences) == before

    def test_cli_flags_override_run_without_saving_and_user_edits_persist(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        replaygain_config.save_recursive(False)
        replaygain_config.save_target_lufs("-16.0")
        replaygain_config.save_tag_mode("auto")
        replaygain_config.save_apply_lossless_gain(False)
        before = self._snapshot(isolated_preferences)
        monkeypatch.setattr(
            "replaygain_analyzer.app.suite_config.load_last_directory", lambda: ""
        )
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "replaygain_analyzer",
                str(tmp_path),
                "-14.0",
                "--dry",
                "--no-start",
                "--no-end",
                "--clear-logs",
                "--parallel-run",
                "--apply-gain",
                "--recursive",
                "--tag-mode",
                "r128",
            ],
        )

        app = ReplayGainAnalyzerApp(app_root)

        assert app.target_lufs.get() == "-14.0"
        assert app.apply_lossless_gain_var.get() is True
        assert app.recursive.get() is True
        assert app.tag_mode.get() == "R128"

        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:
            app_root.update()
            time.sleep(0.01)

        assert self._snapshot(isolated_preferences) == before

        app.target_lufs.set("-23.0")
        app.apply_lossless_gain_var.set(False)
        app.recursive.set(False)
        app.tag_mode.set("ReplayGain")
        app_root.update()

        assert replaygain_config.load_target_lufs() == "-23.0"
        assert replaygain_config.load_apply_lossless_gain() is False
        assert replaygain_config.load_recursive() is False
        assert replaygain_config.load_tag_mode() == "replaygain"

    def test_deferred_auto_start_keeps_explicit_cli_values_without_saving(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        replaygain_config.save_recursive(False)
        replaygain_config.save_target_lufs("-16.0")
        replaygain_config.save_tag_mode("auto")
        replaygain_config.save_apply_lossless_gain(False)
        _write_silent_wav(tmp_path)
        before = self._snapshot(isolated_preferences)
        monkeypatch.setattr(
            "replaygain_analyzer.app.suite_config.load_last_directory", lambda: ""
        )
        monkeypatch.setattr(
            suite_app.SuiteApp, "claim_folder_run", MagicMock(return_value=True)
        )
        showerror = MagicMock()
        monkeypatch.setattr("replaygain_analyzer.app.messagebox.showerror", showerror)
        fake_thread = MagicMock()
        monkeypatch.setattr("replaygain_analyzer.app.threading.Thread", fake_thread)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "replaygain_analyzer",
                str(tmp_path),
                "-14.0",
                "--dry",
                "--start",
                "--no-end",
                "--clear-logs",
                "--parallel-run",
                "--apply-gain",
                "--recursive",
                "--tag-mode",
                "r128",
            ],
        )

        app = ReplayGainAnalyzerApp(app_root)
        deadline = time.monotonic() + 1.9
        while time.monotonic() < deadline and fake_thread.call_count == 0:
            app_root.update()
            time.sleep(0.01)
        app_root.update()

        showerror.assert_not_called()
        assert fake_thread.call_count == 1
        assert app._run_target_lufs == -14.0
        assert app._run_apply_lossless_gain is True
        assert app._run_recursive is True
        assert app._run_tag_mode == "r128"
        assert self._snapshot(isolated_preferences) == before
