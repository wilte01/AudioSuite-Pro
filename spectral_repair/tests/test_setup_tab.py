"""Locks for ``ui/setup_tab.py``: the panel exposes the controls the window drives.

Changed in 3.0.0: new locks for the editor's parameter panel (F-M2 order #5).

Changed in 3.4.0: locks the Undo Save button.

Changed in 3.3.0: the attenuation and FFT size are locked to sliders bounded
by the command's ranges, while the band and the absolute time window stay
entries.

Changed in 3.5.1: Phase 4 locks the Making a Selection Guide link.

Changed in 3.6.0: locks that the panel takes its width from its widest row, so
no control is clipped at increased display scaling.
"""

from __future__ import annotations

import tkinter as tk

from audio_suite_shared.ui_common import GuideLink
from spectral_repair.ui.setup_tab import (
    EDITOR_METHODS,
    EDITOR_OPERATIONS,
    build_controls,
)


def _panel(parent) -> object:
    """Build the panel with a fresh set of variables."""
    return build_controls(
        parent,
        path_var=tk.StringVar(value=""),
        op_var=tk.StringVar(value=EDITOR_OPERATIONS[0]),
        band_var=tk.StringVar(value="50-60"),
        start_var=tk.StringVar(value="0"),
        end_var=tk.StringVar(value="0"),
        db_var=tk.StringVar(value="-12"),
        method_var=tk.StringVar(value=EDITOR_METHODS[0]),
        n_fft_var=tk.StringVar(value="2048"),
        on_open=lambda: None,
        on_apply=lambda: None,
        on_save=lambda: None,
        on_undo_save=lambda: None,
        on_undo=lambda: None,
        on_redo=lambda: None,
        on_toggle=lambda: None,
        on_zoom=lambda: None,
        on_add_region=lambda: None,
        on_remove_region=lambda: None,
        on_region_select=lambda: None,
        on_apply_all=lambda: None,
        on_play_before=lambda: None,
        on_play_after=lambda: None,
        on_stop=lambda: None,
    )


class TestPanel:
    def test_the_panel_takes_its_width_from_its_widest_row(self, parent) -> None:
        """A fixed 340 px panel clipped the range captions and Full view."""
        controls = _panel(parent)
        panel = controls.path_entry.master.master
        parent.update_idletasks()
        rows = panel.pack_slaves()

        assert rows
        assert bool(panel.pack_propagate())
        assert int(str(panel.cget("width"))) == 0
        assert panel.winfo_reqwidth() >= max(row.winfo_reqwidth() for row in rows)

    def test_the_operation_choices_are_the_ones_the_window_edits(self, parent) -> None:
        controls = _panel(parent)

        assert tuple(controls.op_combo["values"]) == EDITOR_OPERATIONS
        assert tuple(controls.method_combo["values"]) == EDITOR_METHODS
        assert "harmonic" in EDITOR_METHODS

    def test_save_starts_disabled_and_so_does_history(self, parent) -> None:
        controls = _panel(parent)

        assert controls.save_button["state"] == "disabled"
        assert controls.undo_button["state"] == "disabled"
        assert controls.undo_save_button["state"] == "disabled"
        assert controls.redo_button["state"] == "disabled"

    def test_the_actions_are_labelled_for_a_user(self, parent) -> None:
        controls = _panel(parent)

        assert controls.apply_button["text"] == "Apply"
        assert controls.apply_all_button["text"] == "Apply All"
        assert controls.save_button["text"] == "Save"
        assert controls.undo_save_button["text"] == "Undo Save"
        assert controls.toggle_button["text"] == "Before"

    def test_the_region_and_preview_controls_are_present(self, parent) -> None:
        controls = _panel(parent)

        assert int(str(controls.region_list.cget("height"))) == 4
        assert controls.add_region_button["text"] == "Add Region"
        assert controls.remove_region_button["text"] == "Remove Region"
        assert controls.remove_region_button["state"] == "disabled"
        assert controls.play_before_button["text"] == "Play Before"
        assert controls.play_after_button["text"] == "Play After"
        assert controls.stop_button["text"] == "Stop"

    def test_the_bounded_numbers_are_sliders(self, parent) -> None:
        """Attenuation and FFT size slide over the ranges the command accepts."""
        controls = _panel(parent)

        assert isinstance(controls.db_slider, tk.Scale)
        assert float(controls.db_slider.cget("from")) == -60.0
        assert float(controls.db_slider.cget("to")) == -1.0
        assert float(controls.n_fft_slider.cget("from")) == 256.0
        assert float(controls.n_fft_slider.cget("to")) == 16384.0

    def test_the_band_and_time_window_stay_typed(self, parent) -> None:
        """A ``low-high`` pair and absolute seconds have no fixed range."""
        controls = _panel(parent)

        assert isinstance(controls.band_entry, tk.Entry)
        assert isinstance(controls.start_entry, tk.Entry)
        assert isinstance(controls.end_entry, tk.Entry)

    def test_selection_hint_is_a_guide_link(self, parent) -> None:
        _panel(parent)
        widgets: list[tk.Widget] = []

        def _walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                widgets.append(child)
                _walk(child)

        _walk(parent)
        links = [w for w in widgets if isinstance(w, GuideLink)]
        assert any(
            link.target_key == "spectral_repair.making_a_selection"
            and str(link.cget("text")) == "Guide: Making a Selection"
            for link in links
        )
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert not any("Drag on the spectrogram" in text for text in texts)
