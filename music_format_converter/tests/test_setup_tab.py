"""
Tests for music_format_converter.ui.setup_tab — Setup tab construction.

Uses the session-scoped real Tk root from conftest.py so the shared
DriverControlsPanel builds genuine widgets.

Changed in 2.1.2: added the ALAC description tests (R-02), which read the
label text through both the combobox handler and the update_format_menu
pre-fill route on real widgets.
Changed in 2.9.0: ``parent`` is the test's own frame on the shared root
and the fixture destroys it after each test, so the module no longer declares
``clean_shared_root``.
Changed in 3.3.0: locks the scrolling settings column - the tab fits the
850x950 window it opens at, the start button stays outside the column and packs
to the bottom edge so it renders below the settings, and the removed
explanation box does not come back.  The target loudness, sample rate and bit
depth are locked to sliders; the two preset lists keep every value they had.
Changed in 3.5.1: Phase 5 locks the Setup Guide links and the shortened
control labels.
Changed in 3.6.0: locks the WP-4 encoding controls, overwrite combo and Guide
links.
Changed in 3.7.0: locks the dependency order the Setup tab reads in - format
above its dependent controls, Stream copy above the encode settings it
bypasses, Rate Mode before Bitrate, Sample Rate before Resampler, normalise
before Target Loudness, and Bit Depth before dither (D42).
Changed in 4.1.0: locks the W2-5 shared rows - canonical window labels, the
one-row Rate Mode and Bitrate layout, the removed Post-Conversion Options
heading, the delete warning and the amber bit-depth reset caption.
"""

import tkinter as tk
from tkinter import ttk
from unittest.mock import MagicMock

import pytest

from audio_suite_shared import styles
from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from music_format_converter.core import parameters as converter_parameters
from music_format_converter.core.ffmpeg_params import (
    BIT_DEPTH_PRESETS,
    SAMPLE_RATE_PRESETS,
)
from music_format_converter.core.formats import ALL_FORMATS
from music_format_converter.ui import setup_tab
from tests.quick_help import guide_link_pairs, iter_widgets


def _make_vars(parent: tk.Frame) -> dict[str, tk.Variable]:
    return {
        "folder_path": tk.StringVar(master=parent),
        "output_folder": tk.StringVar(master=parent),
        "output_format": tk.StringVar(master=parent, value="mp3"),
        "quality_preset": tk.StringVar(master=parent, value="highest"),
        "sample_rate": tk.StringVar(master=parent, value="source"),
        "bit_depth": tk.StringVar(master=parent, value="auto"),
        "delete_originals": tk.BooleanVar(master=parent, value=False),
        "normalize_mp3": tk.BooleanVar(master=parent, value=False),
        "target_lufs": tk.DoubleVar(master=parent, value=-16.0),
        "dither": tk.BooleanVar(master=parent, value=True),
        "bitrate_kbps": tk.StringVar(master=parent, value=""),
        "rate_mode": tk.StringVar(master=parent, value="auto"),
        "resampler": tk.StringVar(master=parent, value="soxr"),
        "copy_stream": tk.BooleanVar(master=parent, value=False),
        "overwrite": tk.StringVar(master=parent, value="ask"),
        "run_mode": tk.StringVar(master=parent, value="Dry Run"),
        "auto_start": tk.BooleanVar(master=parent, value=False),
        "auto_end": tk.BooleanVar(master=parent, value=False),
        "clear_logs": tk.BooleanVar(master=parent, value=False),
        "parallel": tk.BooleanVar(master=parent, value=False),
    }


