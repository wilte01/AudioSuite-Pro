"""Tests for cd_ripper.ui.format_config_panel — the quality selector.
Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts.

Changed in 3.3.0: the quality drop-down is now a slider that snaps only to the
current output format's own options, rebuilt whenever the format changes; its
variable still carries the same option label the ripper applies.

Changed in 3.4.0: a Master Driver level and verification mode now move the two
controls, so the card's choices are the ones the rip uses.

Changed in 3.4.0: a format change updates the existing quality slider through
a write trace, with no event and without rebuilding the widget.

Changed in 3.5.1: Phase 4 locks the Rip Verification Guide link.
"""

from __future__ import annotations

import tkinter as tk

from audio_suite_shared.ui_common import GuideLink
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


def test_a_driver_quality_label_moves_the_slider(parent: tk.Frame) -> None:
    """Changed in 3.4.0: the card's level is the one the slider shows."""
    panel = FormatConfigPanel(parent)
    panel.fmt_var.set("MP3")
    panel.on_fmt_changed()

    panel.apply_quality("CBR 320 kbps")

    assert panel.quality_var.get() == "CBR 320 kbps"
    assert panel.quality_slider is not None
    assert float(panel.quality_slider.get()) == 2.0


def test_a_driver_quality_label_the_format_lacks_is_refused(
    parent: tk.Frame,
) -> None:
    """Changed in 3.4.0: a level from another format leaves the first one."""
    panel = FormatConfigPanel(parent)
    panel.fmt_var.set("WAV")
    panel.on_fmt_changed()

    panel.apply_quality("CBR 320 kbps")

    assert panel.quality_var.get() == "Default"


def test_a_driver_verify_mode_is_shown(parent: tk.Frame) -> None:
    """Changed in 3.4.0: the card's verification mode is the one the rip uses."""
    panel = FormatConfigPanel(parent)

    panel.apply_verify("accuraterip")

    assert panel.verify_var.get() == "accuraterip"


def test_read_mode_attempts_and_test_and_copy_controls(parent: tk.Frame) -> None:
    """WP-9: the Setup tab exposes read mode, attempts and test-and-copy."""
    panel = FormatConfigPanel(parent)
    assert panel.read_mode_var.get() == "secure"
    assert panel.read_attempts_var.get() == "4"
    assert panel.test_copy_var.get() is False

    panel.apply_read_mode("paranoid")
    panel.apply_read_attempts("5")
    panel.apply_test_and_copy(True)
    assert panel.read_mode_var.get() == "paranoid"
    assert panel.read_attempts_var.get() == "5"
    assert panel.test_copy_var.get() is True

    panel.apply_read_mode("turbo")
    panel.apply_read_attempts("2")
    assert panel.read_mode_var.get() == "paranoid"
    assert panel.read_attempts_var.get() == "5"


def test_a_format_write_updates_the_same_slider_with_no_event(
    parent: tk.Frame,
) -> None:
    """Changed in 3.4.0: a write trace moves the slider; the Scale stays put."""
    panel = FormatConfigPanel(parent)
    slider = panel.quality_slider
    assert slider is not None

    panel.fmt_var.set("MP3")

    assert panel.quality_slider is slider
    assert panel.quality_var.get() == "VBR V0 (best)"
    assert float(slider.cget("to")) == 4
    assert float(slider.get()) == 0.0

    panel.fmt_var.set("WAV")

    assert panel.quality_slider is slider
    assert panel.quality_var.get() == "Default"
    assert float(slider.cget("to")) == 0


def test_a_format_without_quality_options_offers_only_default(
    parent: tk.Frame,
) -> None:
    panel = FormatConfigPanel(parent)
    panel.fmt_var.set("WAV")
    panel.on_fmt_changed()

    assert panel.quality_var.get() == "Default"
    assert panel.quality_slider is not None
    assert float(panel.quality_slider.cget("to")) == 0


def test_verification_hint_is_a_guide_link(parent: tk.Frame) -> None:
    panel = FormatConfigPanel(parent)
    widgets: list[tk.Widget] = []

    def _walk(widget: tk.Misc) -> None:
        for child in widget.winfo_children():
            widgets.append(child)
            _walk(child)

    _walk(panel.frame)
    links = [w for w in widgets if isinstance(w, GuideLink)]
    assert any(
        link.target_key == "cd_ripper.setup.verification"
        and str(link.cget("text")) == "Guide: Rip Verification"
        for link in links
    )
    texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
    assert not any("DB cross-check" in text for text in texts)
