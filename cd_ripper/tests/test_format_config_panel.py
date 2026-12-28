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

Changed in 4.1.0: W2-3 locks the shared labels and title-case formats, the
single-row output folder with its shared Browse title, one control per row for
the dependent settings, and the shared saved preferences.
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


def test_format_choices_are_title_case_on_the_window(parent: tk.Frame) -> None:
    """W2-3: the window shows the shared title-case format names."""
    panel = FormatConfigPanel(parent)
    combo = _combo_for(panel, panel.fmt_var)
    assert tuple(combo.cget("values")) == (
        "FLAC",
        "MP3",
        "OGG",
        "M4A",
        "WAV",
        "Opus",
    )
    assert panel.fmt_var.get() == "FLAC"
    labels = layout_texts(panel.frame)
    assert "Output Format:" in labels
    assert "Format:" not in labels


def test_the_cue_checkbox_uses_the_shared_label(parent: tk.Frame) -> None:
    """W2-3: the window and card share the CUE sheet label."""
    panel = FormatConfigPanel(parent)
    texts = layout_texts(panel.frame)
    assert "Write CUE sheet alongside ripped tracks" in texts
    assert "Generate CUE sheet" not in texts


def test_output_dir_is_one_row_with_the_shared_browse_title(
    parent: tk.Frame, monkeypatch
) -> None:
    """W2-3: one folder row and one dialog title on both surfaces."""
    from cd_ripper.ui import format_config_panel

    calls = []
    monkeypatch.setattr(
        format_config_panel.filedialog,
        "askdirectory",
        lambda **kwargs: calls.append(kwargs) or "",
    )
    panel = FormatConfigPanel(parent)
    entry = next(
        widget
        for widget in layout_widgets(panel.frame)
        if isinstance(widget, tk.Entry)
        and str(widget.cget("textvariable")) == str(panel.out_var)
    )
    button = next(
        widget
        for widget in entry.master.winfo_children()
        if isinstance(widget, tk.Button) and str(widget.cget("text")) == "Browse"
    )
    button.invoke()
    assert calls and calls[-1].get("title") == "Select CD Ripper Output Directory"
    assert "Output Directory:" in layout_texts(panel.frame)


def test_dependent_controls_sit_on_their_own_rows(parent: tk.Frame) -> None:
    """W2-3: Verify Rips/Test and Copy and Read Mode/Read Attempts match."""
    panel = FormatConfigPanel(parent)
    widgets = layout_widgets(panel.frame)
    test_check = next(
        widget
        for widget in widgets
        if isinstance(widget, tk.Checkbutton)
        and str(widget.cget("text")) == "Test and copy (verify all tracks first)"
    )
    assert test_check.master is not _combo_for(panel, panel.verify_var).master
    assert (
        panel._attempts_entry.master
        is not _combo_for(panel, panel.read_mode_var).master
    )


def test_a_window_change_saves_the_shared_preferences(parent: tk.Frame) -> None:
    """W2-3: a value set in the window is saved for the card (D3)."""
    from cd_ripper.core import cd_ripper_config

    panel = FormatConfigPanel(parent)
    panel.fmt_var.set("MP3")
    panel.apply_quality("VBR V2")
    panel.cue_var.set(True)
    panel.apply_verify("accuraterip")
    panel.apply_read_mode("paranoid")
    panel.apply_read_attempts("6")
    panel.apply_test_and_copy(True)
    panel.out_var.set("D:/Rips")
    parent.update()

    assert cd_ripper_config.load_format() == "mp3"
    assert cd_ripper_config.load_quality() == "VBR V2"
    assert cd_ripper_config.load_cue() is True
    assert cd_ripper_config.load_verify() == "accuraterip"
    assert cd_ripper_config.load_read_mode() == "paranoid"
    assert cd_ripper_config.load_read_attempts() == "6"
    assert cd_ripper_config.load_test_and_copy() is True


def test_saved_shared_preferences_open_the_window(parent: tk.Frame) -> None:
    """W2-3: a value saved on the card opens in a fresh window (D3)."""
    from cd_ripper.core import cd_ripper_config

    cd_ripper_config.save_format("mp3")
    cd_ripper_config.save_quality("VBR V0 (best)")
    cd_ripper_config.save_cue(True)
    cd_ripper_config.save_verify("accuraterip")
    cd_ripper_config.save_read_mode("paranoid")
    cd_ripper_config.save_read_attempts("6")
    cd_ripper_config.save_test_and_copy(True)

    panel = FormatConfigPanel(parent)

    assert panel.fmt_var.get() == "MP3"
    assert panel.quality_var.get() == "VBR V0 (best)"
    assert panel.cue_var.get() is True
    assert panel.verify_var.get() == "accuraterip"
    assert panel.read_mode_var.get() == "paranoid"
    assert panel.read_attempts_var.get() == "6"
    assert panel.test_copy_var.get() is True
    assert str(panel._attempts_entry.cget("state")) == "normal"


def test_invalid_read_attempt_type_commits_canonical_text(parent: tk.Frame) -> None:
    from cd_ripper.core.cd_ripper_config import load_read_attempts

    panel = FormatConfigPanel(parent)
    panel.read_attempts_var.set("2")
    panel.commit_read_attempts()

    assert panel.read_attempts_var.get() == "4"
    assert load_read_attempts() == "4"


def test_valid_read_attempt_type_stays_text_and_saves(parent: tk.Frame) -> None:
    from cd_ripper.core.cd_ripper_config import load_read_attempts

    panel = FormatConfigPanel(parent)
    panel.read_attempts_var.set("8")
    panel.commit_read_attempts()

    assert panel.read_attempts_var.get() == "8"
    assert load_read_attempts() == "8"


def test_output_dir_trace_saves_every_typed_path(parent: tk.Frame) -> None:
    from cd_ripper.core.cd_ripper_config import get_output_dir

    panel = FormatConfigPanel(parent)
    panel.out_var.set("D:/Rips")
    assert get_output_dir() == "D:/Rips"


def test_suspending_persistence_holds_trace_saves(parent: tk.Frame) -> None:
    """Launcher pre-fill changes widgets without writing shared preferences."""
    import audio_suite_shared.suite_config as suite_config
    from cd_ripper.core import cd_ripper_config

    cd_ripper_config.save_format("flac")
    cd_ripper_config.save_quality("Level 8 (max compression)")
    cd_ripper_config.save_cue(False)
    panel = FormatConfigPanel(parent)
    config_file = suite_config.CONFIG_PATH
    before = config_file.read_bytes()

    panel.suspend_persistence()
    try:
        panel.out_var.set("D:/Rips")
        panel.fmt_var.set("MP3")
        panel.quality_var.set("CBR 320 kbps")
        panel.cue_var.set(True)
        panel.on_out_dir_changed()
        assert config_file.read_bytes() == before
    finally:
        panel.resume_persistence()

    assert cd_ripper_config.load_format() == "flac"
    assert cd_ripper_config.load_cue() is False
    panel.cue_var.set(True)
    assert cd_ripper_config.load_cue() is True
