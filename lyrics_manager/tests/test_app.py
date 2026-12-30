# Changed in 3.2.0: the recursive scope's snapshot and report line (REC-2).
"""
tests/test_app.py — unit tests for LyricsManagerApp (GUI orchestrator).

Uses the ``object.__new__`` + ``MagicMock`` shell pattern (no real Tk display).
Module-level dependencies are patched on the ``lyrics_manager.app`` namespace.
Changed in 1.4.0: worker defaults are read from the shared function/constant.
Changed in 1.4.1: pins that a tool which overrides no summary hook gets exactly
the old completion summary, no extra rows (PLAN D109).
Changed in 2.0.0: adds the ``TestCompletionSeam`` cases driving
``run_fetch`` into the completion handler (PLAN D117).

Changed in 2.9.0: the _open_folder tests patch the shared helper (A1).

Changed in 2.9.0: the window composes ``SuiteApp``, so the shell's widget names
and ``_on_error`` replace the base's, the run mode is the ``_run_mode`` snapshot
and the presets are the shared ``ui_presets`` store (C1 stage 2).
Changed in 4.1.0: locks the shared preference lifecycle, given-only run-only
CLI overrides, run-start snapshot without saving and the shared slider
validation (W3-8).
"""

from __future__ import annotations

import json
import sys
import tkinter as tk
from pathlib import Path
from queue import Queue
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from audio_suite_shared.cli_dataclasses import LyricsArgs
from lyrics_manager.app import LyricsManagerApp


@pytest.fixture(autouse=True)
def _isolated_suite_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep preference reads and writes away from the developer's config."""
    import audio_suite_shared.suite_config as suite_config

    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _make_shell_app():
    """Build a LyricsManagerApp shell with mock attributes."""
    app = object.__new__(LyricsManagerApp)
    app.root = MagicMock()
    app.error_logger = MagicMock()
    app.folder_path = MagicMock()
    app.run_mode = MagicMock()
    app.provider = MagicMock()
    app.request_timeout = MagicMock()
    app.skip_existing = MagicMock()
    app.plain_fallback = MagicMock()
    app.recursive = MagicMock()
    app.parallel_mode = MagicMock()
    app.max_workers = MagicMock()
    app.auto_start_var = MagicMock()
    app.auto_end_var = MagicMock()
    app.clear_logs_var = MagicMock()
    app.parallel_var = MagicMock()
    app.auto_end = False
    app._run_mode = "Dry Run"
    app._dir_path = ""
    app.overall_status = MagicMock()
    app.progress = MagicMock()
    app.stats_label = MagicMock()
    app.file_listbox = MagicMock()
    app.completion_label = MagicMock()
    app.time_label = MagicMock()
    app.summary_label = MagicMock()
    app.start_btn = MagicMock()
    app.notebook = MagicMock()
    app.processing_frame = MagicMock()
    app.results_frame = MagicMock()
    app._safe_slot_vars = MagicMock()
    app.slot_queue = MagicMock()
    return app


class TestApplyCliArgsDriven:
    def _run(self, parsed):
        app = _make_shell_app()
        handler = MagicMock()
        handler.apply_cli_args.return_value = False
        handler_cls = MagicMock(return_value=handler)
        with (
            patch("lyrics_manager.utils.cli_args.parse", return_value=parsed),
            patch("lyrics_manager.app.UniversalCLIHandler", handler_cls),
        ):
            app._apply_cli_args()
        return app, handler, parsed

    def test_given_values_applied_to_panel_vars(self):
        app, _, _ = self._run(
            LyricsArgs(
                folder_path="D:/Music",
                live_mode=True,
                auto_start=True,
                auto_end=True,
                clear_logs=True,
                parallel_run=True,
                provider="lrclib",
                request_timeout=15.0,
                skip_existing=True,
                plain_fallback=True,
                parallel_mode=True,
                max_workers=3,
                recursive=True,
                mode_given=True,
                provider_given=True,
                request_timeout_given=True,
                skip_existing_given=True,
                plain_fallback_given=True,
                parallel_mode_given=True,
                max_workers_given=True,
                recursive_given=True,
            )
        )
        app.run_mode.set.assert_called_once_with("Live Update")
        app.auto_start_var.set.assert_called_once_with(True)
        app.auto_end_var.set.assert_called_once_with(True)
        app.clear_logs_var.set.assert_called_once_with(True)
        app.parallel_var.set.assert_called_once_with(True)
        app.provider.set.assert_called_once_with("lrclib")
        app.request_timeout.set.assert_called_once_with("15")
        app.skip_existing.set.assert_called_once_with(True)
        app.plain_fallback.set.assert_called_once_with(True)
        app.parallel_mode.set.assert_called_once_with(True)
        app.max_workers.set.assert_called_once_with(3)
        app.recursive.set.assert_called_once_with(True)
        assert app.auto_end is True

    def test_ungiven_options_keep_saved_values(self):
        app, _, _ = self._run(
            LyricsArgs(
                folder_path="D:/Music",
                provider="sidecar",
                provider_given=True,
            )
        )
        app.provider.set.assert_called_once_with("sidecar")
        for attr in (
            "run_mode",
            "request_timeout",
            "skip_existing",
            "plain_fallback",
            "parallel_mode",
            "max_workers",
            "recursive",
        ):
            getattr(app, attr).set.assert_not_called()
        app.auto_start_var.set.assert_called_once_with(False)
        app.auto_end_var.set.assert_called_once_with(False)
        app.clear_logs_var.set.assert_called_once_with(False)
        app.parallel_var.set.assert_called_once_with(False)

    def test_no_folder_applies_nothing(self):
        app = _make_shell_app()
        handler = MagicMock()
        handler_cls = MagicMock(return_value=handler)
        parsed = LyricsArgs(
            provider="sidecar",
            request_timeout=20.0,
            skip_existing=False,
            plain_fallback=False,
            provider_given=True,
            request_timeout_given=True,
            skip_existing_given=True,
            plain_fallback_given=True,
        )
        with (
            patch("lyrics_manager.utils.cli_args.parse", return_value=parsed),
            patch("lyrics_manager.app.UniversalCLIHandler", handler_cls),
        ):
            app._apply_cli_args()
        for attr in (
            "folder_path",
            "run_mode",
            "provider",
            "request_timeout",
            "skip_existing",
            "plain_fallback",
            "auto_start_var",
            "auto_end_var",
            "clear_logs_var",
            "parallel_var",
        ):
            getattr(app, attr).set.assert_not_called()
        handler.apply_cli_args.assert_not_called()
        app.root.after.assert_not_called()

    def test_handler_invoked_with_folder_and_auto_start(self):
        app, handler, parsed = self._run(LyricsArgs(folder_path="D:/Music"))
        handler.apply_cli_args.assert_called_once_with(
            parsed,
            folder_var=app.folder_path,
            auto_start_func=app.start_processing,
            apply_app_specific=False,
        )

    def test_auto_start_schedules_processing(self):
        app = _make_shell_app()
        handler = MagicMock()
        handler.apply_cli_args.return_value = True
        handler_cls = MagicMock(return_value=handler)
        with (
            patch(
                "lyrics_manager.utils.cli_args.parse",
                return_value=LyricsArgs(folder_path="D:/Music"),
            ),
            patch("lyrics_manager.app.UniversalCLIHandler", handler_cls),
        ):
            app._apply_cli_args()
        after_delays = [c.args[0] for c in app.root.after.call_args_list]
        assert 1500 in after_delays


