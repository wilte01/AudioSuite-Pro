"""Tests for the Spectral Viewer window.

Built on a withdrawn ``Toplevel`` off the shared hidden Tk root (never a real
``tk.Tk()``), so the real widgets, the real matplotlib canvas and the real
spectrogram computation all run. Only the dialogs are stubbed.

Changed in 1.3.0: initial version (PLAN_feature_expansion.md Item 3.1).

Changed in 2.1.7: the Help guide resolves under ``documentation/user_guides/``.

Changed in 3.3.0: the colour range and FFT size are locked to sliders, and the
bad-number render test drives the still-typed start window.

Changed in 3.4.0: a colour map a Master Driver launch names reaches the figure
instead of the window always rendering magma.

Changed in 3.4.0: a Master Driver batch with an export folder runs the headless
export path and writes one image per file; without a folder it keeps the window.

Changed in 3.5.1: locks the Quick Help button and its section index.

Changed in 3.6.0: locks the time-range readout and the Open in Waveform Editor
button (PLAN_2026-12-17_feature_roadmap.md WP-1).

Changed in 4.1.0: W4-7 seeds the window from the shared saved store, keeps
launcher values run-only, saves user edits, uses the shared export-folder
dialog title, shows the shared validation caption and refuses an invalid
window before rendering.
"""

from __future__ import annotations

import json
import sys
import tkinter
import tkinter.ttk
from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from matplotlib.colors import to_hex

import audio_suite_shared.suite_config as suite_config
import spectral_viewer.app as app_module
from audio_suite_shared import styles
from spectral_viewer.core import parameters
from spectral_viewer.tests.audio_fixtures import write_tone_wav
from spectral_viewer.ui import rows as viewer_rows
from spectral_viewer.utils import cli_args
from spectral_viewer.utils import config as prefs
from tests.quick_help import (
    assert_quick_help_index,
    buttons_by_text,
    packed_button_labels,
)
from tests.tk_cleanup import destroy_tk_tree


@pytest.fixture(autouse=True)
def isolated_preferences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Path, None, None]:
    """Keep every test's saved-preference read and write off the real file."""
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    config_file = config_dir / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


@pytest.fixture()
def app_root(root: tkinter.Tk) -> Generator[tkinter.Toplevel, None, None]:
    """A fresh withdrawn ``Toplevel`` off the shared hidden Tk root."""
    top = tkinter.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


@pytest.fixture()
def fake_config(monkeypatch: pytest.MonkeyPatch) -> None:
    """Neutralise the suite-config directory memory during the test."""
    monkeypatch.setattr(app_module.suite_config, "load_last_directory", lambda: "")
    monkeypatch.setattr(app_module.suite_config, "save_last_directory", MagicMock())


@pytest.fixture()
def app(app_root: tkinter.Toplevel, fake_config: None) -> app_module.SpectralViewerApp:
    return app_module.SpectralViewerApp(app_root)


@pytest.fixture()
def music_dir(tmp_path: Path) -> Path:
    """A folder with two short tones."""
    write_tone_wav(tmp_path / "alpha.wav", seconds=0.5)
    write_tone_wav(tmp_path / "beta.wav", frequency=880.0, seconds=0.5)
    return tmp_path


