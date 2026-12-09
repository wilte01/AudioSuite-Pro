"""Tests for cd_ripper.ui.format_config_panel — the quality selector.

Changed in 3.3.0: the quality drop-down is now a slider that snaps only to the
current output format's own options, rebuilt whenever the format changes; its
variable still carries the same option label the ripper applies.
"""

from __future__ import annotations

import tkinter as tk

from cd_ripper.ui.format_config_panel import FormatConfigPanel


def test_quality_is_a_slider_over_the_flac_levels(parent: tk.Frame) -> None:
    """FLAC opens on its first level, and the slider can reach the last."""
    panel = FormatConfigPanel(parent)
    assert panel.quality_var.get() == "Level 8 (max compression)"
    assert panel.quality_slider is not None
    assert float(panel.quality_slider.cget("to")) == 2

    parent.tk.call(panel.quality_slider.cget("command"), "2")
    assert panel.quality_var.get() == "Level 0 (fastest)"


def test_changing_format_rebuilds_the_slider_over_the_new_options(
    parent: tk.Frame,
) -> None:
    panel = FormatConfigPanel(parent)
    panel.fmt_var.set("MP3")
    panel.on_fmt_changed()

    assert panel.quality_var.get() == "VBR V0 (best)"
    assert panel.quality_slider is not None
    assert float(panel.quality_slider.cget("to")) == 4

    parent.tk.call(panel.quality_slider.cget("command"), "2")
    assert panel.quality_var.get() == "CBR 320 kbps"


def test_a_format_without_quality_options_offers_only_default(
    parent: tk.Frame,
) -> None:
    panel = FormatConfigPanel(parent)
    panel.fmt_var.set("WAV")
    panel.on_fmt_changed()

    assert panel.quality_var.get() == "Default"
    assert panel.quality_slider is not None
    assert float(panel.quality_slider.cget("to")) == 0