class TestApplyCliArgsStandalone:
    def test_no_handler_or_scheduling_without_folder(self):
        app = _make_shell_app()
        handler = MagicMock()
        handler_cls = MagicMock(return_value=handler)
        with (
            patch("lyrics_manager.utils.cli_args.parse", return_value=LyricsArgs()),
            patch("lyrics_manager.app.UniversalCLIHandler", handler_cls),
        ):
            app._apply_cli_args()
        app.run_mode.set.assert_not_called()
        app.provider.set.assert_not_called()
        handler_cls.assert_not_called()
        app.root.after.assert_not_called()


class TestSimpleDelegates:
    def test_browse_folder_delegates_to_mixin(self):
        app = _make_shell_app()
        app._browse_folder_standard = MagicMock()
        app._browse_folder()
        app._browse_folder_standard.assert_called_once_with(
            title="Select Music Directory",
            path_variable=app.folder_path,
            save_last_dir=True,
        )

    def test_open_help_uses_guide_name(self):
        app = _make_shell_app()
        app._open_help_standard = MagicMock()
        app._open_help()
        app._open_help_standard.assert_called_once_with(
            "Lyrics_Manager_User_Guide.docx"
        )

    def test_open_log_delegates_to_mixin(self):
        app = _make_shell_app()
        app._open_log_standard = MagicMock()
        app._open_log()
        app._open_log_standard.assert_called_once()

    def test_open_folder_opens_existing_path(self, tmp_path: Path):
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        with patch(
            "audio_suite_shared.ui_helpers.platform_utils.open_path"
        ) as open_path:
            app._open_folder()
        open_path.assert_called_once_with(str(tmp_path))

    def test_open_folder_shows_info_when_missing(self):
        app = _make_shell_app()
        app.folder_path.get.return_value = ""
        with patch("audio_suite_shared.ui_helpers.messagebox.showinfo") as showinfo:
            app._open_folder()
        showinfo.assert_called_once()


