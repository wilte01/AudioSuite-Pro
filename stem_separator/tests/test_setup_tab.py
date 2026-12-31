"""Tests for the Stem Separator Setup tab.

The row is optional: the tab builds without a variable for the stack's own
smoke tests, and draws the switch only when the window passes one.

Changed in 3.2.0: initial version, covering the *Include subfolders* row.
Changed in 3.3.0: locks the scrolling settings column - the tab fits the
850x950 window it opens at, and the start button stays outside the column.

Changed in 3.5.1: Phase 5 locks the output layout and mix file Guide links.

Changed in 3.7.0: locks the six stem switches (guitar and piano disabled for
four-stem models, every switch disabled in two-stem mode), the two-stem
switch, the format, bit-depth and sample-rate drop-downs, the format-neutral
mix switch label and the Model and device group sitting above Stems (WP-6).
It also locks the two-stem switch sitting above the stem switches it disables
(D42).
Changed in 4.1.0: locks the canonical labels, group titles, required hint and
shared three-column stem grid (W4-5).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from audio_suite_shared.suite_app import SuiteApp
from stem_separator.core import parameters
from stem_separator.core.models import (
    BIT_DEPTH_CHOICES,
    MODEL_CHOICES,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    SIX_STEM_NAMES,
)
from stem_separator.ui import setup_tab
from tests.quick_help import guide_link_pairs, iter_widgets


def _checkbuttons(widget: tk.Misc) -> list[tk.Checkbutton]:
    found: list[tk.Checkbutton] = []
    if isinstance(widget, tk.Checkbutton):
        found.append(widget)
    for child in widget.winfo_children():
        found.extend(_checkbuttons(child))
    return found


def _labelframes(widget: tk.Misc) -> list[tk.LabelFrame]:
    found: list[tk.LabelFrame] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.LabelFrame):
            found.append(child)
        found.extend(_labelframes(child))
    return found


def _comboboxes(widget: tk.Misc) -> list[ttk.Combobox]:
    found: list[ttk.Combobox] = []
    if isinstance(widget, ttk.Combobox):
        found.append(widget)
    for child in widget.winfo_children():
        found.extend(_comboboxes(child))
    return found


def _button(widget: tk.Misc, text: str) -> tk.Checkbutton:
    for button in _checkbuttons(widget):
        if str(button.cget("text")) == text:
            return button
    raise AssertionError(f"no checkbutton named {text!r}")


def _labels(widget: tk.Misc) -> list[str]:
    found: list[str] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Label):
            text = str(child.cget("text"))
            if text:
                found.append(text)
        found.extend(_labels(child))
    return found


def _row_texts(widget: tk.Misc) -> list[str]:
    """Collect Labels and Checkbuttons in widget order."""
    found: list[str] = []
    for child in widget.winfo_children():
        if isinstance(child, (tk.Label, tk.Checkbutton)):
            text = str(child.cget("text"))
            if text:
                found.append(text)
        found.extend(_row_texts(child))
    return found


def _build(parent: tk.Frame, recursive: tk.BooleanVar | None) -> dict[str, Any]:
    def _noop() -> None:
        return None

    variables: dict[str, Any] = {
        "output_dir": tk.StringVar(master=parent, value=""),
        "model": tk.StringVar(master=parent, value="htdemucs"),
        "stems": {
            stem: tk.BooleanVar(master=parent, value=True) for stem in SIX_STEM_NAMES
        },
        "two_stem": tk.BooleanVar(master=parent, value=False),
        "output_format": tk.StringVar(master=parent, value="wav"),
        "bit_depth": tk.StringVar(master=parent, value="16"),
        "sample_rate": tk.StringVar(master=parent, value="model"),
        "write_mix": tk.BooleanVar(master=parent, value=False),
        "device": tk.StringVar(master=parent, value="auto"),
        "device_status": tk.StringVar(master=parent, value=""),
    }
    setup_tab.build(
        parent,
        folder_path=tk.StringVar(master=parent, value=""),
        output_dir=variables["output_dir"],
        model=variables["model"],
        stem_vars=variables["stems"],
        two_stem=variables["two_stem"],
        output_format=variables["output_format"],
        bit_depth=variables["bit_depth"],
        sample_rate=variables["sample_rate"],
        write_mix=variables["write_mix"],
        device=variables["device"],
        device_status=variables["device_status"],
        run_mode=tk.StringVar(master=parent, value="Dry Run"),
        on_browse=_noop,
        on_browse_output=_noop,
        on_refresh_device=_noop,
        on_start=_noop,
        auto_start_var=tk.BooleanVar(master=parent, value=False),
        auto_end_var=tk.BooleanVar(master=parent, value=False),
        clear_logs_var=tk.BooleanVar(master=parent, value=False),
        parallel_var=tk.BooleanVar(master=parent, value=False),
        recursive=recursive,
    )
    return variables


class TestIncludeSubfolders:
    """The switch is the window's, not a second copy of the setting."""

    def test_the_row_is_bound_to_the_window_variable(self, parent) -> None:
        var = tk.BooleanVar(master=parent, value=False)

        _build(parent, var)

        variables = [str(b.cget("variable")) for b in _checkbuttons(parent)]
        assert str(var) in variables

    def test_without_a_variable_the_row_is_absent(self, parent) -> None:
        _build(parent, None)

        texts = [str(b.cget("text")) for b in _checkbuttons(parent)]
        assert "Include subfolders" not in texts