@pytest.fixture()
def stubbed_dialogs(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[MagicMock, MagicMock]:
    messagebox = MagicMock()
    filedialog = MagicMock()
    monkeypatch.setattr(app_module, "messagebox", messagebox)
    monkeypatch.setattr(app_module, "filedialog", filedialog)
    return messagebox, filedialog


class TestInitialState:
    def test_window_and_controls(self, app: app_module.SpectralViewerApp) -> None:
        assert str(app.root.title()) == "Spectral Viewer"
        assert app.path_var.get() == ""
        assert app._controls.file_list.size() == 0
        assert app._selected is None
        assert app._canvas is None
        assert app.time_range_var.get() == "Time range: -"
        assert str(app._controls.export_button.cget("state")) == "disabled"
        assert str(app._controls.open_editor_button.cget("state")) == "disabled"
        assert "Select an audio file" in app.status_var.get()

    def test_defaults_match_the_core(self, app: app_module.SpectralViewerApp) -> None:
        assert app.n_fft_var.get() == "2048"
        assert app.db_range_var.get() == "80"
        assert app.start_var.get() == "0"
        assert app.end_var.get() == "0"
        assert app.max_freq_var.get() == "0"
        assert app.cmap_var.get() == "magma"

    def test_file_list_scrollbar_follows_the_dark_theme(
        self, app_root: tkinter.Toplevel, fake_config: None
    ) -> None:
        previous_mode = styles.THEME_MODE
        previous_palette = styles.get_active_palette_name()
        try:
            styles.set_active_palette("Purple")
            styles.set_theme_mode("Dark")
            window = app_module.SpectralViewerApp(app_root)
            scrollbars = [
                child
                for child in window._controls.file_list.master.winfo_children()
                if isinstance(child, tkinter.ttk.Scrollbar)
            ]

            assert scrollbars
            scroll_style = str(scrollbars[0].cget("style"))
            style = tkinter.ttk.Style()
            assert style.lookup(scroll_style, "troughcolor") == styles.BG_LIGHT
            assert style.lookup(scroll_style, "background") == styles.BG_TROUGH
            assert style.lookup(scroll_style, "arrowcolor") == styles.FG_MAIN
        finally:
            styles.set_active_palette(previous_palette)
            styles.set_theme_mode(previous_mode)

    def test_prefilled_options_are_used(
        self, app_root: tkinter.Toplevel, fake_config: None
    ) -> None:
        window = app_module.SpectralViewerApp(
            app_root,
            n_fft=4096,
            db_range=60.0,
            output_dir="C:/images",
            cmap="viridis",
            start_s=1.5,
            end_s=2.5,
            max_freq=4000.0,
        )

        assert window.n_fft_var.get() == "4096"
        assert window.db_range_var.get() == "60"
        assert window.output_dir_var.get() == "C:/images"
        assert window.cmap_var.get() == "viridis"
        assert window.start_var.get() == "1.5"
        assert window.end_var.get() == "2.5"
        assert window.max_freq_var.get() == "4000"


class TestScanning:
    def test_scan_lists_files_and_renders_the_first(
        self, app: app_module.SpectralViewerApp, music_dir: Path
    ) -> None:
        app.path_var.set(str(music_dir))

        app._scan_path()

        assert app._controls.file_list.size() == 2
        assert app._controls.file_list.curselection() == (0,)
        assert app._selected == str(music_dir / "alpha.wav")
        assert app._canvas is not None
        assert app._figure is not None
        assert str(app._controls.export_button.cget("state")) == "normal"
        assert "bins x" in app.status_var.get()
        assert "peak" in app.status_var.get()

    def test_scan_of_a_single_file(
        self, app: app_module.SpectralViewerApp, music_dir: Path
    ) -> None:
        app.path_var.set(str(music_dir / "beta.wav"))

        app._scan_path()

        assert app._controls.file_list.size() == 1
        assert app._selected == str(music_dir / "beta.wav")

    def test_selecting_the_second_file_renders_it(
        self, app: app_module.SpectralViewerApp, music_dir: Path
    ) -> None:
        app.path_var.set(str(music_dir))
        app._scan_path()

        app._controls.file_list.selection_clear(0, tkinter.END)
        app._controls.file_list.selection_set(1)
        app._on_select(None)

        assert app._selected == str(music_dir / "beta.wav")
        assert "beta.wav" in app.status_var.get()

    def test_empty_folder_reports_it(
        self, app: app_module.SpectralViewerApp, tmp_path: Path
    ) -> None:
        empty = tmp_path / "empty"
        empty.mkdir()
        app.path_var.set(str(empty))

        app._scan_path()

        assert app._controls.file_list.size() == 0
        assert app._selected is None
        assert "No supported audio files found" in app.status_var.get()

    def test_no_path_warns(
        self,
        app: app_module.SpectralViewerApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs

        app._scan_path()

        messagebox.showwarning.assert_called_once()

    def test_browse_loads_the_folder(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _, filedialog = stubbed_dialogs
        filedialog.askdirectory.return_value = str(music_dir)

        app._browse()

        assert app.path_var.get() == str(music_dir)
        assert app._controls.file_list.size() == 2

    def test_out_of_range_selection_is_ignored(
        self, app: app_module.SpectralViewerApp, music_dir: Path
    ) -> None:
        app.path_var.set(str(music_dir))
        app._scan_path()
        before = app._selected

        app._select_index(99)
        app._select_index(-1)

        assert app._selected == before


class TestRenderingSettings:
    def test_time_window_reaches_the_figure(
        self, app: app_module.SpectralViewerApp, music_dir: Path
    ) -> None:
        app.path_var.set(str(music_dir))
        app._scan_path()
        app.start_var.set("0.1")
        app.end_var.set("0.4")

        app._render_selected()

        axes = app._figure.axes[0]
        left, right = axes.get_xlim()
        assert left == pytest.approx(0.1, abs=0.01)
        assert 0.3 <= right <= 0.4

    def test_max_frequency_and_range_reach_the_image(
        self, app: app_module.SpectralViewerApp, music_dir: Path
    ) -> None:
        app.path_var.set(str(music_dir))
        app._scan_path()
        app.max_freq_var.set("2000")
        app.db_range_var.set("60")

        app._render_selected()

        image = app._figure.axes[0].images[0]
        assert image.get_clim() == (-60.0, 0.0)
        top = app._figure.axes[0].get_ylim()[1]
        assert top <= 2000.0

    def test_a_prefilled_colour_map_reaches_the_figure(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        music_dir: Path,
    ) -> None:
        """Changed in 3.4.0: the driver's colour map is the one that is drawn."""
        window = app_module.SpectralViewerApp(app_root, cmap="viridis")
        window.path_var.set(str(music_dir))
        window._scan_path()

        window._render_selected()

        image = window._figure.axes[0].images[0]
        assert image.cmap.name == "viridis"

    def test_a_prefilled_time_window_and_ceiling_reach_the_figure(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        music_dir: Path,
    ) -> None:
        """Changed in 3.4.0: the launcher's slice and ceiling are drawn."""
        window = app_module.SpectralViewerApp(
            app_root, start_s=0.1, end_s=0.4, max_freq=1500.0
        )
        window.path_var.set(str(music_dir))
        window._scan_path()

        window._render_selected()

        axes = window._figure.axes[0]
        left, right = axes.get_xlim()
        assert left == pytest.approx(0.1, abs=0.01)
        assert 0.3 <= right <= 0.4
        assert axes.get_ylim()[1] <= 1500.0

    def test_figure_and_toolbar_follow_the_dark_theme(
        self, app: app_module.SpectralViewerApp, music_dir: Path
    ) -> None:
        previous_mode = styles.THEME_MODE
        previous_palette = styles.get_active_palette_name()
        try:
            styles.set_active_palette("Purple")
            styles.set_theme_mode("Dark")
            app.path_var.set(str(music_dir))
            app._scan_path()
            app._render_selected()

            assert to_hex(app._figure.get_facecolor()) == styles.BG_WHITE
            assert app._figure.axes[0].title.get_color() == styles.FG_MAIN
            assert app._figure.axes[0].xaxis.label.get_color() == styles.FG_MAIN
            assert app._figure.axes[0].yaxis.label.get_color() == styles.FG_MAIN
            toolbar = app._toolbar
            assert toolbar is not None
            assert str(toolbar.cget("bg")) == styles.BG_HEADER
            toolbar_buttons = [
                child
                for child in toolbar.winfo_children()
                if isinstance(child, tkinter.Button)
            ]
            assert toolbar_buttons
            assert all(
                str(button.cget("bg")) == styles.BG_HEADER for button in toolbar_buttons
            )
            icon_buttons = [
                button for button in toolbar_buttons if str(button.cget("image"))
            ]
            assert icon_buttons
            assert all(
                str(button.cget("image")) == str(getattr(button, "_ntimage_alt", ""))
                for button in icon_buttons
            )
        finally:
            styles.set_active_palette(previous_palette)
            styles.set_theme_mode(previous_mode)

    def test_bad_number_warns_and_keeps_the_previous_figure(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs
        app.path_var.set(str(music_dir))
        app._scan_path()
        previous = app._figure
        # The start window is still a typed entry, so it is the remaining route
        # a non-number can take now that the colour range is a slider.
        app.start_var.set("later")

        app._render_selected()

        messagebox.showwarning.assert_called_once()
        assert app._figure is previous

    def test_render_without_a_file_warns(
        self,
        app: app_module.SpectralViewerApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs

        app._render_selected()

        messagebox.showwarning.assert_called_once()

    def test_bounded_settings_are_sliders(
        self, app: app_module.SpectralViewerApp
    ) -> None:
        """Colour range and FFT size slide; the file-dependent fields do not."""
        scales = []

        def walk(widget: tkinter.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, tkinter.Scale):
                    scales.append(child)
                walk(child)

        walk(app._controls.path_entry.master.master)
        bound = {str(scale.cget("variable")) for scale in scales}
        assert str(app.db_range_var) in bound
        assert str(app.n_fft_var) in bound

    def test_number_helper_names_the_field(
        self, app: app_module.SpectralViewerApp
    ) -> None:
        app.start_var.set("later")

        with pytest.raises(ValueError, match="Start must be a number"):
            app._number(app.start_var, "Start")


class TestExport:
    def test_export_writes_a_png(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _, filedialog = stubbed_dialogs
        destination = tmp_path / "out" / "alpha.png"
        filedialog.asksaveasfilename.return_value = str(destination)
        app.path_var.set(str(music_dir))
        app._scan_path()

        app._export()

        assert destination.exists()
        assert destination.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        assert app.status_var.get().startswith("Exported")

    def test_cancelled_export_writes_nothing(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _, filedialog = stubbed_dialogs
        filedialog.asksaveasfilename.return_value = ""
        app.path_var.set(str(music_dir))
        app._scan_path()

        app._export()

        assert list(tmp_path.glob("**/*.png")) == []

    def test_export_before_render_warns(
        self,
        app: app_module.SpectralViewerApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs

        app._export()

        messagebox.showwarning.assert_called_once()

    def test_export_suggestion_uses_the_output_dir(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        music_dir: Path,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _, filedialog = stubbed_dialogs
        filedialog.asksaveasfilename.return_value = ""
        window = app_module.SpectralViewerApp(
            app_root, output_dir=str(tmp_path / "images")
        )
        window.path_var.set(str(music_dir))
        window._scan_path()

        window._export()

        kwargs = filedialog.asksaveasfilename.call_args.kwargs
        assert Path(kwargs["initialdir"]) == tmp_path / "images"
        assert kwargs["initialfile"] == "alpha_spectrogram.png"

    def test_dark_mode_export_stays_light_and_keeps_the_window_dark(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, filedialog = stubbed_dialogs
        previous_mode = styles.THEME_MODE
        previous_palette = styles.get_active_palette_name()
        try:
            styles.set_active_palette("Purple")
            styles.set_theme_mode("Dark")
            app.path_var.set(str(music_dir))
            app._scan_path()
            destination = tmp_path / "out" / "alpha.png"
            filedialog.asksaveasfilename.return_value = str(destination)
            seen: list[tuple[str, str]] = []

            def capture(figure: object, output_path: str) -> str:
                assert app._figure is figure
                seen.append(
                    (
                        to_hex(app._figure.get_facecolor()),
                        to_hex(app._figure.axes[0].title.get_color()),
                    )
                )
                return output_path

            monkeypatch.setattr(app_module, "export_image", capture)

            app._export()

            assert seen == [("#ffffff", "#000000")]
            assert to_hex(app._figure.get_facecolor()) == styles.BG_WHITE
            assert app._figure.axes[0].title.get_color() == styles.FG_MAIN
        finally:
            styles.set_active_palette(previous_palette)
            styles.set_theme_mode(previous_mode)


class TestDriverBatchExport:
    """Changed in 3.4.0: a batch with an export folder writes images, no window."""

    @staticmethod
    def _driver_argv(
        music_dir: Path, *, output_dir: Path | None, live: bool
    ) -> list[str]:
        argv = [
            "Spectral_Viewer.pyw",
            str(music_dir),
            "--live" if live else "--dry",
            "--no-start",
            "--no-end",
        ]
        if output_dir is not None:
            argv += ["--output-dir", str(output_dir)]
        return argv

    def test_a_batch_with_an_export_folder_writes_one_image_per_file(
        self, monkeypatch: pytest.MonkeyPatch, music_dir: Path, tmp_path: Path
    ) -> None:
        import sys

        target = tmp_path / "images"
        monkeypatch.setattr(
            sys,
            "argv",
            self._driver_argv(music_dir, output_dir=target, live=True),
        )
        monkeypatch.setattr(
            app_module.tk,
            "Tk",
            lambda: pytest.fail("a batch export must not open a window"),
        )

        app_module.main()

        images = sorted(target.glob("*_spectrogram.png"))
        assert [image.name for image in images] == [
            "alpha_spectrogram.png",
            "beta_spectrogram.png",
        ]
        for image in images:
            assert image.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        assert list(music_dir.glob("*.png")) == []

    def test_a_dry_run_batch_writes_nothing(
        self, monkeypatch: pytest.MonkeyPatch, music_dir: Path, tmp_path: Path
    ) -> None:
        import sys

        target = tmp_path / "images"
        monkeypatch.setattr(
            sys,
            "argv",
            self._driver_argv(music_dir, output_dir=target, live=False),
        )
        monkeypatch.setattr(
            app_module.tk,
            "Tk",
            lambda: pytest.fail("a batch export must not open a window"),
        )

        app_module.main()

        assert not target.exists() or list(target.glob("*.png")) == []

    def test_a_batch_without_a_folder_keeps_the_window(
        self, monkeypatch: pytest.MonkeyPatch, music_dir: Path
    ) -> None:
        import sys

        from audio_suite_shared import styles

        opened: list[dict[str, object]] = []

        class _FakeRoot:
            def mainloop(self) -> None:
                opened.append({"mainloop": True})

        monkeypatch.setattr(
            sys, "argv", self._driver_argv(music_dir, output_dir=None, live=True)
        )
        monkeypatch.setattr(app_module.tk, "Tk", lambda: _FakeRoot())
        monkeypatch.setattr(styles, "bootstrap_theme", lambda: None)
        monkeypatch.setattr(
            app_module,
            "SpectralViewerApp",
            lambda root, **kwargs: opened.append(kwargs),
        )

        app_module.main()

        assert any(
            getattr(item.get("parsed"), "folder_path", "") == str(music_dir)
            for item in opened
        ), opened
        assert any(item.get("parsed") is not None for item in opened), opened
        assert any(item.get("mainloop") is True for item in opened), opened


class TestTimeRangeAndWaveformEditor:
    """Changed in 3.6.0: readout and Open in Waveform Editor (WP-1)."""

    def test_render_fills_the_time_readout_and_enables_open_editor(
        self, app: app_module.SpectralViewerApp, music_dir: Path
    ) -> None:
        app.path_var.set(str(music_dir))

        app._scan_path()

        left, right = app._figure.axes[0].get_xlim()
        assert app.time_range_var.get() == (
            f"Time range: {left:.3f}-{right:.3f} s ({right - left:.3f} s)"
        )
        assert str(app._controls.open_editor_button.cget("state")) == "normal"

    def test_time_readout_follows_axes_zoom(
        self, app: app_module.SpectralViewerApp, music_dir: Path
    ) -> None:
        app.path_var.set(str(music_dir))
        app._scan_path()

        app._figure.axes[0].set_xlim(0.125, 0.375)

        assert app.time_range_var.get() == ("Time range: 0.125-0.375 s (0.250 s)")

    def test_empty_rescan_clears_the_readout_and_buttons(
        self, app: app_module.SpectralViewerApp, music_dir: Path, tmp_path: Path
    ) -> None:
        app.path_var.set(str(music_dir))
        app._scan_path()
        assert str(app._controls.open_editor_button.cget("state")) == "normal"
        assert str(app._controls.export_button.cget("state")) == "normal"
        empty = tmp_path / "empty"
        empty.mkdir()

        app.path_var.set(str(empty))
        app._scan_path()

        assert app._selected is None
        assert app._figure is None
        assert app._canvas is None
        assert app.time_range_var.get() == "Time range: -"
        assert str(app._controls.open_editor_button.cget("state")) == "disabled"
        assert str(app._controls.export_button.cget("state")) == "disabled"
        assert app._controls.file_list.size() == 0

    def test_missing_path_rescan_clears_the_previous_view(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        showerror = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", showerror)
        app.path_var.set(str(music_dir))
        app._scan_path()

        app.path_var.set(str(tmp_path / "missing"))
        app._scan_path()

        showerror.assert_called_once()
        assert app._selected is None
        assert app._figure is None
        assert app.time_range_var.get() == "Time range: -"
        assert str(app._controls.open_editor_button.cget("state")) == "disabled"
        assert app._controls.file_list.size() == 0

    def test_failed_render_clears_the_previous_view(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        showerror = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", showerror)
        app.path_var.set(str(music_dir))
        app._scan_path()
        broken = music_dir / "broken.wav"
        broken.write_bytes(b"not audio")
        app._files.append(str(broken))

        app._select_index(2)

        showerror.assert_called_once()
        assert app._selected is None
        assert app._figure is None
        assert app.time_range_var.get() == "Time range: -"
        assert str(app._controls.open_editor_button.cget("state")) == "disabled"
        assert str(app._controls.export_button.cget("state")) == "disabled"
        assert app.status_var.get().startswith("Could not render broken.wav.")

    def test_open_in_waveform_editor_launches_the_selected_file(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        launcher = MagicMock()
        monkeypatch.setattr(app_module, "open_in_waveform_editor", launcher)
        app.path_var.set(str(music_dir))
        app._scan_path()

        app._open_in_waveform_editor()

        launcher.assert_called_once_with(str(music_dir / "alpha.wav"))
        assert app.status_var.get() == "Opened alpha.wav in Waveform Editor."

    def test_open_in_waveform_editor_reports_launch_failure(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        showerror = MagicMock()
        monkeypatch.setattr(app_module, "show_error_from_exception", showerror)
        monkeypatch.setattr(
            app_module,
            "open_in_waveform_editor",
            MagicMock(side_effect=OSError("launcher missing")),
        )
        app.path_var.set(str(music_dir))
        app._scan_path()

        app._open_in_waveform_editor()

        showerror.assert_called_once()
        assert app.status_var.get() == "The Waveform Editor could not be opened."

    def test_open_in_waveform_editor_before_render_warns(
        self,
        app: app_module.SpectralViewerApp,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _filedialog = stubbed_dialogs

        app._open_in_waveform_editor()

        messagebox.showwarning.assert_called_once()

    def test_launch_helper_uses_the_secure_subprocess_layer(
        self, music_dir: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        launched: list[tuple[str, list[str]]] = []
        monkeypatch.setattr(
            app_module,
            "start_python_script",
            lambda script, args=None: launched.append((script, list(args or []))),
        )
        target = str(music_dir / "alpha.wav")

        app_module.open_in_waveform_editor(target)

        assert len(launched) == 1
        assert Path(launched[0][0]).name == "Waveform_Editor.pyw"
        assert launched[0][1] == [target]

    def test_launch_helper_reports_a_missing_launcher(
        self, music_dir: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        missing = music_dir / "missing" / "Waveform_Editor.pyw"
        monkeypatch.setattr(
            app_module.suite_paths, "suite_path", lambda *parts: missing
        )
        with pytest.raises(OSError, match="launcher not found"):
            app_module.open_in_waveform_editor(str(music_dir / "alpha.wav"))


class TestGlossary:
    """Changed in 3.4.0: the viewer has Help, so it has Glossary beside it."""

    def test_the_glossary_button_opens_the_glossary(
        self, app: app_module.SpectralViewerApp, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import platform_utils, ui_helpers

        buttons = buttons_by_text(app.root)
        assert "Glossary" in buttons, "the Spectral Viewer has no Glossary button"

        opened: list[tuple[str, object]] = []
        monkeypatch.setattr(
            ui_helpers,
            "open_help_guide",
            lambda name, path: opened.append((name, path)),
        )

        buttons["Glossary"].invoke()

        assert opened == [(platform_utils.GLOSSARY_GUIDE, None)]


class TestQuickHelp:
    """Changed in 3.5.1: Quick Help opens the viewer's section index."""

    def test_the_quick_help_button_opens_the_section_index(
        self, app: app_module.SpectralViewerApp
    ) -> None:
        buttons = buttons_by_text(app.root)
        assert "Quick Help" in buttons, "the Spectral Viewer has no Quick Help button"
        assert packed_button_labels(buttons["Quick Help"].master) == [
            "Glossary",
            "Help",
            "Quick Help",
        ]
        assert_quick_help_index(
            app.root,
            buttons["Quick Help"].invoke,
            title="Spectral Viewer",
            guide_file=app.HELP_GUIDE,
        )


class TestGuide:
    def test_help_guide_is_shipped(self, app: app_module.SpectralViewerApp) -> None:
        """The Help button's guide exists where ``platform_utils`` looks for it.

        Registration (the ``guide_to_program`` entry that maps this filename to
        ``spectral_viewer``) is locked centrally by
        ``tests/test_user_guide_hygiene.py::TestGuideRegistration``; asserting it
        again here would duplicate an AST parse for no extra protection.
        """
        repo_root = Path(__file__).resolve().parents[2]
        guide = (
            repo_root
            / "documentation"
            / "user_guides"
            / "individual_programs"
            / "spectral_viewer"
            / app.HELP_GUIDE
        )

        assert guide.is_file(), f"{guide} is missing"


class TestSharedPreferences:
    """Changed in 4.1.0: W4-7 saved store, run-only overrides, user edits."""

    def test_saved_values_seed_the_window(
        self, app_root: tkinter.Toplevel, fake_config: None
    ) -> None:
        prefs.save_output_dir("D:/saved-export")
        prefs.save_start_s("0.5")
        prefs.save_end_s("2.5")
        prefs.save_max_freq("4000")
        prefs.save_db_range("60")
        prefs.save_n_fft("4096")
        prefs.save_cmap("viridis")

        window = app_module.SpectralViewerApp(app_root)

        assert window.output_dir_var.get() == "D:/saved-export"
        assert window.start_var.get() == "0.5"
        assert window.end_var.get() == "2.5"
        assert window.max_freq_var.get() == "4000"
        assert window.db_range_var.get() == "60"
        assert window.n_fft_var.get() == "4096"
        assert window.cmap_var.get() == "viridis"

    def test_startup_does_not_write_the_config(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        isolated_preferences: Path,
    ) -> None:
        app_module.SpectralViewerApp(app_root)

        assert not isolated_preferences.exists()

    def test_launcher_overrides_are_run_only(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        isolated_preferences: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        prefs.save_output_dir("D:/saved-export")
        prefs.save_start_s("0.1")
        prefs.save_end_s("0.9")
        prefs.save_max_freq("4000")
        prefs.save_db_range("80")
        prefs.save_n_fft("2048")
        prefs.save_cmap("magma")
        before = isolated_preferences.read_text(encoding="utf-8")
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Spectral_Viewer.pyw",
                "--output-dir",
                "D:/run-export",
                "--cmap",
                "plasma",
                "--start-s",
                "0.4",
            ],
        )
        parsed = cli_args.parse()

        window = app_module.SpectralViewerApp(app_root, parsed=parsed)

        assert window.output_dir_var.get() == "D:/run-export"
        assert window.cmap_var.get() == "plasma"
        assert window.start_var.get() == "0.4"
        assert window.end_var.get() == "0.9"
        assert window.max_freq_var.get() == "4000"
        assert window.db_range_var.get() == "80"
        assert window.n_fft_var.get() == "2048"
        assert isolated_preferences.read_text(encoding="utf-8") == before

    def test_user_edits_save_the_shared_store(
        self, app: app_module.SpectralViewerApp, isolated_preferences: Path
    ) -> None:
        app.output_dir_var.set("D:/user-export")
        app.start_var.set("1.5")
        app.end_var.set("3.5")
        app.max_freq_var.set("8000")
        app.db_range_var.set("70")
        app.n_fft_var.set("1024")
        app.cmap_var.set("inferno")

        assert prefs.load_output_dir() == "D:/user-export"
        assert prefs.load_start_s() == "1.5"
        assert prefs.load_end_s() == "3.5"
        assert prefs.load_max_freq() == "8000"
        assert prefs.load_db_range() == "70"
        assert prefs.load_n_fft() == "1024"
        assert prefs.load_cmap() == "inferno"
        data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
        for spec in parameters.PARAMETERS:
            assert spec.saved_key in data

    def test_export_batch_refuses_an_invalid_saved_window(
        self,
        music_dir: Path,
        tmp_path: Path,
        isolated_preferences: Path,
    ) -> None:
        target = tmp_path / "batch-images"
        prefs.save_output_dir(str(target))
        prefs.save_start_s("-1")
        args = cli_args.SpectralViewerArgs(folder_path=str(music_dir), live_mode=True)

        with pytest.raises(ValueError, match="Start must be 0 or greater."):
            app_module.export_batch(args)

        assert not target.exists() or list(target.glob("*.png")) == []

    def test_export_batch_uses_saved_values_for_omitted_flags(
        self,
        music_dir: Path,
        tmp_path: Path,
        isolated_preferences: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = tmp_path / "batch-images"
        prefs.save_output_dir(str(target))
        prefs.save_start_s("0.1")
        prefs.save_end_s("0.4")
        prefs.save_max_freq("4000")
        prefs.save_db_range("60")
        prefs.save_n_fft("1024")
        prefs.save_cmap("gray")
        spy = MagicMock(wraps=app_module.render_folder)
        monkeypatch.setattr(app_module, "render_folder", spy)
        args = cli_args.SpectralViewerArgs(folder_path=str(music_dir), live_mode=True)

        failures = app_module.export_batch(args)

        assert failures == 0
        assert (target / "alpha_spectrogram.png").exists()
        call_args, kwargs = spy.call_args
        assert call_args[0] == str(music_dir)
        assert call_args[1] == str(target)
        assert kwargs["dry_run"] is False
        assert kwargs["start"] == pytest.approx(0.1)
        assert kwargs["end"] == pytest.approx(0.4)
        assert kwargs["n_fft"] == 1024
        assert kwargs["max_freq"] == pytest.approx(4000.0)
        assert kwargs["dynamic_range_db"] == pytest.approx(60.0)
        assert kwargs["cmap"] == "gray"

    def test_browse_export_folder_uses_the_shared_title_and_saves(
        self,
        app: app_module.SpectralViewerApp,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = tmp_path / "images"
        target.mkdir()
        calls: list[dict[str, object]] = []
        monkeypatch.setattr(
            viewer_rows.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or str(target),
        )

        app._browse_export_folder()

        assert calls[-1]["title"] == parameters.OUTPUT_DIALOG_TITLE
        assert app.output_dir_var.get() == str(target)
        assert prefs.load_output_dir() == str(target)

    def test_cancelled_export_folder_browse_keeps_the_value(
        self,
        app: app_module.SpectralViewerApp,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(viewer_rows.filedialog, "askdirectory", lambda **_: "")
        app.output_dir_var.set("D:/keep")

        app._browse_export_folder()

        assert app.output_dir_var.get() == "D:/keep"

    def test_export_suggestion_uses_the_saved_output_dir(
        self,
        app_root: tkinter.Toplevel,
        fake_config: None,
        music_dir: Path,
        tmp_path: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        _, filedialog = stubbed_dialogs
        filedialog.asksaveasfilename.return_value = ""
        target = tmp_path / "saved-images"
        prefs.save_output_dir(str(target))
        window = app_module.SpectralViewerApp(app_root)
        window.path_var.set(str(music_dir))
        window._scan_path()

        window._export()

        kwargs = filedialog.asksaveasfilename.call_args.kwargs
        assert Path(kwargs["initialdir"]) == target
        assert kwargs["initialfile"] == "alpha_spectrogram.png"

    def test_the_validation_caption_follows_typed_values(
        self, app: app_module.SpectralViewerApp
    ) -> None:
        def labels(widget: tkinter.Misc) -> list[str]:
            found: list[str] = []
            for child in widget.winfo_children():
                if isinstance(child, tkinter.Label):
                    found.append(str(child.cget("text")))
                found.extend(labels(child))
            return found

        assert "Start must be 0 or greater." not in labels(app.root)
        app.start_var.set("-1")
        assert "Start must be 0 or greater." in labels(app.root)
        app.start_var.set("0")
        app.end_var.set("3")
        app.start_var.set("3")
        assert "End must be later than start." in labels(app.root)
        app.start_var.set("later")
        assert "Start, end and max frequency must be numbers." in labels(app.root)

    def test_negative_start_warns_and_keeps_the_previous_figure(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs
        app.path_var.set(str(music_dir))
        app._scan_path()
        previous = app._figure
        app.start_var.set("-1")

        app._render_selected()

        messagebox.showwarning.assert_called_once_with(
            "Invalid Setting", "Start must be 0 or greater."
        )
        assert app._figure is previous

    def test_non_numeric_window_warning_matches_the_caption(
        self,
        app: app_module.SpectralViewerApp,
        music_dir: Path,
        stubbed_dialogs: tuple[MagicMock, MagicMock],
    ) -> None:
        messagebox, _ = stubbed_dialogs
        app.path_var.set(str(music_dir))
        app._scan_path()
        previous = app._figure
        app.start_var.set("later")

        app._render_selected()

        messagebox.showwarning.assert_called_once_with(
            "Invalid Setting",
            "Start, end and max frequency must be numbers.",
        )
        assert app._figure is previous


# Changed in 3.4.0: the slider range captions fit inside the left panel.
class TestPanelFit:
    """At 1200 x 800 the range captions are not clipped by the panel edge."""

    def test_slider_range_labels_fit_the_panel(
        self, app: app_module.SpectralViewerApp
    ) -> None:
        panel = app._controls.path_entry.master.master
        ranges: list[tkinter.Label] = []

        def walk(widget: tkinter.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, tkinter.Label) and " to " in child.cget("text"):
                    ranges.append(child)
                walk(child)

        walk(panel)
        assert {label.cget("text") for label in ranges} == {
            "10 to 140",
            "256 to 16384",
        }
        for label in ranges:
            row = label.master.master.master
            assert row.winfo_reqwidth() <= panel.winfo_reqwidth(), (
                f"{label.cget('text')!r} needs {row.winfo_reqwidth()} px, "
                f"panel has {panel.winfo_reqwidth()}"
            )