class TestStartProcessingValidation:
    def test_no_folder_selected(self):
        app = _make_shell_app()
        app.folder_path.get.return_value = ""
        with patch("lyrics_manager.app.messagebox.showerror") as showerror:
            app.start_processing()
        assert "No Directory Selected" in str(showerror.call_args)

    def test_nonexistent_folder(self, tmp_path: Path):
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path / "missing")
        with patch("lyrics_manager.app.messagebox.showerror") as showerror:
            app.start_processing()
        assert "Directory Not Found" in str(showerror.call_args)

    def test_file_instead_of_directory(self, tmp_path: Path):
        f = tmp_path / "file.txt"
        f.write_text("x", encoding="utf-8")
        app = _make_shell_app()
        app.folder_path.get.return_value = str(f)
        with patch("lyrics_manager.app.messagebox.showerror") as showerror:
            app.start_processing()
        assert "Invalid Directory" in str(showerror.call_args)

    def test_no_audio_files(self, tmp_path: Path):
        (tmp_path / "readme.txt").write_text("x", encoding="utf-8")
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        with (
            patch("lyrics_manager.app.is_supported_format", return_value=False),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
        ):
            app.start_processing()
        assert "No Audio Files" in str(showerror.call_args)

    def test_empty_provider_rejected(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.provider.get.return_value = ""
        with (
            patch("lyrics_manager.app.is_supported_format", return_value=True),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
        ):
            app.start_processing()
        assert "No Lyric Source" in str(showerror.call_args)

    def test_unknown_provider_rejected(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.provider.get.return_value = "nope"
        from lyrics_manager.core.providers import LyricProviderError

        with (
            patch("lyrics_manager.app.is_supported_format", return_value=True),
            patch(
                "lyrics_manager.app.get_provider",
                side_effect=LyricProviderError("Unknown lyric provider: nope"),
            ),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
        ):
            app.start_processing()
        assert "Unknown Lyric Source" in str(showerror.call_args)

    def test_invalid_timeout(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.provider.get.return_value = "lrclib"
        app.request_timeout.get.return_value = "abc"
        with (
            patch("lyrics_manager.app.is_supported_format", return_value=True),
            patch("lyrics_manager.app.get_provider"),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
        ):
            app.start_processing()
        assert "Invalid Timeout" in str(showerror.call_args)

    def test_nonpositive_timeout(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.provider.get.return_value = "lrclib"
        app.request_timeout.get.return_value = "0"
        with (
            patch("lyrics_manager.app.is_supported_format", return_value=True),
            patch("lyrics_manager.app.get_provider"),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
        ):
            app.start_processing()
        assert "between 1 and 60" in str(showerror.call_args)

    def test_off_step_timeout_rejected(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.provider.get.return_value = "lrclib"
        app.request_timeout.get.return_value = "15.5"
        with (
            patch("lyrics_manager.app.is_supported_format", return_value=True),
            patch("lyrics_manager.app.get_provider"),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
        ):
            app.start_processing()
        assert "steps of 1" in str(showerror.call_args)

    def test_zero_workers_rejected(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.provider.get.return_value = "lrclib"
        app.request_timeout.get.return_value = "10"
        app.max_workers.get.return_value = 0
        with (
            patch("lyrics_manager.app.is_supported_format", return_value=True),
            patch("lyrics_manager.app.get_provider"),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
        ):
            app.start_processing()
        assert "Invalid Workers" in str(showerror.call_args)
        assert "between 1 and 8" in str(showerror.call_args)

    def test_workers_above_the_shared_ceiling_rejected(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.provider.get.return_value = "lrclib"
        app.request_timeout.get.return_value = "10"
        app.max_workers.get.return_value = 9
        with (
            patch("lyrics_manager.app.is_supported_format", return_value=True),
            patch("lyrics_manager.app.get_provider"),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
        ):
            app.start_processing()
        assert "Invalid Workers" in str(showerror.call_args)
        assert "between 1 and 8" in str(showerror.call_args)


class TestStartProcessingSuccess:
    def _valid_app(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.run_mode.get.return_value = "Dry Run"
        app.provider.get.return_value = "lrclib"
        app.request_timeout.get.return_value = "10"
        app.skip_existing.get.return_value = True
        app.plain_fallback.get.return_value = True
        app.parallel_mode.get.return_value = False
        app.max_workers.get.return_value = 4
        return app

    def test_run_start_saves_nothing(self, tmp_path: Path):
        from contextlib import ExitStack

        app = self._valid_app(tmp_path)
        with ExitStack() as stack:
            stack.enter_context(
                patch("lyrics_manager.app.is_supported_format", return_value=True)
            )
            stack.enter_context(patch("lyrics_manager.app.get_provider"))
            save = stack.enter_context(
                patch("lyrics_manager.app._suite_config.save_value")
            )
            stack.enter_context(patch("lyrics_manager.app.threading.Thread"))
            stack.enter_context(patch("lyrics_manager.app.logger"))
            app.start_processing()
        save.assert_not_called()

    def test_spawns_background_thread(self, tmp_path: Path):
        from contextlib import ExitStack

        app = self._valid_app(tmp_path)
        with ExitStack() as stack:
            stack.enter_context(
                patch("lyrics_manager.app.is_supported_format", return_value=True)
            )
            stack.enter_context(patch("lyrics_manager.app.get_provider"))
            stack.enter_context(patch("lyrics_manager.app._suite_config.save_value"))
            thread_cls = stack.enter_context(
                patch("lyrics_manager.app.threading.Thread")
            )
            stack.enter_context(patch("lyrics_manager.app.logger"))
            app.start_processing()
        thread_cls.assert_called_once()
        kwargs = thread_cls.call_args.kwargs
        assert kwargs["target"] == app._run_fetch
        args = kwargs["args"]
        assert args[0] == str(tmp_path)
        assert args[1] is True  # Dry Run
        assert args[2] == "lrclib"
        thread_cls.return_value.start.assert_called_once()
        app.start_btn.config.assert_called_once_with(state="disabled")

    def test_selects_processing_tab_and_sets_status(self, tmp_path: Path):
        from contextlib import ExitStack

        app = self._valid_app(tmp_path)
        with ExitStack() as stack:
            stack.enter_context(
                patch("lyrics_manager.app.is_supported_format", return_value=True)
            )
            stack.enter_context(patch("lyrics_manager.app.get_provider"))
            stack.enter_context(patch("lyrics_manager.app._suite_config.save_value"))
            stack.enter_context(patch("lyrics_manager.app.threading.Thread"))
            stack.enter_context(patch("lyrics_manager.app.logger"))
            app.start_processing()
        app.notebook.select.assert_called_once_with(app.processing_frame)
        app.overall_status.set.assert_called_once_with("Looking up lyrics...")


class TestTypedWorkersAboveTheSlotGrid:
    """A typed count above the grid is capped before it reaches the pool (D66)."""

    def _app_above_the_grid(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.run_mode.get.return_value = "Dry Run"
        app.provider.get.return_value = "lrclib"
        app.request_timeout.get.return_value = "10"
        app.skip_existing.get.return_value = True
        app.plain_fallback.get.return_value = True
        app.parallel_mode.get.return_value = False
        app.max_workers.get.return_value = 4
        app._safe_slot_vars = [MagicMock(), MagicMock()]
        return app

    def test_start_processing_caps_and_warns_without_saving(self, tmp_path: Path):
        from contextlib import ExitStack

        app = self._app_above_the_grid(tmp_path)
        with ExitStack() as stack:
            stack.enter_context(
                patch("lyrics_manager.app.is_supported_format", return_value=True)
            )
            stack.enter_context(patch("lyrics_manager.app.get_provider"))
            save = stack.enter_context(
                patch("lyrics_manager.app._suite_config.save_value")
            )
            thread_cls = stack.enter_context(
                patch("lyrics_manager.app.threading.Thread")
            )
            stack.enter_context(patch("lyrics_manager.app.logger"))
            dialogs = stack.enter_context(
                patch("audio_suite_shared.ui_common.messagebox")
            )
            app.start_processing()

        dialogs.showwarning.assert_called_once()
        app.max_workers.set.assert_not_called()
        save.assert_not_called()
        assert thread_cls.call_args.kwargs["args"][7] == 2

    def test_run_fetch_caps_workers_set_outside_start_processing(self, tmp_path: Path):
        app = _make_shell_app()
        app.root.after = MagicMock()
        app._safe_slot_vars = [MagicMock(), MagicMock()]
        with (
            patch("lyrics_manager.app.file_processor.run_fetch") as run_fetch,
            patch("lyrics_manager.app.active_batch"),
        ):
            app._run_fetch(
                dir_path=str(tmp_path),
                is_dry_run=True,
                provider_name="lrclib",
                request_timeout=10.0,
                skip_existing=True,
                plain_fallback=True,
                max_workers=12,
            )
        assert run_fetch.call_args.kwargs["max_workers"] == 2


class TestRunFetch:
    def test_uses_dry_run_log_name(self, tmp_path: Path):
        app = _make_shell_app()
        app.root.after = MagicMock()
        with (
            patch("lyrics_manager.app.file_processor.run_fetch") as run_fetch,
            patch("lyrics_manager.app.active_batch"),
        ):
            app._run_fetch(
                dir_path=str(tmp_path),
                is_dry_run=True,
                provider_name="lrclib",
                request_timeout=10.0,
                skip_existing=True,
                plain_fallback=True,
            )
        assert app._log_path == str(tmp_path / "lyrics_dry_run_log.txt")
        call = run_fetch.call_args
        assert call.kwargs["dir_path"] == str(tmp_path)
        assert call.kwargs["provider_name"] == "lrclib"
        assert call.kwargs["request_timeout"] == 10.0
        assert call.kwargs["parallel_mode"] is False

    def test_uses_live_log_name(self, tmp_path: Path):
        app = _make_shell_app()
        app.root.after = MagicMock()
        with (
            patch("lyrics_manager.app.file_processor.run_fetch"),
            patch("lyrics_manager.app.active_batch"),
        ):
            app._run_fetch(
                dir_path=str(tmp_path),
                is_dry_run=False,
                provider_name="lrclib",
                request_timeout=10.0,
                skip_existing=True,
                plain_fallback=True,
            )
        assert app._log_path == str(tmp_path / "lyrics_sync_log.txt")


class TestOnComplete:
    def test_writes_log_and_schedules_ui_update(self, tmp_path: Path):
        app = _make_shell_app()
        app.root.after = MagicMock()
        app._log_path = str(tmp_path / "log.txt")
        app._on_complete(
            header=["HEADER\n"],
            total=5,
            processed=4,
            skipped=3,
            errors=1,
            duration_secs=90.5,
            log_entries=["entry1\n"],
        )
        text = (tmp_path / "log.txt").read_text(encoding="utf-8")
        assert "HEADER\n" in text
        assert "entry1\n" in text
        assert "SUMMARY:" in text
        assert "Tagged/Updated: 0" in text  # processed(4) - skipped(3) - errors(1)
        app.root.after.assert_called_once()
        callback = app.root.after.call_args.args[1]
        assert callback == app._update_ui_on_complete

    def test_unwritable_log_does_not_raise(self, tmp_path: Path, caplog):
        import logging

        app = _make_shell_app()
        app.root.after = MagicMock()
        blocked = tmp_path / "blocked"  # writing over a directory raises OSError
        blocked.mkdir()
        app._log_path = str(blocked)
        with caplog.at_level(logging.ERROR, logger="lyrics_manager.app"):
            app._on_complete(
                header=[],
                total=1,
                processed=1,
                skipped=0,
                errors=0,
                duration_secs=1.0,
                log_entries=[],
            )
        assert caplog.records
        app.root.after.assert_called_once()


class TestUpdateUiOnComplete:
    def test_labels_update_and_tab_switched(self):
        app = _make_shell_app()
        app._run_mode = "Live Update"
        app._update_ui_on_complete(5, 4, 0, 1, 30.0)
        # The shell renders the finished run on the Tk thread; run it now.
        args = app.root.after.call_args.args
        args[1](*args[2:])
        app.time_label.config.assert_called_once()
        app.summary_label.config.assert_called_once()
        text = str(app.summary_label.config.call_args)
        assert "Total: 5 files" in text
        app.completion_label.config.assert_called_once_with(
            text="Lyrics Tagging Complete!"
        )
        app.notebook.select.assert_called_once_with(app.results_frame)
        app.start_btn.config.assert_called_once_with(state="normal")

    def test_the_summary_has_no_rows_beyond_the_counters(self):
        """This window adds nothing to the run summary (D109)."""
        app = _make_shell_app()
        app._run_mode = "Dry Run"
        app._update_ui_on_complete(5, 4, 0, 1, 30.0)

        text = app.summary_label.config.call_args.kwargs["text"]
        assert text.splitlines() == [
            "Total: 5 files",
            "Tagged/Updated: 4",
            "Skipped: 0",
            "Errors: 1",
        ]

    def test_auto_end_destroys_window(self):
        app = _make_shell_app()
        app.auto_end = True
        app._update_ui_on_complete(1, 1, 0, 0, 0.0)
        saved = [c.args for c in app.root.after.call_args_list]
        assert any(args[0] == 2000 and args[1] == app.root.destroy for args in saved)


class TestPresets:
    def test_collect_settings(self):
        app = _make_shell_app()
        app.provider.get.return_value = "lrclib"
        app.request_timeout.get.return_value = "15"
        app.skip_existing.get.return_value = True
        app.plain_fallback.get.return_value = False
        app.parallel_mode.get.return_value = True
        app.max_workers.get.return_value = 6
        app.recursive.get.return_value = True
        app.run_mode.get.return_value = "Dry Run"
        settings = app._collect_settings()
        assert settings["provider"] == "lrclib"
        assert settings["request_timeout"] == "15"
        assert settings["max_workers"] == 6
        assert settings["recursive"] is True

    def test_apply_preset_sets_vars(self):
        app = _make_shell_app()
        app._apply_preset(
            {
                "provider": "lrclib",
                "request_timeout": "20",
                "skip_existing": False,
                "plain_fallback": True,
                "parallel_mode": True,
                "max_workers": 8,
                "recursive": True,
                "run_mode": "Live Update",
            }
        )
        app.provider.set.assert_called_once_with("lrclib")
        app.request_timeout.set.assert_called_once_with("20")
        app.skip_existing.set.assert_called_once_with(False)
        app.plain_fallback.set.assert_called_once_with(True)
        app.max_workers.set.assert_called_once_with(8)
        app.recursive.set.assert_called_once_with(True)

    def test_preset_selected_loads_the_stored_settings(self):
        app = _make_shell_app()
        app._apply_preset = MagicMock()
        settings = {"provider": "lrclib", "max_workers": 4}
        with patch(
            "audio_suite_shared.suite_app.load_tool_preset", return_value=settings
        ) as load:
            app.use_preset("My Preset")
        load.assert_called_once_with("lyrics", "My Preset")
        app._apply_preset.assert_called_once_with(settings)

    def test_preset_selected_ignores_a_missing_preset(self):
        app = _make_shell_app()
        app._apply_preset = MagicMock()
        with patch("audio_suite_shared.suite_app.load_tool_preset", return_value=None):
            app.use_preset("Broken")  # must not raise
        app._apply_preset.assert_not_called()

    def test_save_current_as_preset_stores_the_settings(self):
        app = _make_shell_app()
        app._collect_settings = MagicMock(return_value={"provider": "lrclib"})
        app._refresh_preset_list = MagicMock()
        with patch("audio_suite_shared.suite_app.save_tool_preset") as save:
            app.store_preset("Night Mix")
        save.assert_called_once_with("lyrics", "Night Mix", {"provider": "lrclib"})
        app._refresh_preset_list.assert_called_once()

    def test_delete_preset_unlists_it(self):
        app = _make_shell_app()
        app._refresh_preset_list = MagicMock()
        with patch("audio_suite_shared.suite_app.delete_tool_preset") as delete:
            app.remove_preset("Old")
        delete.assert_called_once_with("lyrics", "Old")
        app._refresh_preset_list.assert_called_once()


class TestErrorPaths:
    def test_on_error_shows_the_dialog_and_reenables_start(self):
        """The shell owns this seam: one message, then the button comes back."""
        app = _make_shell_app()
        with patch("audio_suite_shared.suite_app.messagebox.showerror") as showerror:
            app._on_error("boom")
        showerror.assert_called_once_with("Error", "boom")
        app.start_btn.config.assert_called_once_with(state="normal")


class TestConstruction:
    """__init__ + _build_ui wired together on a real (hidden) Tk root.

    Every external touchpoint (bootstrap, CLI handshake, config file) is
    isolated; the UI tabs themselves are built for real so wiring mistakes
    surface here instead of only at launch.
    """

    @staticmethod
    def _build(root, *, last_dir: str = ""):
        from contextlib import ExitStack

        before = set(root.winfo_children())
        with ExitStack() as stack:
            stack.enter_context(
                patch(
                    "audio_suite_shared.suite_app.bootstrap_tool_app",
                    return_value=(MagicMock(), None),
                )
            )
            stack.enter_context(
                patch(
                    "lyrics_manager.utils.cli_args.was_launched_from_driver",
                    return_value=False,
                )
            )
            stack.enter_context(
                patch(
                    "lyrics_manager.utils.cli_args.parse",
                    return_value=LyricsArgs(),
                )
            )
            stack.enter_context(
                patch(
                    "lyrics_manager.app._suite_config.load_value",
                    side_effect=lambda key, default=None: default,
                )
            )
            stack.enter_context(
                patch(
                    "lyrics_manager.app._suite_config.load_last_directory",
                    return_value=last_dir,
                )
            )
            app = LyricsManagerApp(root)
        return app, before

    def test_variables_initialised_from_config_defaults(self, root):
        app, before = self._build(root)
        try:
            assert app.provider.get() == "lrclib"
            assert app.request_timeout.get() == "10"
            assert app.parallel_mode.get() is False
            from audio_suite_shared.constants import default_max_workers

            assert app.max_workers.get() == default_max_workers()
            assert app.skip_existing.get() is True
            assert app.plain_fallback.get() is True
            assert app.recursive.get() is False
            assert app.run_mode.get() == "Dry Run"
        finally:
            for w in set(root.winfo_children()) - before:
                w.destroy()

    def test_slot_pool_and_preset_wiring(self, root):
        app, before = self._build(root)
        try:
            from audio_suite_shared.constants import DEFAULT_MAX_WORKERS

            assert app.slot_queue.qsize() == DEFAULT_MAX_WORKERS
            assert [v.get() for v in app.slot_vars] == ["IDLE"] * DEFAULT_MAX_WORKERS
            assert app._refresh_preset_list is not None
            assert app.start_btn is not None
            assert app.overall_status is not None
            assert app.notebook.index("end") == 3
        finally:
            for w in set(root.winfo_children()) - before:
                w.destroy()

    def test_no_cli_folder_restores_last_used_directory(self, root):
        app, before = self._build(root, last_dir="D:/Music")
        try:
            assert app.folder_path.get() == "D:/Music"
        finally:
            for w in set(root.winfo_children()) - before:
                w.destroy()

    def test_standalone_launch_is_not_driver_locked(self, root):
        app, before = self._build(root)
        try:
            assert app._launched_from_driver is False
        finally:
            for w in set(root.winfo_children()) - before:
                w.destroy()


class TestStartProcessingPermissionAndFallthrough:
    def test_permission_error_reading_folder_shows_access_denied(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        with (
            patch(
                "lyrics_manager.app.os.listdir",
                side_effect=PermissionError("no permission"),
            ),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
        ):
            app.start_processing()
        assert "Access Denied" in str(showerror.call_args)
        showerror.assert_called_once()

    def test_unexpected_error_falls_through_to_validation_dialog(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        with (
            patch(
                "lyrics_manager.app.os.listdir",
                side_effect=RuntimeError("boom"),
            ),
            patch("lyrics_manager.app.messagebox.showerror") as showerror,
            patch("lyrics_manager.app.logger"),
        ):
            app.start_processing()
        assert "Validation Error" in str(showerror.call_args)
        showerror.assert_called_once()


# ---------------------------------------------------------------------------
# Completion seam: the processor payload must reach the handler _run_fetch
# binds and land in the report the run writes.
# ---------------------------------------------------------------------------

_HEADER = ["LYRIC LOOKUP REPORT\n"]


def _completion_shell(tmp_path: Path) -> LyricsManagerApp:
    """Shell with only what the shared completion path touches."""
    app = object.__new__(LyricsManagerApp)
    app.root = MagicMock()
    app._log_path = str(tmp_path / "lyrics_dry_run_log.txt")
    app._dir_path = str(tmp_path)
    app._run_mode = "Dry Run"
    app.auto_end = False
    app.time_label = MagicMock()
    app.summary_label = MagicMock()
    app.completion_label = MagicMock()
    app.notebook = MagicMock()
    app.results_frame = MagicMock()
    app.start_btn = MagicMock()
    return app


class TestCompletionSeam:
    """``run_fetch`` publishes into the handler ``_run_fetch`` binds."""

    @staticmethod
    def _wire(app: LyricsManagerApp):
        """Return the completion callable ``_run_fetch`` hands to the processor."""
        return lambda **kw: app._on_complete(header=_HEADER, **kw)

    @staticmethod
    def _fake_process_single_file(**kwargs: Any) -> None:
        """Stand in for the per-file lookup, one outcome per file."""
        outcomes = {
            "a.mp3": {"n_skipped": 0, "n_errors": 0},
            "b.mp3": {"n_skipped": 1, "n_errors": 0},
            "c.mp3": {"n_skipped": 0, "n_errors": 1},
        }
        progress = kwargs["on_progress"]
        outcome = outcomes[kwargs["name"]]
        progress(
            n_skipped=outcome["n_skipped"],
            n_errors=outcome["n_errors"],
            display_text=kwargs["name"],
            log_text=f"{kwargs['name']}\n",
        )

    def test_the_real_payload_is_written(self, tmp_path: Path) -> None:
        """Every published count reaches the report the handler writes."""
        from lyrics_manager.core import file_processor

        for name in ("a.mp3", "b.mp3", "c.mp3"):
            (tmp_path / name).write_bytes(b"")
        app = _completion_shell(tmp_path)

        with (
            patch.object(file_processor, "get_provider", return_value=MagicMock()),
            patch.object(
                file_processor,
                "process_single_file",
                side_effect=self._fake_process_single_file,
            ),
        ):
            file_processor.run_fetch(
                dir_path=str(tmp_path),
                is_dry_run=True,
                provider_name="lrclib",
                request_timeout=5.0,
                skip_existing=False,
                plain_fallback=True,
                slot_vars=[MagicMock()],
                slot_queue=Queue(),
                on_progress=MagicMock(),
                on_complete=self._wire(app),
                on_error=MagicMock(),
            )

        report = (tmp_path / "lyrics_dry_run_log.txt").read_text(encoding="utf-8")
        assert "Total files: 3" in report
        assert "Tagged/Updated: 1" in report
        assert "Skipped: 1" in report
        assert "Errors: 1" in report

    @pytest.mark.parametrize(
        "field",
        ["total", "processed", "skipped", "errors", "duration_secs", "log_entries"],
    )
    def test_a_missing_field_raises_and_writes_no_report(
        self, tmp_path: Path, field: str
    ) -> None:
        """A dropped field names itself and leaves no report behind."""
        app = _completion_shell(tmp_path)
        payload: dict[str, Any] = {
            "total": 3,
            "processed": 3,
            "skipped": 1,
            "errors": 1,
            "duration_secs": 1.0,
            "log_entries": ["line\n"],
        }
        payload.pop(field)

        with pytest.raises(TypeError) as caught:
            self._wire(app)(**payload)

        assert field in str(caught.value)
        assert not (tmp_path / "lyrics_dry_run_log.txt").exists()


class TestRecursiveScope:
    """The scope is saved, snapshotted and stated in the report (REC-2)."""

    def _app(self, tmp_path: Path):
        (tmp_path / "track.mp3").touch()
        app = _make_shell_app()
        app.folder_path.get.return_value = str(tmp_path)
        app.run_mode.get.return_value = "Dry Run"
        app.provider.get.return_value = "lrclib"
        app.request_timeout.get.return_value = "10"
        app.skip_existing.get.return_value = True
        app.plain_fallback.get.return_value = True
        app.parallel_mode.get.return_value = False
        app.max_workers.get.return_value = 4
        app.recursive.get.return_value = True
        return app

    def test_the_choice_is_snapshotted_and_handed_to_the_worker(
        self, tmp_path: Path
    ) -> None:
        from contextlib import ExitStack

        app = self._app(tmp_path)
        with ExitStack() as stack:
            stack.enter_context(
                patch("lyrics_manager.app.is_supported_format", return_value=True)
            )
            stack.enter_context(patch("lyrics_manager.app.get_provider"))
            save = stack.enter_context(
                patch("lyrics_manager.app._suite_config.save_value")
            )
            thread_cls = stack.enter_context(
                patch("lyrics_manager.app.threading.Thread")
            )
            stack.enter_context(patch("lyrics_manager.app.logger"))
            app.start_processing()
        save.assert_not_called()
        assert thread_cls.call_args.kwargs["args"][8] is True

    @pytest.mark.parametrize(
        ("recursive", "line"),
        [(True, "Sub-folders: yes"), (False, "Sub-folders: no")],
    )
    def test_the_report_states_the_scope(
        self, tmp_path: Path, recursive: bool, line: str
    ) -> None:
        app = _make_shell_app()

        def _fake_run(**kwargs: Any) -> None:
            kwargs["on_complete"](
                total=0,
                processed=0,
                skipped=0,
                errors=0,
                duration_secs=0.0,
                log_entries=[],
            )

        with (
            patch("lyrics_manager.app.file_processor.run_fetch", side_effect=_fake_run),
            patch("lyrics_manager.app.active_batch"),
        ):
            app._run_fetch(
                dir_path=str(tmp_path),
                is_dry_run=True,
                provider_name="lrclib",
                request_timeout=10.0,
                skip_existing=True,
                plain_fallback=True,
                recursive=recursive,
            )
        report = Path(app._log_path).read_text(encoding="utf-8")
        assert line in report


def _build_real_window(
    root: tk.Misc, monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> tuple[LyricsManagerApp, tk.Toplevel]:
    """Construct the real window on a hidden Toplevel with *argv*."""
    top = tk.Toplevel(root)
    top.withdraw()
    monkeypatch.setattr(sys, "argv", argv)
    with (
        patch(
            "audio_suite_shared.suite_app.bootstrap_tool_app",
            return_value=(MagicMock(), None),
        ),
        patch(
            "lyrics_manager.app._suite_config.load_last_directory",
            return_value="",
        ),
        patch(
            "lyrics_manager.app.cli_args.was_launched_from_driver",
            return_value=False,
        ),
    ):
        app = LyricsManagerApp(top)
    return app, top


def _close_window(top: tk.Toplevel) -> None:
    """Cancel pending Tk timers, then destroy the test window."""
    for timer_id in top.tk.call("after", "info"):
        top.after_cancel(str(timer_id))
    top.destroy()


def _saved_snapshot() -> dict[str, Any]:
    """Return the saved config without window geometry or last directory."""
    import audio_suite_shared.suite_config as suite_config

    suite_config._invalidate_cache()
    if not suite_config.CONFIG_PATH.exists():
        return {}
    data = json.loads(suite_config.CONFIG_PATH.read_text(encoding="utf-8"))
    return {
        key: value
        for key, value in data.items()
        if key not in {"lyrics_manager_window", "last_directory"}
    }


class TestSharedPreferencesAndRunOnlyOverrides:
    """W3-8: edits save, and CLI overrides never rewrite the saved store."""

    def test_fresh_window_opens_on_the_saved_defaults(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared.constants import default_max_workers

        app, top = _build_real_window(root, monkeypatch, ["lyrics_manager"])
        try:
            assert app.provider.get() == "lrclib"
            assert app.request_timeout.get() == "10"
            assert app.skip_existing.get() is True
            assert app.plain_fallback.get() is True
            assert app.recursive.get() is False
            assert app.parallel_mode.get() is False
            assert app.max_workers.get() == default_max_workers()
        finally:
            _close_window(top)

    def test_user_edits_save_all_seven_for_the_card(
        self, root, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from lyrics_manager.utils import config as prefs
        from master_driver.state.app_state import AppState

        app, top = _build_real_window(root, monkeypatch, ["lyrics_manager"])
        try:
            app.provider.set("sidecar")
            app.request_timeout.set("15")
            app.skip_existing.set(False)
            app.plain_fallback.set(False)
            app.parallel_mode.set(True)
            app.max_workers.set(3)
            app.recursive.set(True)

            assert prefs.load_provider() == "sidecar"
            assert prefs.load_request_timeout() == "15"
            assert prefs.load_skip_existing() is False
            assert prefs.load_plain_fallback() is False
            assert prefs.load_parallel() is True
            assert prefs.load_workers() == "3"
            assert prefs.load_recursive() is True

            card = AppState(master=top)
            assert card.lyrics_provider.get() == "sidecar"
            assert card.lyrics_request_timeout.get() == "15"
            assert card.lyrics_skip_existing.get() is False
            assert card.lyrics_plain_fallback.get() is False
            assert card.lyrics_parallel.get() is True
            assert card.lyrics_workers.get() == "3"
            assert card.lyrics_recursive.get() is True
        finally:
            _close_window(top)

    def test_folder_only_launch_keeps_saved_settings(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from lyrics_manager.utils import config as prefs

        prefs.save_provider("sidecar")
        prefs.save_request_timeout(20)
        prefs.save_skip_existing(False)
        prefs.save_plain_fallback(False)
        prefs.save_parallel(True)
        prefs.save_workers(3)
        prefs.save_recursive(True)
        before = _saved_snapshot()

        app, top = _build_real_window(
            root,
            monkeypatch,
            [
                "Lyrics_Manager.pyw",
                str(tmp_path),
                "0",
                "--dry",
                "--no-start",
                "--no-end",
            ],
        )
        try:
            assert app.provider.get() == "sidecar"
            assert app.request_timeout.get() == "20"
            assert app.skip_existing.get() is False
            assert app.plain_fallback.get() is False
            assert app.recursive.get() is True
            assert app.parallel_mode.get() is True
            assert app.max_workers.get() == 3
            assert _saved_snapshot() == before
        finally:
            _close_window(top)

    def test_given_cli_overrides_apply_for_the_run_only(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from lyrics_manager.utils import config as prefs

        prefs.save_provider("sidecar")
        prefs.save_request_timeout(20)
        prefs.save_skip_existing(False)
        prefs.save_plain_fallback(False)
        prefs.save_parallel(True)
        prefs.save_workers(4)
        prefs.save_recursive(True)
        before = _saved_snapshot()

        app, top = _build_real_window(
            root,
            monkeypatch,
            [
                "Lyrics_Manager.pyw",
                str(tmp_path),
                "0",
                "--dry",
                "--no-start",
                "--no-end",
                "--provider",
                "lrclib",
                "--request-timeout",
                "30",
                "--skip-existing",
                "--plain-fallback",
                "--no-parallel",
                "--workers",
                "1",
                "--no-recursive",
            ],
        )
        try:
            assert app.provider.get() == "lrclib"
            assert app.request_timeout.get() == "30"
            assert app.skip_existing.get() is True
            assert app.plain_fallback.get() is True
            assert app.parallel_mode.get() is False
            assert app.max_workers.get() == 1
            assert app.recursive.get() is False
            assert _saved_snapshot() == before
        finally:
            _close_window(top)

    def test_deferred_auto_start_keeps_cli_values_without_saving(
        self, root, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from lyrics_manager.utils import config as prefs

        (tmp_path / "track.mp3").touch()
        prefs.save_provider("sidecar")
        prefs.save_request_timeout(12)
        prefs.save_skip_existing(False)
        prefs.save_plain_fallback(True)
        prefs.save_parallel(False)
        prefs.save_workers(4)
        prefs.save_recursive(True)
        before = _saved_snapshot()

        app, top = _build_real_window(
            root,
            monkeypatch,
            [
                "Lyrics_Manager.pyw",
                str(tmp_path),
                "0",
                "--dry",
                "--start",
                "--no-end",
                "--request-timeout",
                "25",
                "--workers",
                "3",
                "--parallel",
                "--skip-existing",
            ],
        )
        try:
            with (
                patch.object(app, "claim_folder_run", return_value=True),
                patch("lyrics_manager.app.is_supported_format", return_value=True),
                patch("lyrics_manager.app.get_provider"),
                patch("lyrics_manager.app.threading.Thread") as thread_cls,
                patch("lyrics_manager.app.logger"),
            ):
                app.start_processing()

            args = thread_cls.call_args.kwargs["args"]
            assert args[2] == "sidecar"  # saved provider, not given
            assert args[3] == 25.0
            assert args[4] is True
            assert args[5] is True
            assert args[6] is True
            assert args[7] == 3
            assert args[8] is True
            assert app.request_timeout.get() == "25"
            assert app.max_workers.get() == 3
            assert _saved_snapshot() == before
        finally:
            _close_window(top)