class TestSetupScrolls:
    """The settings scroll so the tab fits the window it opens at (3.3.0)."""

    def _tab(self, parent: tk.Frame) -> setup_tab._SetupFrame:
        _build(parent, None)
        tab = parent.pack_slaves()[-1]
        assert isinstance(tab, setup_tab._SetupFrame)
        tab.update_idletasks()
        return tab

    def test_the_tab_fits_the_default_window_height(self, parent: tk.Frame) -> None:
        tab = self._tab(parent)

        assert tab.winfo_reqheight() <= SuiteApp.window_size[1]
        assert tab.scrolled_body is not None

    def test_the_start_button_is_outside_the_scrolling_column(
        self, parent: tk.Frame
    ) -> None:
        tab = self._tab(parent)
        body = tab.scrolled_body
        assert body is not None
        assert tab.start_btn is not None
        assert tab.pack_slaves().index(tab.start_btn) < tab.pack_slaves().index(body)


class TestModelStemControls:
    """Guitar and piano follow the model; two-stem disables the stem list."""

    def test_guitar_and_piano_are_disabled_for_a_four_stem_model(
        self, parent: tk.Frame
    ) -> None:
        _build(parent, None)

        assert _button(parent, "Guitar").cget("state") == "disabled"
        assert _button(parent, "Piano").cget("state") == "disabled"
        assert _button(parent, "Vocals").cget("state") == "normal"

    def test_six_stem_model_enables_guitar_and_piano(self, parent: tk.Frame) -> None:
        variables = _build(parent, None)

        variables["model"].set("htdemucs_6s")

        assert _button(parent, "Guitar").cget("state") == "normal"
        assert _button(parent, "Piano").cget("state") == "normal"

    def test_switching_back_disables_guitar_and_piano_again(
        self, parent: tk.Frame
    ) -> None:
        variables = _build(parent, None)
        variables["model"].set("htdemucs_6s")

        variables["model"].set("htdemucs_ft")

        assert _button(parent, "Guitar").cget("state") == "disabled"
        assert _button(parent, "Piano").cget("state") == "disabled"

    def test_two_stem_disables_every_stem_switch(self, parent: tk.Frame) -> None:
        variables = _build(parent, None)
        variables["model"].set("htdemucs_6s")

        variables["two_stem"].set(True)

        for stem in SIX_STEM_NAMES:
            assert _button(parent, stem.capitalize()).cget("state") == "disabled"
        variables["two_stem"].set(False)
        assert _button(parent, "Vocals").cget("state") == "normal"
        assert _button(parent, "Piano").cget("state") == "normal"

    def test_the_two_stem_switch_is_bound_to_the_window_variable(
        self, parent: tk.Frame
    ) -> None:
        variables = _build(parent, None)

        variables["two_stem"].set(True)

        assert variables["two_stem"].get() is True
        assert _button(parent, "Two stems: vocals and instrumental") is not None


