"""Tests for Spectral Viewer controls shared by both surfaces.

Changed in 4.1.0: new tests (PLAN_2026-12-26_parameter_consistency.md W4-7).
The export-folder row, one-row time window, max-frequency row, colour-range and
FFT-size sliders, colour-map choice, validation caption and preference traces
are shared by the window and the Master Driver card.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Generator
from pathlib import Path
from types import SimpleNamespace

import pytest

import audio_suite_shared.suite_config as suite_config
from spectral_viewer.core import parameters
from spectral_viewer.ui import rows
from spectral_viewer.utils import config as prefs


@pytest.fixture()
def isolated_preferences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Path, None, None]:
    """Point the shared preference store at a scratch file."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _texts(root_widget: tk.Misc) -> list[str]:
    texts: list[str] = []
    for child in root_widget.winfo_children():
        if isinstance(child, tk.Label):
            text = str(child.cget("text"))
            if text:
                texts.append(text)
        texts.extend(_texts(child))
    return texts


class TestSharedRows:
    def test_output_row_shows_the_shared_label_and_browse(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(master=parent, value="")
        calls: list[str] = []
        entry, button, label = rows.output_row(
            parent, var, lambda: calls.append("browse")
        )

        assert str(label.cget("text")) == parameters.OUTPUT_DIR.label
        var.set("D:/out")
        assert entry.get() == "D:/out"
        assert str(button.cget("text")) == "Browse"
        button.invoke()
        assert calls == ["browse"]

    def test_time_range_row_is_one_row_with_start_and_end(
        self, parent: tk.Frame
    ) -> None:
        start = tk.StringVar(master=parent, value="0")
        end = tk.StringVar(master=parent, value="0")
        start_entry, end_entry = rows.time_range_row(parent, start, end)

        assert parameters.START_S.label in _texts(parent)
        assert {"start", "end"} <= set(_texts(parent))
        assert start_entry.master is end_entry.master
        start.set("1.5")
        end.set("2.5")
        assert start_entry.get() == "1.5"
        assert end_entry.get() == "2.5"

    def test_max_freq_row_uses_the_canonical_label(self, parent: tk.Frame) -> None:
        var = tk.StringVar(master=parent, value="0")
        entry = rows.max_freq_row(parent, var)

        assert parameters.MAX_FREQ.label in _texts(parent)
        var.set("4000")
        assert entry.get() == "4000"

    def test_slider_rows_take_bounds_from_the_specs(self, parent: tk.Frame) -> None:
        db_var = tk.StringVar(master=parent, value="80")
        n_fft_var = tk.StringVar(master=parent, value="2048")
        db_scale = rows.slider_row(parent, parameters.DB_RANGE, db_var)
        n_fft_scale = rows.slider_row(parent, parameters.N_FFT, n_fft_var)

        assert float(db_scale.cget("from")) == 10.0
        assert float(db_scale.cget("to")) == 140.0
        assert float(db_scale.cget("resolution")) == 5.0
        assert float(n_fft_scale.cget("from")) == 256.0
        assert float(n_fft_scale.cget("to")) == 16384.0
        assert float(n_fft_scale.cget("resolution")) == 256.0
        assert "Colour range (dB):" in _texts(parent)
        assert "FFT size (samples):" in _texts(parent)

    def test_choice_row_offers_the_shared_colour_maps(self, parent: tk.Frame) -> None:
        var = tk.StringVar(master=parent, value="magma")
        combo = rows.choice_row(parent, parameters.CMAP, var)

        assert parameters.CMAP.label in _texts(parent)
        assert tuple(str(value) for value in combo.cget("values")) == (
            parameters.CMAP.display_values()
        )

    def test_validation_caption_follows_the_shared_rule(self, parent: tk.Frame) -> None:
        start = tk.StringVar(master=parent, value="0")
        end = tk.StringVar(master=parent, value="0")
        max_freq = tk.StringVar(master=parent, value="0")
        label = rows.validation_caption(
            parent, start_var=start, end_var=end, max_freq_var=max_freq
        )

        assert str(label.cget("text")) == ""
        start.set("-1")
        assert str(label.cget("text")) == "Start must be 0 or greater."
        start.set("0")
        end.set("5")
        start.set("5")
        assert str(label.cget("text")) == "End must be later than start."
        start.set("0")
        end.set("0")
        assert str(label.cget("text")) == ""
        max_freq.set("later")
        assert str(label.cget("text")) == (
            "Start, end and max frequency must be numbers."
        )

    def test_browse_uses_the_shared_title_and_cancelled_keeps_value(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        calls: list[dict[str, object]] = []
        monkeypatch.setattr(
            rows.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        var = tk.StringVar(master=parent, value="D:/keep")

        rows.browse_export_folder(var)

        assert calls[-1]["title"] == parameters.OUTPUT_DIALOG_TITLE
        assert calls[-1]["initialdir"] == ""
        assert var.get() == "D:/keep"

        target = tmp_path / "images"
        target.mkdir()
        monkeypatch.setattr(
            rows.filedialog, "askdirectory", lambda **kwargs: str(target)
        )
        var.set(str(tmp_path))

        rows.browse_export_folder(var)

        assert var.get() == str(target)


class TestPreferenceTraces:
    def test_window_traces_save_each_shared_setting(
        self, parent: tk.Frame, isolated_preferences: Path
    ) -> None:
        window = SimpleNamespace(
            output_dir_var=tk.StringVar(master=parent, value=""),
            start_var=tk.StringVar(master=parent, value="0"),
            end_var=tk.StringVar(master=parent, value="0"),
            max_freq_var=tk.StringVar(master=parent, value="0"),
            db_range_var=tk.StringVar(master=parent, value="80"),
            n_fft_var=tk.StringVar(master=parent, value="2048"),
            cmap_var=tk.StringVar(master=parent, value="magma"),
        )
        rows.trace_window_preferences(window)
        count = len(window.cmap_var.trace_info())
        rows.trace_window_preferences(window)
        assert len(window.cmap_var.trace_info()) == count

        window.output_dir_var.set("D:/window")
        window.start_var.set("1.5")
        window.end_var.set("2.5")
        window.max_freq_var.set("4000")
        window.db_range_var.set("60")
        window.n_fft_var.set("4096")
        window.cmap_var.set("viridis")

        assert prefs.load_output_dir() == "D:/window"
        assert prefs.load_start_s() == "1.5"
        assert prefs.load_end_s() == "2.5"
        assert prefs.load_max_freq() == "4000"
        assert prefs.load_db_range() == "60"
        assert prefs.load_n_fft() == "4096"
        assert prefs.load_cmap() == "viridis"

    def test_card_traces_save_each_shared_setting(
        self, parent: tk.Frame, isolated_preferences: Path
    ) -> None:
        state = SimpleNamespace(
            spectral_output_dir=tk.StringVar(master=parent, value=""),
            spectral_start_s=tk.StringVar(master=parent, value="0"),
            spectral_end_s=tk.StringVar(master=parent, value="0"),
            spectral_max_freq=tk.StringVar(master=parent, value="0"),
            spectral_db_range=tk.StringVar(master=parent, value="80"),
            spectral_n_fft=tk.StringVar(master=parent, value="2048"),
            spectral_cmap=tk.StringVar(master=parent, value="magma"),
        )
        rows.trace_card_preferences(state)
        count = len(state.spectral_cmap.trace_info())
        rows.trace_card_preferences(state)
        assert len(state.spectral_cmap.trace_info()) == count

        state.spectral_output_dir.set("D:/card")
        state.spectral_start_s.set("1.5")
        state.spectral_end_s.set("2.5")
        state.spectral_max_freq.set("4000")
        state.spectral_db_range.set("60")
        state.spectral_n_fft.set("4096")
        state.spectral_cmap.set("viridis")

        assert prefs.load_output_dir() == "D:/card"
        assert prefs.load_start_s() == "1.5"
        assert prefs.load_end_s() == "2.5"
        assert prefs.load_max_freq() == "4000"
        assert prefs.load_db_range() == "60"
        assert prefs.load_n_fft() == "4096"
        assert prefs.load_cmap() == "viridis"