def _build(parent: tk.Frame, **overrides):
    """Build the tab into *parent*; returns (kwargs, widgets)."""
    vars_ = _make_vars(parent)
    kwargs = {
        "folder_path": vars_["folder_path"],
        "output_folder": vars_["output_folder"],
        "output_format": vars_["output_format"],
        "quality_preset": vars_["quality_preset"],
        "sample_rate": vars_["sample_rate"],
        "bit_depth": vars_["bit_depth"],
        "delete_originals": vars_["delete_originals"],
        "normalize_mp3": vars_["normalize_mp3"],
        "target_lufs": vars_["target_lufs"],
        "dither": vars_["dither"],
        "bitrate_kbps": vars_["bitrate_kbps"],
        "rate_mode": vars_["rate_mode"],
        "resampler": vars_["resampler"],
        "copy_stream": vars_["copy_stream"],
        "overwrite": vars_["overwrite"],
        "run_mode": vars_["run_mode"],
        "auto_start_var": vars_["auto_start"],
        "auto_end_var": vars_["auto_end"],
        "clear_logs_var": vars_["clear_logs"],
        "parallel_var": vars_["parallel"],
        "ffmpeg_available": True,
        "all_formats": list(ALL_FORMATS),
        "on_browse_input": MagicMock(),
        "on_browse_output": MagicMock(),
        "on_start": MagicMock(),
        "driver_locked": False,
        "on_folder_change": MagicMock(),
        "preset_names": ["Preset A"],
        "on_save_preset": MagicMock(),
        "on_delete_preset": MagicMock(),
        "on_preset_selected": MagicMock(),
    }
    kwargs.update(overrides)
    widgets = setup_tab.build(parent, **kwargs)
    return kwargs, widgets


def _descendant_texts(widget: tk.Widget) -> list[str]:
    texts = []
    for child in widget.winfo_children():
        if isinstance(child, (tk.Label, tk.Button, tk.Checkbutton, tk.LabelFrame)):
            texts.append(str(child.cget("text")))
        texts.extend(_descendant_texts(child))
    return texts


@pytest.fixture
def tab_vars(parent: tk.Frame):
    return _make_vars(parent)