class TestGroupOrder:
    """Model and device comes before Stems, since the model sets the stems."""

    def test_model_and_device_precedes_stems(self, parent: tk.Frame) -> None:
        _build(parent, None)

        titles = [str(frame.cget("text")).strip() for frame in _labelframes(parent)]

        assert titles.index("Output") < titles.index("Model and device")
        assert titles.index("Model and device") < titles.index("Stems")

    def test_two_stem_switch_precedes_the_stem_switches(self, parent: tk.Frame) -> None:
        """Two stems disables the stem list, so the switch comes first (D42)."""
        _build(parent, None)

        texts = [str(b.cget("text")) for b in _checkbuttons(parent)]
        two_stem = "Two stems: vocals and instrumental"
        assert texts.count(two_stem) == 1
        two_stem_at = texts.index(two_stem)
        for stem in SIX_STEM_NAMES:
            label = stem.capitalize()
            assert texts.count(label) == 1
            assert two_stem_at < texts.index(label)


class TestOutputChoices:
    """The format, depth and rate drop-downs offer the tool's choices."""

    def test_the_choices_are_offered(self, parent: tk.Frame) -> None:
        _build(parent, None)

        offered = {
            tuple(str(value) for value in combo.cget("values"))
            for combo in _comboboxes(parent)
        }

        assert OUTPUT_FORMATS in offered
        assert BIT_DEPTH_CHOICES in offered
        assert SAMPLE_RATE_CHOICES in offered
        assert MODEL_CHOICES in offered


class TestCanonicalRows:
    """W4-5: the window shows the shared labels, groups, grid and hint."""

    def test_labels_groups_and_order_are_canonical(self, parent: tk.Frame) -> None:
        _build(parent, None)

        texts = _row_texts(parent)
        expected = [
            parameters.OUTPUT.label,
            parameters.FORMAT.label,
            parameters.BIT_DEPTH.label,
            parameters.SAMPLE_RATE.label,
            parameters.MODEL.label,
            parameters.DEVICE.label,
            parameters.TWO_STEM.label,
            *(stem.capitalize() for stem in SIX_STEM_NAMES),
            parameters.MIX.label,
        ]
        positions = [texts.index(label) for label in expected]
        assert positions == sorted(positions)
        assert "Output Folder:" not in texts
        assert "Model:" not in texts
        assert "Also write the mix (sum of the selected stems)" not in texts
        assert not any(text.startswith("  ") for text in texts)
        titles = [str(frame.cget("text")).strip() for frame in _labelframes(parent)]
        assert titles == list(parameters.GROUP_TITLES)

    def test_required_hint_follows_the_six_stem_requirement(
        self, parent: tk.Frame
    ) -> None:
        variables = _build(parent, None)
        assert parameters.REQUIRED_HINT in _labels(parent)

        variables["output_dir"].set("D:/stems")
        assert parameters.REQUIRED_HINT not in _labels(parent)
        for var in variables["stems"].values():
            var.set(False)
        assert parameters.REQUIRED_HINT in _labels(parent)
        variables["model"].set("htdemucs_6s")
        variables["stems"]["piano"].set(True)
        assert parameters.REQUIRED_HINT not in _labels(parent)
        variables["model"].set("htdemucs")
        assert parameters.REQUIRED_HINT in _labels(parent)
        variables["two_stem"].set(True)
        assert parameters.REQUIRED_HINT not in _labels(parent)

    def test_stems_use_the_shared_three_column_grid(self, parent: tk.Frame) -> None:
        _build(parent, None)

        buttons = {stem: _button(parent, stem.capitalize()) for stem in SIX_STEM_NAMES}
        positions = {
            stem: (
                int(button.grid_info()["row"]),
                int(button.grid_info()["column"]),
            )
            for stem, button in buttons.items()
        }
        assert positions == {
            "vocals": (0, 0),
            "drums": (0, 1),
            "bass": (0, 2),
            "other": (1, 0),
            "guitar": (1, 1),
            "piano": (1, 2),
        }
        assert len({str(button.master) for button in buttons.values()}) == 1


class TestGuideLinks:
    """The output layout and mix explanations are Guide links (Phase 5)."""

    def test_explanations_are_guide_links(self, parent: tk.Frame) -> None:
        _build(parent, None)
        widgets = list(iter_widgets(parent))
        links = dict(guide_link_pairs(parent))
        assert links["stem_separator.output_layout"] == "Guide: Output layout"
        assert links["stem_separator.setup.mix"] == "Guide: Mix file"
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        # Format-neutral label: FLAC runs write mix.flac, not mix.wav.
        assert "Also write the mix" in texts
        assert not any("Also write mix.wav" in text for text in texts)
        assert not any("Each track gets its own subfolder" in text for text in texts)
