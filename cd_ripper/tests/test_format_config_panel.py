"""Tests for cd_ripper.ui.format_config_panel — the quality selector.
Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts. Locks the Setup
output, verification and read-control order, the disabled Read Attempts state
outside Paranoid mode, the Verify Rips / Test and Copy sync and the Read Mode
guide link.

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
from tkinter import ttk

from audio_suite_shared.ui_common import GuideLink
from cd_ripper.ui.format_config_panel import FormatConfigPanel
from tests.layout_order import layout_texts, layout_widgets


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


def _combo_for(panel: FormatConfigPanel, variable: tk.Variable) -> ttk.Combobox:
    for widget in layout_widgets(panel.frame):
        if isinstance(widget, ttk.Combobox) and str(widget.cget("textvariable")) == str(
            variable
        ):
            return widget
    raise AssertionError("combobox not found")


def test_verify_choices_run_from_twice_to_off(parent: tk.Frame) -> None:
    """D48: the verification list leads with the default and ends with Off."""
    panel = FormatConfigPanel(parent)
    combo = _combo_for(panel, panel.verify_var)
    assert tuple(combo.cget("values")) == ("twice", "accuraterip", "off")


def test_output_verification_and_read_controls_follow_dependency_order(
    parent: tk.Frame,
) -> None:
    panel = FormatConfigPanel(parent)
    texts = layout_texts(panel.frame)
    expected = [
        "Output Directory:",
        "Output Format:",
        "Quality:",
        "Write CUE sheet alongside ripped tracks",
        "Verify Rips:",
        "Test and copy (verify all tracks first)",
        "Read Mode:",
        "Read Attempts (Paranoid only):",
    ]
    positions = [texts.index(label) for label in expected]
    assert positions == sorted(positions)


def test_read_attempts_is_enabled_only_in_paranoid_mode(
    parent: tk.Frame,
) -> None:
    panel = FormatConfigPanel(parent)
    entry = panel._attempts_entry
    assert str(entry.cget("state")) == "disabled"
    panel.apply_read_mode("paranoid")
    assert str(entry.cget("state")) == "normal"
    panel.apply_read_mode("secure")
    assert str(entry.cget("state")) == "disabled"
    panel.read_mode_var.set("burst")
    assert str(entry.cget("state")) == "disabled"


def test_test_and_copy_switches_verification_off_to_twice(parent: tk.Frame) -> None:
    panel = FormatConfigPanel(parent)
    panel.apply_verify("off")
    panel.apply_test_and_copy(True)
    assert panel.verify_var.get() == "twice"
    assert panel.test_copy_var.get() is True
    panel.apply_verify("off")
    assert panel.test_copy_var.get() is False


def test_read_mode_guide_link_is_present(parent: tk.Frame) -> None:
    panel = FormatConfigPanel(parent)
    links = [w for w in layout_widgets(panel.frame) if isinstance(w, GuideLink)]
    assert any(
        link.target_key == "cd_ripper.setup.read_mode"
        and str(link.cget("text")) == "Guide: Read Mode"
        for link in links
    )