class TestWiredWidgets:
    """build() returns every callable/widget the app needs."""

    def test_returns_expected_keys(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        assert isinstance(widgets["start_btn"], tk.Button)
        assert isinstance(widgets["preset_combo"], ttk.Combobox)
        assert callable(widgets["update_detected_label"])
        assert callable(widgets["update_format_menu"])
        assert callable(widgets["update_format_info"])
        assert callable(widgets["refresh_preset_list"])
        assert isinstance(widgets["controls_panel"], DriverControlsPanel)

    def test_start_button_invokes_on_start(self, parent: tk.Frame) -> None:
        kwargs, widgets = _build(parent)
        widgets["start_btn"].invoke()
        kwargs["on_start"].assert_called_once()

    def test_folder_change_bound_to_panel_entry(self, parent: tk.Frame) -> None:
        """Legacy FocusOut/Return triggers must survive on the panel entry.

        Regression guard: when the input-folder row moved into the shared
        DriverControlsPanel, these two bindings had to be re-created on the
        panel's source entry or _on_folder_change would silently stop firing.
        Synthetic key-event dispatch is unreliable headless (a withdrawn root
        never receives real OS focus), so only binding presence is asserted.
        """
        _, widgets = _build(parent)
        entry = widgets["controls_panel"].source_entry
        assert entry.bind("<Return>")
        assert entry.bind("<FocusOut>")

    def test_tool_controls_present(self, parent: tk.Frame) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert "Post-Conversion Options:" not in texts
        for label in (
            "Output Directory:",
            "Output Format:",
            "If Output Exists:",
            "Stream copy (remux, no re-encode)",
            "Quality Preset:",
            "Rate Mode:",
            "Bitrate (kbps):",
            "Sample Rate:",
            "Resampler:",
            "Bit Depth:",
            "Delete original files after successful conversion",
            "Normalize MP3 output to target loudness",
            "Target Loudness (LUFS):",
            "Apply TPDF dither when reducing bit depth",
        ):
            assert label in texts, label
        assert converter_parameters.DELETE_WARNING in texts


class TestStandaloneMode:
    """Standalone launch: Source/Mode editable, Auto Start greyed out."""

    def test_source_and_mode_editable(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=False)
        panel = widgets["controls_panel"]
        assert str(panel.source_entry.cget("state")) == "normal"
        assert str(panel.mode_combo.cget("state")) == "readonly"

    def test_auto_start_disabled_auto_end_enabled(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=False)
        panel = widgets["controls_panel"]
        assert panel.auto_start_btn.cget("state") == "disabled"
        assert panel.auto_end_btn.cget("state") == "normal"


class TestDrivenMode:
    """Driver launch: whole Run Controls panel locked to inherited values."""

    def test_all_controls_locked(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=True)
        panel = widgets["controls_panel"]
        assert str(panel.source_entry.cget("state")) == "disabled"
        assert str(panel.mode_combo.cget("state")) == "disabled"
        assert panel.auto_start_btn.cget("state") == "disabled"
        assert panel.auto_end_btn.cget("state") == "disabled"

    def test_browse_disabled_when_driven(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=True)
        assert str(widgets["controls_panel"].browse_btn.cget("state")) == "disabled"


class TestDriverOnlyMirrorState:
    """Clear Logs / Parallel mirror driver state but stay inert."""

    def test_mirror_vars_bound_and_disabled(self, parent: tk.Frame, tab_vars) -> None:
        overrides = {
            "clear_logs_var": tab_vars["clear_logs"],
            "parallel_var": tab_vars["parallel"],
        }
        _, widgets = _build(parent, driver_locked=True, **overrides)
        panel = widgets["controls_panel"]
        assert str(panel.clear_logs_btn.cget("state")) == "disabled"
        assert str(panel.parallel_btn.cget("state")) == "disabled"

        # Raw Tcl query — cget("variable") is version-specific on 3.14.
        assert parent.tk.eval(str(panel.clear_logs_btn) + " cget -variable") == str(
            tab_vars["clear_logs"]
        )
        assert parent.tk.eval(str(panel.parallel_btn) + " cget -variable") == str(
            tab_vars["parallel"]
        )

    def test_standalone_still_inert(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent, driver_locked=False)
        panel = widgets["controls_panel"]
        assert panel.clear_logs_btn.cget("state") == "disabled"
        assert panel.parallel_btn.cget("state") == "disabled"


class TestLegacyRowsRemoved:
    """Input folder row and Run Mode block are replaced by the shared panel."""

    def test_panel_source_label_present_once_and_legacy_rows_gone(
        self, parent: tk.Frame
    ) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert texts.count("Source Music Directory:") == 1
        assert "Input Music Directory:" not in texts
        assert "Run Mode:" not in texts


class TestLosslessGainControl:
    """MP3 normalization controls must be present and bound."""

    def test_checkbox_present(self, parent: tk.Frame) -> None:
        _, _ = _build(parent)
        texts = _descendant_texts(parent)
        assert "Normalize MP3 output to target loudness" in " ".join(texts)

    def test_checkbox_bound_to_var(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        boxes = [
            w
            for w in _all_checkbuttons(parent)
            if str(w.cget("variable")) == str(kwargs["normalize_mp3"])
        ]
        assert boxes

    def test_target_lufs_slider_bound(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        scales = [
            w
            for w in _all_scales(parent)
            if str(w.cget("variable")) == str(kwargs["target_lufs"])
        ]
        assert scales
        assert float(scales[0].cget("from")) == -40.0
        assert float(scales[0].cget("to")) == -5.0

    def test_default_target_is_minus_sixteen(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        assert kwargs["target_lufs"].get() == -16.0


def _all_checkbuttons(parent: tk.Widget) -> list[tk.Checkbutton]:
    result = []
    for child in parent.winfo_children():
        if isinstance(child, tk.Checkbutton):
            result.append(child)
        result.extend(_all_checkbuttons(child))
    return result


def _all_entries(parent: tk.Widget) -> list[tk.Entry]:
    result = []
    for child in parent.winfo_children():
        if isinstance(child, tk.Entry):
            result.append(child)
        result.extend(_all_entries(child))
    return result


def _all_scales(parent: tk.Widget) -> list[tk.Scale]:
    scales = []
    for child in parent.winfo_children():
        if isinstance(child, tk.Scale):
            scales.append(child)
        scales.extend(_all_scales(child))
    return scales


def _all_combos(parent: tk.Widget) -> list[ttk.Combobox]:
    combos = []
    for child in parent.winfo_children():
        if isinstance(child, ttk.Combobox):
            combos.append(child)
        combos.extend(_all_combos(child))
    return combos


def _all_labels(parent: tk.Widget) -> list[tk.Label]:
    labels = []
    for child in parent.winfo_children():
        if isinstance(child, tk.Label):
            labels.append(child)
        labels.extend(_all_labels(child))
    return labels


def _choice_scale(parent: tk.Widget, var: tk.Variable) -> tk.Scale:
    """Return the choice slider whose printed value is bound to *var*."""
    target = str(var)
    for scale in _all_scales(parent):
        block = scale.master.master
        if any(
            str(child.cget("textvariable")) == target
            for child in block.winfo_children()
            if isinstance(child, tk.Label)
        ):
            return scale
    raise AssertionError(f"No choice slider bound to {target}")


def _walk_choice(scale: tk.Scale, var: tk.Variable, count: int) -> list[str]:
    """Drive the slider to every stop and collect the values it writes."""
    seen: list[str] = []
    command = str(scale.cget("command"))
    for index in range(count):
        scale.tk.call(command, str(index))
        seen.append(str(var.get()))
    return seen


class TestSampleRateControl:
    def test_sample_rate_slider_offers_the_same_presets(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        scale = _choice_scale(parent, kwargs["sample_rate"])

        assert _walk_choice(
            scale, kwargs["sample_rate"], len(SAMPLE_RATE_PRESETS)
        ) == list(SAMPLE_RATE_PRESETS)

    def test_sample_rate_starts_on_source(self, parent: tk.Frame) -> None:
        """Presets must list source first (the default passthrough)."""
        kwargs, _ = _build(parent)
        assert kwargs["sample_rate"].get() == "source"


class TestBitDepthControl:
    def test_bit_depth_slider_offers_the_same_presets(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        scale = _choice_scale(parent, kwargs["bit_depth"])

        assert _walk_choice(scale, kwargs["bit_depth"], len(BIT_DEPTH_PRESETS)) == list(
            BIT_DEPTH_PRESETS
        )

    def test_bit_depth_disabled_for_non_wav(self, parent: tk.Frame) -> None:
        """mp3 selected by default → bit depth control is inert."""
        kwargs, _ = _build(parent)
        bd_scale = _choice_scale(parent, kwargs["bit_depth"])
        assert str(bd_scale.cget("state")) == "disabled"

    def test_bit_depth_enabled_for_wav_output(self, parent: tk.Frame) -> None:
        """Selecting WAV via the app's scan seam re-enables the control."""
        kwargs, widgets = _build(parent)
        widgets["update_format_menu"](["flac", "wav"], "wav")
        bd_scale = _choice_scale(parent, kwargs["bit_depth"])
        assert str(bd_scale.cget("state")) == "normal"

    def test_bit_depth_resets_to_auto_on_format_switch(self, parent: tk.Frame) -> None:
        """Selecting a non-WAV format clears a stale explicit depth."""
        kwargs, widgets = _build(parent)
        widgets["update_format_menu"](["flac", "wav"], "wav")
        widgets["update_format_info"]("wav")
        kwargs["bit_depth"].set("24")
        widgets["update_format_menu"](["mp3", "ogg"], "mp3")
        assert kwargs["bit_depth"].get() == "auto"


class TestSharedParameterRows:
    """Changed in 4.1.0: W2-5 rows match the Master Driver card."""

    def test_rate_mode_and_bitrate_share_one_row(self, parent: tk.Frame) -> None:
        kwargs, _ = _build(parent)
        rate_combo = next(
            combo
            for combo in _all_combos(parent)
            if str(combo.cget("textvariable")) == str(kwargs["rate_mode"])
        )
        bitrate_entry = next(
            entry
            for entry in _all_entries(parent)
            if str(entry.cget("textvariable")) == str(kwargs["bitrate_kbps"])
        )
        rate_cell = rate_combo.master
        bitrate_cell = bitrate_entry.master
        assert rate_cell is not bitrate_cell
        assert rate_cell.master is bitrate_cell.master
        assert str(rate_cell.pack_info()["side"]) == "left"
        assert str(bitrate_cell.pack_info()["side"]) == "left"

    def test_the_bit_depth_reset_caption_is_amber_and_names_the_format(
        self, parent: tk.Frame
    ) -> None:
        kwargs, widgets = _build(parent)
        widgets["update_format_menu"](["wav"], "wav")
        kwargs["bit_depth"].set("24")
        widgets["update_format_menu"](["mp3", "ogg"], "mp3")

        caption = converter_parameters.bit_depth_reset_caption("24", "mp3")
        matches = [
            label for label in _all_labels(parent) if str(label.cget("text")) == caption
        ]
        assert len(matches) == 1
        assert str(matches[0].cget("fg")) == styles.AMBER

    def test_the_delete_warning_is_visible(self, parent: tk.Frame) -> None:
        _build(parent)
        warnings = [
            label
            for label in _all_labels(parent)
            if str(label.cget("text")) == converter_parameters.DELETE_WARNING
        ]
        assert len(warnings) == 1
        assert str(warnings[0].cget("fg")) == styles.COLOR_ERROR


class TestDitherControl:
    """The TPDF dither opt-out checkbox (plan E1, decision D1 option A)."""

    @staticmethod
    def _find_dither_box(parent: tk.Widget) -> tk.Checkbutton:
        boxes = [
            b
            for b in _all_checkbuttons(parent)
            if "dither" in str(b.cget("text")).lower()
        ]
        assert len(boxes) == 1, f"expected one dither checkbox, got {len(boxes)}"
        return boxes[0]

    def test_checkbox_present(self, parent: tk.Frame) -> None:
        _, _ = _build(parent)
        assert self._find_dither_box(parent) is not None

    def test_defaults_to_on(self, parent: tk.Frame) -> None:
        """Dither is the always-on default; the checkbox is only an opt-out."""
        kwargs, _ = _build(parent)
        assert kwargs["dither"].get() is True

    def test_bound_to_the_supplied_var(self, parent: tk.Frame) -> None:
        """The widget must write through to the app's own BooleanVar."""
        kwargs, _ = _build(parent)
        box = self._find_dither_box(parent)
        box.invoke()
        assert kwargs["dither"].get() is False
        box.invoke()
        assert kwargs["dither"].get() is True

    def test_checkbox_is_enabled_for_every_output_format(
        self, parent: tk.Frame
    ) -> None:
        """Unlike bit depth, this is not gated on format: the depth reduction
        that AIFF performs internally needs it just as much as WAV does."""
        _, widgets = _build(parent)
        widgets["update_format_menu"](["flac", "wav"], "wav")
        assert str(self._find_dither_box(parent).cget("state")) != "disabled"


class TestAlacFormatDescription:
    """A2 (R-02) — the ALAC description reaches the widget the user reads.

    The label text comes from `format_info` through two routes: the
    `<<ComboboxSelected>>` handler, and `update_format_menu`, which the app
    calls when it narrows the menu from scanned input (a programmatic pre-fill
    that never fires the widget event).  Both are exercised here on real
    widgets, because a description that only exists in `format_info` is not a
    description the user ever sees.
    """

    def test_alac_description_names_the_m4a_parent(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)

        widgets["update_format_info"]("alac")

        texts = _descendant_texts(parent)
        assert any(".m4a" in text and "container" in text.lower() for text in texts), (
            texts
        )

    def test_prefill_route_updates_the_description(self, parent: tk.Frame) -> None:
        """`update_format_menu` is the pre-fill route; it must update the label."""
        _, widgets = _build(parent)

        widgets["update_format_menu"](list(ALL_FORMATS), "alac")

        texts = _descendant_texts(parent)
        assert any("ALAC" in text and ".m4a" in text for text in texts), texts


class TestEncodingControls:
    """WP-4: the new controls are present, bound and offer the shared lists."""

    @staticmethod
    def _find(widget: tk.Misc, cls: type) -> list[tk.Misc]:
        found = []
        if isinstance(widget, cls):
            found.append(widget)
        for child in widget.winfo_children():
            found.extend(TestEncodingControls._find(child, cls))
        return found

    def test_controls_bound_to_their_variables(self, parent: tk.Frame) -> None:
        vars_ = _make_vars(parent)
        kwargs, _widgets = _build(
            parent,
            **{
                "bitrate_kbps": vars_["bitrate_kbps"],
                "rate_mode": vars_["rate_mode"],
                "resampler": vars_["resampler"],
                "copy_stream": vars_["copy_stream"],
                "overwrite": vars_["overwrite"],
            },
        )
        entries = self._find(parent, tk.Entry)
        combos = self._find(parent, ttk.Combobox)
        checks = self._find(parent, tk.Checkbutton)
        bitrate_var = str(vars_["bitrate_kbps"])
        assert any(str(e.cget("textvariable")) == bitrate_var for e in entries)
        combo_vars = [str(c.cget("textvariable")) for c in combos]
        assert str(vars_["rate_mode"]) in combo_vars
        assert str(vars_["resampler"]) in combo_vars
        assert str(vars_["overwrite"]) in combo_vars
        assert any(str(c.cget("variable")) == str(vars_["copy_stream"]) for c in checks)
        rate_combo = next(
            c for c in combos if str(c.cget("textvariable")) == str(vars_["rate_mode"])
        )
        resampler_combo = next(
            c for c in combos if str(c.cget("textvariable")) == str(vars_["resampler"])
        )
        overwrite_combo = next(
            c for c in combos if str(c.cget("textvariable")) == str(vars_["overwrite"])
        )
        assert tuple(rate_combo.cget("values")) == ("auto", "vbr", "cbr")
        assert tuple(resampler_combo.cget("values")) == ("soxr", "swr")
        assert tuple(overwrite_combo.cget("values")) == (
            "ask",
            "replace",
            "skip",
            "rename",
        )
        assert kwargs["overwrite"].get() == "ask"

    def test_defaults_are_cli_compatible(self, parent: tk.Frame) -> None:
        _build(parent)
        vars_ = _make_vars(parent)
        assert vars_["rate_mode"].get() == "auto"
        assert vars_["resampler"].get() == "soxr"
        assert vars_["copy_stream"].get() is False


class TestSetupScrolls:
    """The settings scroll so the tab fits the window it opens at (3.3.0)."""

    def test_the_tab_fits_the_default_window_height(self, parent: tk.Frame) -> None:
        _, widgets = _build(parent)
        start_btn = widgets["start_btn"]
        tab = start_btn.master
        tab.update_idletasks()

        assert tab.winfo_reqheight() <= SuiteApp.window_size[1]
        assert tab.scrolled_body is not None

    def test_the_start_button_sits_below_the_settings(self, parent: tk.Frame) -> None:
        """The button packs to the bottom edge, so it renders under the column.

        Pack reserves the bottom strip before the expanding column claims the
        rest of the cavity, so the button is laid out below the settings; a
        top-packed strip would render above them, between the settings and the
        run controls.
        """
        _, widgets = _build(parent)
        start_btn = widgets["start_btn"]
        body = start_btn.master.scrolled_body
        assert body is not None
        assert str(start_btn.pack_info()["side"]) == "bottom"
        assert str(body.pack_info()["side"]) == "top"
        assert int(str(body.pack_info()["expand"])) == 1

    def test_the_explanation_box_is_gone(self, parent: tk.Frame) -> None:
        """The formats/behaviour summary now lives in the user guide."""
        _, _ = _build(parent)
        joined = " ".join(_descendant_texts(parent))
        assert "Supported input formats" not in joined
        assert "Lossy to lossless conversion" not in joined

    def test_the_start_button_is_outside_the_scrolling_column(
        self, parent: tk.Frame
    ) -> None:
        _, widgets = _build(parent)
        start_btn = widgets["start_btn"]
        tab = start_btn.master
        body = tab.scrolled_body
        assert body is not None
        assert tab.pack_slaves().index(start_btn) < tab.pack_slaves().index(body)


class TestGuideLinks:
    """The Setup explanations are single-line Guide links (Phase 5)."""

    def test_explanations_are_guide_links(self, parent: tk.Frame) -> None:
        _build(parent)
        widgets = list(iter_widgets(parent))
        links = guide_link_pairs(parent)
        assert (
            "music_format_converter.setup.output",
            "Guide: Output Directory",
        ) in links
        assert ("music_format_converter.quality", "Guide: Quality Options") in links
        assert (
            "music_format_converter.setup.sample_rate",
            "Guide: Sample Rate",
        ) in links
        assert (
            "music_format_converter.setup.bit_depth",
            "Guide: Bit Depth",
        ) in links
        assert (
            "music_format_converter.setup.mp3_loudness",
            "Guide: MP3 loudness",
        ) in links
        assert len([link for link in links if link[0].endswith("mp3_loudness")]) == 1
        assert (
            "music_format_converter.setup.dither",
            "Guide: Dither",
        ) in links
        assert (
            "music_format_converter.setup.encoding",
            "Guide: Encoding Options",
        ) in links
        assert (
            "music_format_converter.setup.overwrite",
            "Guide: Overwrite Rule",
        ) in links
        texts = [
            str(w.cget("text"))
            for w in widgets
            if "text" in w.keys() and not isinstance(w, GuideLink)
        ]
        assert not any("Highest = best quality" in text for text in texts)
        assert not any("source = keep the input" in text for text in texts)
        assert not any("WAV output only; auto" in text for text in texts)
        assert not any("lossless, no re-encode" in text for text in texts)
        assert not any("MP3 output only" in text for text in texts)
        assert not any("recommended: prevents distortion" in text for text in texts)


class TestFieldOrder:
    """Each controlling field sits above the fields it decides (3.7.0, D42)."""

    @staticmethod
    def _assert_once(texts: list[str], label: str) -> int:
        assert texts.count(label) == 1, (
            f"expected one {label!r}, got {texts.count(label)}"
        )
        return texts.index(label)

    def test_output_format_precedes_format_dependent_fields(
        self, parent: tk.Frame
    ) -> None:
        _build(parent)
        texts = _descendant_texts(parent)
        fmt = self._assert_once(texts, "Output Format:")
        for label in (
            "Quality Preset:",
            "Rate Mode:",
            "Bitrate (kbps):",
            "Stream copy (remux, no re-encode)",
            "Sample Rate:",
            "Resampler:",
            "Bit Depth:",
            "Normalize MP3 output to target loudness",
            "Apply TPDF dither when reducing bit depth",
        ):
            assert fmt < self._assert_once(texts, label), label

    def test_stream_copy_precedes_the_encode_settings_it_bypasses(
        self, parent: tk.Frame
    ) -> None:
        _build(parent)
        texts = _descendant_texts(parent)
        copy = self._assert_once(texts, "Stream copy (remux, no re-encode)")
        for label in (
            "Quality Preset:",
            "Rate Mode:",
            "Bitrate (kbps):",
            "Sample Rate:",
            "Resampler:",
            "Bit Depth:",
        ):
            assert copy < self._assert_once(texts, label), label

    def test_rate_mode_precedes_bitrate(self, parent: tk.Frame) -> None:
        _build(parent)
        texts = _descendant_texts(parent)
        assert self._assert_once(texts, "Rate Mode:") < self._assert_once(
            texts, "Bitrate (kbps):"
        )

    def test_sample_rate_precedes_resampler(self, parent: tk.Frame) -> None:
        _build(parent)
        texts = _descendant_texts(parent)
        assert self._assert_once(texts, "Sample Rate:") < self._assert_once(
            texts, "Resampler:"
        )

    def test_normalize_mp3_precedes_target_loudness(self, parent: tk.Frame) -> None:
        _build(parent)
        texts = _descendant_texts(parent)
        assert self._assert_once(
            texts, "Normalize MP3 output to target loudness"
        ) < self._assert_once(texts, "Target Loudness (LUFS):")

    def test_bit_depth_precedes_dither(self, parent: tk.Frame) -> None:
        _build(parent)
        texts = _descendant_texts(parent)
        assert self._assert_once(texts, "Bit Depth:") < self._assert_once(
            texts, "Apply TPDF dither when reducing bit depth"
        )
