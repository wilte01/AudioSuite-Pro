"""Shared Music Format Converter rows and bindings (W2-5).

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-5).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from audio_suite_shared import styles
from audio_suite_shared.ui_rows import choice_slider_row
from music_format_converter.core import parameters
from music_format_converter.ui import rows


class TestEncodingRow:
    """Rate Mode and Bitrate share one row, each label beside its control."""

    def test_the_two_controls_sit_on_one_row_with_their_own_labels(
        self, root: tk.Tk
    ) -> None:
        parent = tk.Frame(root)
        try:
            rate = tk.StringVar(master=parent, value="auto")
            bitrate = tk.StringVar(master=parent, value="")

            row, rate_combo, bitrate_entry = rows.encoding_row(parent, rate, bitrate)
            parent.update_idletasks()

            rate_cell = rate_combo.master
            bitrate_cell = bitrate_entry.master
            assert rate_combo.master is not bitrate_entry.master
            assert rate_cell.master is row
            assert bitrate_cell.master is row
            assert str(rate_cell.pack_info()["side"]) == "left"
            assert str(bitrate_cell.pack_info()["side"]) == "left"

            rate_labels = [
                str(child.cget("text"))
                for child in rate_cell.winfo_children()
                if isinstance(child, tk.Label)
            ]
            bitrate_labels = [
                str(child.cget("text"))
                for child in bitrate_cell.winfo_children()
                if isinstance(child, tk.Label)
            ]
            assert rate_labels == ["Rate Mode:"]
            assert bitrate_labels == ["Bitrate (kbps):"]
        finally:
            parent.destroy()

    def test_the_controls_offer_the_shared_lists_and_write_their_variables(
        self, root: tk.Tk
    ) -> None:
        parent = tk.Frame(root)
        try:
            rate = tk.StringVar(master=parent, value="auto")
            bitrate = tk.StringVar(master=parent, value="")

            _row, rate_combo, bitrate_entry = rows.encoding_row(parent, rate, bitrate)

            assert isinstance(rate_combo, ttk.Combobox)
            assert str(rate_combo.cget("state")) == "readonly"
            assert (
                tuple(rate_combo.cget("values"))
                == parameters.RATE_MODE.display_values()
            )
            rate_combo.set("cbr")
            rate_combo.event_generate("<<ComboboxSelected>>")
            assert rate.get() == "cbr"

            bitrate_entry.insert(0, "192")
            assert bitrate.get() == "192"
        finally:
            parent.destroy()


class TestBitDepthState:
    """Both surfaces bind Bit Depth to the format through one helper."""

    def test_an_unsupported_format_resets_and_explains(self, root: tk.Tk) -> None:
        parent = tk.Frame(root)
        try:
            format_var = tk.StringVar(master=parent, value="wav")
            depth_var = tk.StringVar(master=parent, value="24")
            scale = choice_slider_row(
                parent,
                parameters.BIT_DEPTH.label.rstrip(":"),
                depth_var,
                parameters.BIT_DEPTH.display_values(),
            )
            note = tk.Label(parent, text="")

            rows.bind_bit_depth_state(format_var, depth_var, scale, note)

            assert str(scale.cget("state")) == "normal"
            assert depth_var.get() == "24"
            assert str(note.cget("text")) == ""

            format_var.set("mp3")

            assert str(scale.cget("state")) == "disabled"
            assert depth_var.get() == "auto"
            assert str(note.cget("text")) == parameters.bit_depth_reset_caption(
                "24", "mp3"
            )
            assert str(note.cget("fg")) == styles.AMBER

            format_var.set("wav")

            assert str(scale.cget("state")) == "normal"
            assert str(note.cget("text")) == ""
        finally:
            parent.destroy()

    def test_an_already_auto_depth_shows_no_reset_caption(self, root: tk.Tk) -> None:
        parent = tk.Frame(root)
        try:
            format_var = tk.StringVar(master=parent, value="mp3")
            depth_var = tk.StringVar(master=parent, value="auto")
            scale = choice_slider_row(
                parent,
                parameters.BIT_DEPTH.label.rstrip(":"),
                depth_var,
                parameters.BIT_DEPTH.display_values(),
            )
            note = tk.Label(parent, text="")

            rows.bind_bit_depth_state(format_var, depth_var, scale, note)

            assert str(scale.cget("state")) == "disabled"
            assert str(note.cget("text")) == ""
        finally:
            parent.destroy()

    def test_destroying_the_scale_drops_the_format_trace(self, root: tk.Tk) -> None:
        parent = tk.Frame(root)
        try:
            format_var = tk.StringVar(master=parent, value="wav")
            depth_var = tk.StringVar(master=parent, value="24")
            scale = choice_slider_row(
                parent,
                parameters.BIT_DEPTH.label.rstrip(":"),
                depth_var,
                parameters.BIT_DEPTH.display_values(),
            )
            note = tk.Label(parent, text="")
            rows.bind_bit_depth_state(format_var, depth_var, scale, note)
            scale.destroy()

            format_var.set("mp3")

            assert depth_var.get() == "24"
            assert str(note.cget("text")) == ""
        finally:
            parent.destroy()
