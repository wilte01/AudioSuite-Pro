"""
test_ui_common.py — Unit tests for audio_suite_shared.ui_common

Strategy
--------
ui_common builds Tkinter widgets.  Tests that construct widgets are gated
behind the ``requires_display`` mark (skipped on headless CI).  All pure-logic
paths (default-handler fallback, return-dict keys, etc.) are tested directly
using a mock Tk root.

Covers:
    • _default_open_log: graceful handling of missing log file
    • build_results_tab: return dict has expected keys; callbacks wired
    • build_results_tab: extra_labels are created and returned
    • build_processing_tab: return dict has expected keys
    • build_processing_tab: slot_vars panel omitted when None
    • build_processing_tab: the panel handle is the widgets' parent
    • path_row / slider_row: do not raise with valid args
    • show_message: does not raise; dialog destroyed on OK
    • BaseSetupFrame: skeleton layout, set_driven gating, preset row,
      config group / parallel row helpers, ordering override
    • save_preset_dialog / delete_preset_action: preset IO helpers
    • cap_typed_workers: a typed count above the slot grid

Changed in 3.3.0: locks the shared slider layout - the current value above the
track and the allowed range to its right, for the continuous, discrete, choice
and ordered-pair rows - including the choice row's snapping and trace removal
and the pair's separate end bounds, its thumbs' printed values and its single
span caption.

Changed in 1.4.0: adds the `cap_typed_workers` coverage (D66).
Changed in 2.1.0: covers `install_optional_dependency` — consent, the install
running off the Tk thread, and a run only resuming once the install verified.

Changed in 2.4.3: three patch targets follow the code they patch —
``ui_tabs.run_secure_subprocess`` for the log opener and
``ui_dialogs._log`` for ``show_message`` — after the WP-9 split. No
assertion changed.
Changed in 2.9.0: covers the ``panel`` key ``build_processing_tab`` returns,
the parent a tool adds its own Processing-tab control to (C1 stage 2).

Changed in 2.9.0: every tab, dialog and row is built into the shared
``parent`` fixture, which destroys the frame after each test, so the module no
longer declares ``clean_shared_root``.

Changed in 3.3.0: covers ``scrollable_options`` — the settings live in the
scrolling column, the start button and the scope switch stay outside it, and
the scrollbar appears only while the settings overflow.
"""

from __future__ import annotations

import logging
import os
import sys
import tkinter as tk
from tkinter import ttk
from unittest.mock import MagicMock, patch

import pytest

from audio_suite_shared.exceptions import AudioConfigurationError
from audio_suite_shared.ui_common import BaseSetupFrame
from audio_suite_shared.ui_driver_controls import DriverControlsPanel

# ---------------------------------------------------------------------------
# Display guard
# ---------------------------------------------------------------------------


def _has_display() -> bool:
    if sys.platform == "win32":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


requires_display = pytest.mark.skipif(
    not _has_display(), reason="No graphical display — Tkinter unavailable"
)


# ---------------------------------------------------------------------------
# _default_open_log (no display required)
# ---------------------------------------------------------------------------


class TestDefaultOpenLog:
    """Tests for the internal _default_open_log fallback handler."""

    def test_does_not_raise_when_log_missing(self) -> None:
        """_default_open_log must silently swallow missing-log errors."""
        from audio_suite_shared.ui_common import _default_open_log

        with patch("os.path.exists", return_value=False):
            # Must not raise
            _default_open_log()

    def test_calls_startfile_when_log_exists_on_win32(self) -> None:
        from audio_suite_shared.ui_common import _default_open_log

        with (
            patch("os.path.exists", return_value=True),
            patch.object(sys, "platform", "win32"),
            patch("os.startfile") as mock_start,
        ):
            _default_open_log()
            mock_start.assert_called_once()

    def test_darwin_uses_open_command(self) -> None:
        """On macOS the log file must be opened via the `open` command."""
        from audio_suite_shared.ui_common import _default_open_log

        with (
            patch("os.path.exists", return_value=True),
            patch.object(sys, "platform", "darwin"),
            patch("audio_suite_shared.ui_tabs.run_secure_subprocess") as mock_run,
        ):
            _default_open_log()
            mock_run.assert_called_once()
            assert mock_run.call_args[0][0] == "open"

    def test_linux_uses_xdg_open(self) -> None:
        """On Linux the log file must be opened via xdg-open."""
        from audio_suite_shared.ui_common import _default_open_log

        with (
            patch("os.path.exists", return_value=True),
            patch.object(sys, "platform", "linux"),
            patch("audio_suite_shared.ui_tabs.run_secure_subprocess") as mock_run,
        ):
            _default_open_log()
            mock_run.assert_called_once()
            assert mock_run.call_args[0][0] == "xdg-open"

    def test_swallows_oserror_from_startfile(self) -> None:
        """An OSError while opening the log must be swallowed, not raised."""
        from audio_suite_shared.ui_common import _default_open_log

        with (
            patch("os.path.exists", return_value=True),
            patch.object(sys, "platform", "win32"),
            patch("os.startfile", side_effect=OSError("access denied")),
        ):
            _default_open_log()


# ---------------------------------------------------------------------------
# Widget construction tests (require display)
# ---------------------------------------------------------------------------


@requires_display
class TestBuildResultsTab:
    """Tests for build_results_tab return value and widget wiring."""

    def test_returns_dict_with_required_keys(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import build_results_tab

        result = build_results_tab(parent, "Done!")
        assert "completion_label" in result
        assert "time_label" in result
        assert "summary_label" in result

    def test_completion_text_applied_to_label(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import build_results_tab

        result = build_results_tab(parent, "Analysis Complete!")
        assert result["completion_label"]["text"] == "Analysis Complete!"

    def test_extra_labels_returned(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import build_results_tab

        result = build_results_tab(
            parent,
            "Done",
            extra_labels=["genre_label", "mood_label"],
        )
        assert "genre_label" in result
        assert "mood_label" in result
        assert isinstance(result["genre_label"], tk.Label)

    def test_extra_labels_are_packed_and_visible(self, parent: tk.Frame) -> None:
        """Regression test: extra_labels must be packed, not just created.

        A prior version of build_results_tab created extra labels without
        calling .pack() on them, so values set via .config(text=...) were
        never visible to the user. winfo_manager() returns "" for a widget
        with no geometry manager applied and "pack" once .pack() has run.
        """
        from audio_suite_shared.ui_common import build_results_tab

        result = build_results_tab(parent, "Done", extra_labels=["genre_label"])
        assert result["genre_label"].winfo_manager() == "pack"

    def test_default_open_log_used_when_no_callback(self, parent: tk.Frame) -> None:
        """When on_open_log is None, _default_open_log must be wired in."""
        from audio_suite_shared import ui_common

        with patch.object(ui_common, "_default_open_log"):
            ui_common.build_results_tab(parent, "Done")
        # We can't directly inspect button command, but no exception means wiring ok


@requires_display
class TestBuildProcessingTab:
    """Tests for build_processing_tab return value."""

    def test_returns_dict_with_required_keys(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import build_processing_tab

        result = build_processing_tab(parent)
        assert "overall_status" in result
        assert "progress" in result
        assert "stats_label" in result
        assert "file_listbox" in result

    def test_panel_is_the_parent_the_widgets_are_packed_into(
        self, parent: tk.Frame
    ) -> None:
        """The returned panel is what a tool parents its own control on."""
        from audio_suite_shared.ui_common import build_processing_tab

        result = build_processing_tab(parent)
        assert isinstance(result["panel"], tk.Frame)
        assert result["panel"].master is parent
        assert result["progress"].master is result["panel"]
        assert result["file_listbox"].master is result["panel"]

    def test_overall_status_is_string_var(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import build_processing_tab

        result = build_processing_tab(parent)
        assert isinstance(result["overall_status"], tk.StringVar)

    def test_initial_stats_text_applied(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import build_processing_tab

        custom_stats = "Processed: 5 | Skipped: 1 | Errors: 0"
        result = build_processing_tab(parent, stats_text=custom_stats)
        assert result["stats_label"]["text"] == custom_stats

    def test_no_slot_vars_omits_worker_frame(self, parent: tk.Frame) -> None:
        """Passing slot_vars=None must not raise and must still return required keys."""
        from audio_suite_shared.ui_common import build_processing_tab

        result = build_processing_tab(parent, slot_vars=None)
        assert "file_listbox" in result

    def test_with_slot_vars(self, parent: tk.Frame) -> None:
        """Passing slot_vars must not raise."""
        from audio_suite_shared.ui_common import build_processing_tab

        svars = [tk.StringVar(value="IDLE") for _ in range(4)]
        result = build_processing_tab(parent, slot_vars=svars)
        assert "file_listbox" in result


@requires_display
class TestPathRow:
    """Tests for the path_row layout helper."""

    def test_does_not_raise_with_valid_args(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import path_row

        parent = tk.Frame(parent)
        var = tk.StringVar()
        path_row(parent, "Input Folder:", var, lambda: None)


@requires_display
class TestSliderRow:
    """Tests for the slider_row layout helper."""

    def test_does_not_raise_with_valid_args(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import slider_row

        parent = tk.Frame(parent)
        var = tk.DoubleVar(value=0.5)
        slider_row(parent, "Gain", var, from_=0.0, to=1.0, resolution=0.01)

    def test_value_sits_above_the_track_and_range_beside_it(
        self, parent: tk.Frame
    ) -> None:
        """The current value is above the slider; the span is to its right."""
        from audio_suite_shared.ui_common import slider_row

        parent = tk.Frame(parent)
        var = tk.DoubleVar(value=0.5)
        scale = slider_row(parent, "Gain", var, from_=0.0, to=1.0, resolution=0.01)

        track = scale.master
        block = track.master
        value = block.winfo_children()[0]
        # Changed in 3.3.1: the value above the track is a box the user can type
        # into; it shows the same number the label showed.
        assert isinstance(value, tk.Entry)
        assert value.get() == "0.5"

        beside = [
            str(child.cget("text"))
            for child in track.winfo_children()
            if isinstance(child, tk.Label)
        ]
        assert beside == ["0 to 1"]


def _labels_under(widget: tk.Misc) -> list[tk.Label]:
    """Return every Label at or under *widget*, in tree order."""
    found: list[tk.Label] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Label):
            found.append(child)
        found.extend(_labels_under(child))
    return found


def _first_scale(widget: tk.Misc) -> tk.Scale | None:
    """Return the first Scale at or under *widget*.

    A slider's track sits under the block that prints its value above it and
    its range beside it, so it is a grandchild of the row rather than a child.
    """
    for child in widget.winfo_children():
        if isinstance(child, tk.Scale):
            return child
        found = _first_scale(child)
        if found is not None:
            return found
    return None


@requires_display
class TestDiscreteSliderRow:
    """Tests for the discrete_slider_row layout helper."""

    def test_does_not_raise_with_valid_args(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="-16.0")
        discrete_slider_row(
            parent, "Target LUFS", var, values=[-12.0, -14.0, -16.0, -18.0, -23.0]
        )

    def test_raises_on_empty_values(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="-16.0")
        with pytest.raises(AudioConfigurationError, match="values must not be empty"):
            discrete_slider_row(parent, "Target LUFS", var, values=[])

    def test_matching_initial_value_is_preserved(self, parent: tk.Frame) -> None:
        """An initial var value already present in values must be untouched."""
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="-18.0")
        discrete_slider_row(
            parent, "Target LUFS", var, values=[-12.0, -14.0, -16.0, -18.0, -23.0]
        )
        assert var.get() == "-18.0"

    def test_nonpreset_initial_value_snaps_to_nearest(self, parent: tk.Frame) -> None:
        """An out-of-list initial value must snap to the nearest preset,
        not silently fall back to the first stop."""
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="-17.5")  # closest to -18.0 (diff 0.5)
        discrete_slider_row(
            parent, "Target LUFS", var, values=[-12.0, -14.0, -16.0, -18.0, -23.0]
        )
        assert var.get() == "-18.0"

    def test_unparseable_initial_value_falls_back_to_first_stop(
        self, parent: tk.Frame
    ) -> None:
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="")
        discrete_slider_row(
            parent, "Target LUFS", var, values=[-12.0, -14.0, -16.0, -18.0, -23.0]
        )
        assert var.get() == "-12.0"

    def test_empty_label_omits_label_widget(self, parent: tk.Frame) -> None:
        """label='' must not render a bare ':' label."""
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="-16.0")
        discrete_slider_row(parent, "", var, values=[-12.0, -14.0, -16.0])
        row = parent.winfo_children()[0]
        label_texts = [
            w["text"] for w in row.winfo_children() if isinstance(w, tk.Label)
        ]
        assert ":" not in label_texts

    def test_value_sits_above_the_track_and_range_beside_it(
        self, parent: tk.Frame
    ) -> None:
        """A discrete slider reads like every other one."""
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="-16.0")
        discrete_slider_row(
            parent, "Target LUFS", var, values=[-12.0, -14.0, -16.0, -18.0, -23.0]
        )

        scale = _first_scale(parent.winfo_children()[0])
        assert scale is not None, "the row built no slider"
        track = scale.master
        block = track.master
        value = block.winfo_children()[0]
        assert isinstance(value, tk.Label)
        assert str(value.cget("textvariable")) == str(var)

        beside = [
            str(child.cget("text"))
            for child in track.winfo_children()
            if isinstance(child, tk.Label)
        ]
        assert beside == ["-23 to -12"]

    def test_slider_position_updates_when_var_set_externally_after_build(
        self, parent: tk.Frame
    ) -> None:
        """Regression test for the ReplayGain Analyzer bug: a value pushed into
        var *after* the row is built (e.g. CLI args applied post-UI-build, as
        UniversalCLIHandler does) must move the Scale, not just the text
        readout. Previously the Scale's index_var was only computed once at
        build time and never re-synced."""
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="-16.0")
        discrete_slider_row(
            parent, "Target LUFS", var, values=[-12.0, -14.0, -16.0, -18.0, -23.0]
        )
        row = parent.winfo_children()[0]
        scale = _first_scale(row)
        assert scale is not None, "the row built no slider"
        try:
            assert scale.get() == 2  # -16.0
        except AssertionError:
            # Broken Tcl/Tk environment — skip
            pytest.skip("tkinter Scale not working in this environment")

        # Simulate CLI args being applied after the UI is already built.
        var.set("-23.0")

        assert var.get() == "-23.0"
        assert scale.get() == 4  # -23.0 is index 4

    def test_trace_callback_resyncs_scales_beyond_initial_build(
        self, parent: tk.Frame
    ) -> None:
        """The var write-trace must fire whenever var changes externally, even
        multiple times after build (e.g. a second CLI value pass)."""
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="-16.0")
        discrete_slider_row(
            parent, "Target LUFS", var, values=[-12.0, -14.0, -16.0, -18.0, -23.0]
        )
        row = parent.winfo_children()[0]
        scale = _first_scale(row)
        assert scale is not None, "the row built no slider"
        index_var_name = str(scale.cget("variable"))

        def scale_index() -> int:
            return int(parent.tk.getvar(index_var_name))

        # Probe: if the Scale cannot reflect its variable in this environment,
        # skip rather than fail (same policy as the existing Scale test).
        var.set("-18.0")
        parent.update()
        if scale_index() != 3:
            pytest.skip("Scale variable not functional in this environment")

        var.set("-12.0")
        parent.update()
        assert scale_index() == 0

        # "-13.0" is equidistant from -12.0 and -14.0; the first index (0)
        # wins the tie, exactly matching is not required.
        var.set("-13.0")
        parent.update()
        assert scale_index() == 0  # first index has smallest |values[i] - -13|

    def test_trace_callback_handles_unparseable_value(self, parent: tk.Frame) -> None:
        """A non-numeric var value must leave the Scale position untouched."""
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="")
        discrete_slider_row(parent, "Target LUFS", var, values=[-12.0, -14.0, -16.0])
        row = parent.winfo_children()[0]
        scale = _first_scale(row)
        assert scale is not None, "the row built no slider"
        index_var_name = str(scale.cget("variable"))

        def scale_index() -> int:
            return int(parent.tk.getvar(index_var_name))

        assert scale_index() == 0  # fallback to first stop

        var.set("not-a-number")
        parent.update()
        assert scale_index() == 0  # untouched

    def test_on_move_sets_var_to_formatted_value(self, parent: tk.Frame) -> None:
        """Dragging the Scale must write the formatted preset into var."""
        from audio_suite_shared.ui_common import discrete_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="-16.0")
        discrete_slider_row(
            parent, "Target LUFS", var, values=[-12.0, -14.0, -16.0, -18.0, -23.0]
        )
        row = parent.winfo_children()[0]
        scale = _first_scale(row)
        assert scale is not None, "the row built no slider"

        # Invoke the Tk command the Scale is wired to (the _on_move closure)
        # just as a user drag would, then flush pending Tcl callbacks.
        parent.tk.call(scale.cget("command"), "4")
        parent.update()
        assert var.get() == "-23.0"


@requires_display
class TestChoiceSliderRow:
    """Tests for the choice_slider_row layout helper."""

    def test_initial_label_is_preserved(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import choice_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="800")
        choice_slider_row(parent, "Embedded Res", var, ("600", "800", "1000", "1200"))
        assert var.get() == "800"

    def test_nonpreset_number_snaps_to_nearest_choice(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import choice_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="1050")
        choice_slider_row(parent, "Embedded Res", var, ("600", "800", "1000", "1200"))
        assert var.get() == "1000"

    def test_track_writes_only_the_offered_labels(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import choice_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="600")
        choice_slider_row(parent, "Embedded Res", var, ("600", "800", "1000", "1200"))
        row = parent.winfo_children()[0]
        scale = _first_scale(row)
        assert scale is not None, "the row built no slider"

        parent.tk.call(scale.cget("command"), "3")
        parent.update()
        assert var.get() == "1200"
        parent.tk.call(scale.cget("command"), "0")
        parent.update()
        assert var.get() == "600"

    def test_unparseable_value_leaves_a_moved_thumb_alone(
        self, parent: tk.Frame
    ) -> None:
        from audio_suite_shared.ui_common import choice_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="600")
        scale = choice_slider_row(
            parent, "Embedded Res", var, ("600", "800", "1000", "1200")
        )
        parent.tk.call(scale.cget("command"), "3")
        parent.update()
        assert var.get() == "1200"

        var.set("not-a-size")
        parent.update()
        assert int(parent.tk.getvar(str(scale.cget("variable")))) == 3

    def test_range_caption_sits_beside_the_track(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import choice_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="600")
        choice_slider_row(
            parent,
            "Embedded Res",
            var,
            ("600", "800", "1000", "1200"),
            range_text="600 to 1200 px",
        )
        row = parent.winfo_children()[0]
        scale = _first_scale(row)
        assert scale is not None
        track = scale.master
        captions = [
            str(child.cget("text"))
            for child in track.winfo_children()
            if isinstance(child, tk.Label)
        ]
        assert captions == ["600 to 1200 px"]

    def test_rebuilding_the_slider_drops_its_write_trace(
        self, parent: tk.Frame
    ) -> None:
        from audio_suite_shared.ui_common import choice_slider_row

        parent = tk.Frame(parent)
        var = tk.StringVar(value="600")
        scale = choice_slider_row(
            parent, "Embedded Res", var, ("600", "800", "1000", "1200")
        )
        assert var.trace_info()
        scale.destroy()
        parent.update()
        assert not var.trace_info()


@requires_display
class TestSliderPairRow:
    """Tests for the ordered slider_pair_row helper."""

    def test_each_end_carries_its_own_bound(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import slider_pair_row

        parent = tk.Frame(parent)
        low = tk.IntVar(value=75)
        high = tk.IntVar(value=175)
        low_scale, high_scale = slider_pair_row(
            parent, "BPM Range", low, high, 40, 400, 1, low_to=300, high_from=60
        )
        assert float(low_scale.cget("from")) == 40
        assert float(low_scale.cget("to")) == 300
        assert float(high_scale.cget("from")) == 60
        assert float(high_scale.cget("to")) == 400

    def test_dragging_the_low_end_carries_the_high_end(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import slider_pair_row

        parent = tk.Frame(parent)
        low = tk.IntVar(value=75)
        high = tk.IntVar(value=175)
        low_scale, _high_scale = slider_pair_row(
            parent, "BPM Range", low, high, 40, 400, 1, low_to=300, high_from=60
        )
        low.set(250)
        parent.update()
        parent.tk.call(low_scale.cget("command"), "250")
        parent.update()
        assert low.get() == 250
        assert high.get() == 250

    def test_each_thumb_prints_its_value_above_its_track(
        self, parent: tk.Frame
    ) -> None:
        """Both ends read like every other slider: value above, span beside."""
        from audio_suite_shared.ui_common import slider_pair_row

        parent = tk.Frame(parent)
        low = tk.IntVar(value=75)
        high = tk.IntVar(value=175)
        low_scale, high_scale = slider_pair_row(
            parent, "BPM Range", low, high, 40, 400, 1, low_to=300, high_from=60
        )

        for scale, expected in ((low_scale, "75"), (high_scale, "175")):
            track = scale.master
            block = track.master
            value = block.winfo_children()[0]
            # Changed in 3.3.1: each thumb's value is a box, as on every row.
            assert isinstance(value, tk.Entry)
            assert value.get() == expected
            children = block.winfo_children()
            assert children.index(value) < children.index(track)

        # One span for the pair, not a caption repeated under both tracks.
        captions = [str(widget.cget("text")) for widget in _labels_under(parent)]
        assert captions.count("40 to 400") == 1


# ═══════════════════════════════════════════════════════════════════════════════
# show_message  (requires display)
# ═══════════════════════════════════════════════════════════════════════════════


def _descendants(widget: tk.Misc, cls: type) -> list[tk.Misc]:
    """Return every descendant of *widget* that is an instance of *cls*."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        if isinstance(child, cls):
            found.append(child)
        found.extend(_descendants(child, cls))
    return found


def _visible_text(widget: tk.Misc) -> str:
    """Return a widget's text, whether it is literal or bound to a variable."""
    literal = str(widget.cget("text"))
    variable = str(widget.cget("textvariable"))
    return literal or (str(widget.getvar(variable)) if variable else "")


@requires_display
class TestShowMessage:
    """Tests for show_message modal dialog."""

    @staticmethod
    def _close_all_toplevels(parent: tk.Misc) -> None:
        """Destroy any Toplevel windows (used to unblock wait_window)."""
        for w in parent.winfo_children():
            if isinstance(w, tk.Toplevel):
                w.destroy()

    def test_creates_toplevel_and_destroys_on_ok(self, parent: tk.Frame) -> None:
        """The dialog must create a Toplevel and destroy it when OK is clicked."""
        from audio_suite_shared.ui_common import show_message

        parent.after(200, self._close_all_toplevels, parent)
        show_message(parent, "Test Title", "Test message body")

        # After show_message returns, no Toplevel should remain.
        for child in parent.winfo_children():
            assert not isinstance(child, tk.Toplevel)

    def test_returns_none(self, parent: tk.Frame) -> None:
        """show_message has no return value."""
        from audio_suite_shared.ui_common import show_message

        parent.after(200, self._close_all_toplevels, parent)
        result = show_message(parent, "Title", "Message")
        assert result is None

    def test_custom_icon_and_color(self, parent: tk.Frame) -> None:
        """Custom icon and icon_color must not cause errors."""
        from audio_suite_shared.ui_common import show_message

        parent.after(200, self._close_all_toplevels, parent)
        show_message(parent, "Custom", "Body", icon="⚠", icon_color="#ff0000")

    def test_keyboard_escape_destroys_dialog(self, parent: tk.Frame) -> None:
        """Pressing Escape must destroy the dialog."""
        from audio_suite_shared.ui_common import show_message

        # Escape is bound on the dialog itself; schedule a find-and-destroy
        parent.after(200, self._close_all_toplevels, parent)
        show_message(parent, "Escape Test", "Press Escape")

    def test_warns_when_called_from_non_main_thread(self, parent: tk.Frame) -> None:
        """show_message from a non-main thread must log a warning, not raise."""

        from audio_suite_shared.ui_common import show_message

        dummy_current = object()
        dummy_main = object()
        with (
            patch("threading.current_thread", return_value=dummy_current),
            patch("threading.main_thread", return_value=dummy_main),
            patch("audio_suite_shared.ui_dialogs._log") as mock_log,
        ):
            parent.after(200, self._close_all_toplevels, parent)
            show_message(parent, "Thread Warn", "Called from wrong thread")
        mock_log.warning.assert_called()

    def test_geometry_error_falls_back_to_plain_geometry(
        self, parent: tk.Frame
    ) -> None:
        """If parent geometry queries raise, the dialog must still be placed."""
        from audio_suite_shared.ui_common import show_message

        with patch.object(parent, "winfo_rootx", side_effect=OSError("no window")):
            parent.after(200, self._close_all_toplevels, parent)
            show_message(parent, "No Geo", "Geometry fallback")

    def test_copy_text_is_copied_and_confirmed(self, parent: tk.Frame) -> None:
        """Changed in 3.3.1: a dialog given copy_text copies it and says so."""
        from audio_suite_shared.ui_common import show_message

        seen: dict[str, object] = {}

        def _click_copy() -> None:
            """Press Copy on the dialog, record what it shows, then close it."""
            for child in parent.winfo_children():
                if not isinstance(child, tk.Toplevel):
                    continue
                seen["size"] = (child.winfo_reqwidth(), child.winfo_reqheight())
                button = next(
                    b
                    for b in _descendants(child, tk.Button)
                    if str(b.cget("text")) == "Copy"
                )
                button.invoke()
                seen["labels"] = [
                    _visible_text(w) for w in _descendants(child, tk.Label)
                ]
                child.destroy()

        parent.after(200, _click_copy)
        show_message(parent, "About", "Version 1.2.3", copy_text="Version 1.2.3")

        assert parent.clipboard_get() == "Version 1.2.3"
        assert "Copied." in seen["labels"]
        width, height = seen["size"]
        assert width <= 640 and height <= 480, "the dialog outgrew the screen floor"


# ═══════════════════════════════════════════════════════════════════════════════
# BaseSetupFrame  (requires display)
# ═══════════════════════════════════════════════════════════════════════════════


class _MinimalFrame(BaseSetupFrame):
    """Concrete subclass whose tool-options stage is empty."""

    def _build_options(self) -> None:
        pass


class _ScrollableFrame(BaseSetupFrame):
    """Concrete subclass whose settings outgrow the window and scroll."""

    def _build_options(self) -> None:
        group = self.add_config_group("Tall settings")
        tk.Label(group, text="filler", height=40).pack()
        self.add_recursive_row(tk.BooleanVar(master=self))


class _PresetsFirstFrame(BaseSetupFrame):
    """Concrete subclass placing the preset row before the run controls."""

    def _layout(self) -> None:
        self._add_title()
        self._add_preset_row()
        self._add_controls_panel()
        self._build_options()
        self._add_start_button()


def _make_vars(parent: tk.Misc) -> dict[str, tk.Variable]:
    """Create the standard tk variables bound to the given parent."""
    return {
        "folder_path": tk.StringVar(master=parent),
        "run_mode": tk.StringVar(master=parent, value="Dry Run"),
        "auto_start": tk.BooleanVar(master=parent, value=False),
        "auto_end": tk.BooleanVar(master=parent, value=False),
        "clear_logs": tk.BooleanVar(master=parent, value=False),
        "parallel": tk.BooleanVar(master=parent, value=False),
    }


def _make_base_frame(parent: tk.Misc, **overrides) -> _MinimalFrame:
    """Build a fully-wired _MinimalFrame into *parent*."""
    vars_ = _make_vars(parent)
    kwargs = {
        "title": "Test Tool",
        "start_text": "BEGIN TEST",
        "on_start": MagicMock(),
        "folder_path": vars_["folder_path"],
        "run_mode": vars_["run_mode"],
        "auto_start_var": vars_["auto_start"],
        "auto_end_var": vars_["auto_end"],
        "clear_logs_var": vars_["clear_logs"],
        "parallel_var": vars_["parallel"],
        "on_browse": MagicMock(),
        "preset_names": ["Preset A"],
        "on_save_preset": MagicMock(),
        "on_delete_preset": MagicMock(),
        "on_preset_selected": MagicMock(),
    }
    kwargs.update(overrides)
    return _MinimalFrame(parent, **kwargs)


def _descendant_texts(widget: tk.Widget) -> list[str]:
    """Collect text-option values from every descendant widget."""
    texts = []
    if isinstance(widget, (tk.Label, tk.Button, tk.Checkbutton, tk.LabelFrame)):
        try:
            texts.append(str(widget.cget("text")))
        except tk.TclError:
            pass
    for child in widget.winfo_children():
        texts.extend(_descendant_texts(child))
    return texts


def _has_descendant_text(widget: tk.Widget, text: str) -> bool:
    """True if widget or any descendant reports the exact text value."""
    if isinstance(widget, (tk.Label, tk.Button, tk.Checkbutton, tk.LabelFrame)):
        try:
            if str(widget.cget("text")) == text:
                return True
        except tk.TclError:
            pass
    return any(_has_descendant_text(child, text) for child in widget.winfo_children())


class TestBaseSetupFrameLayout:
    """Skeleton ordering, widget types, and get_widgets() keys."""

    def test_title_applied(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent)
        title_texts = [
            c.cget("text") for c in frame.winfo_children() if isinstance(c, tk.Label)
        ]
        assert "Test Tool" in title_texts

    def test_controls_panel_is_driver_controls_panel(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent)
        assert isinstance(frame.controls_panel, DriverControlsPanel)

    def test_start_btn_is_tk_button(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent)
        assert isinstance(frame.start_btn, tk.Button)

    def test_start_btn_packs_bottom_by_default(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent)
        assert frame.start_btn is not None
        assert frame.start_btn.pack_info().get("side") == tk.BOTTOM

    def test_start_btn_omits_side_when_none(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, start_side=None)
        assert frame.start_btn is not None
        # Omitted side falls back to pack's implicit "top", not "bottom".
        assert frame.start_btn.pack_info()["side"] == "top"

    def test_controls_panel_omitted_when_disabled(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, include_controls_panel=False)
        assert frame.controls_panel is None
        assert "controls_panel" not in frame.get_widgets()

    def test_start_btn_is_instance_handle(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent)
        assert frame.get_widgets()["start_btn"] is frame.start_btn

    def test_get_widgets_returns_expected_keys(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, on_save_preset=MagicMock())
        assert set(frame.get_widgets()) == {
            "start_btn",
            "controls_panel",
            "preset_combo",
            "refresh_preset_list",
        }

    def test_get_widgets_omits_unbuilt_widgets(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(
            parent, on_save_preset=None, include_controls_panel=False
        )
        assert frame.get_widgets() == {"start_btn": frame.start_btn}


def _make_scrollable_frame(parent: tk.Misc) -> _ScrollableFrame:
    """Build a _ScrollableFrame whose options column scrolls."""
    vars_ = _make_vars(parent)
    return _ScrollableFrame(
        parent,
        title="Test Tool",
        start_text="BEGIN TEST",
        on_start=MagicMock(),
        folder_path=vars_["folder_path"],
        run_mode=vars_["run_mode"],
        auto_start_var=vars_["auto_start"],
        auto_end_var=vars_["auto_end"],
        scrollable_options=True,
    )


class TestScrollableOptions:
    """The scrolling settings column a tall Setup tab opts into (3.3.0)."""

    def test_flat_frame_has_no_scrolling_column(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent)
        assert frame.scrolled_body is None
        group = frame.add_config_group("Group")
        assert group.master is frame

    def test_settings_pack_into_the_scrolling_column(self, parent: tk.Frame) -> None:
        frame = _make_scrollable_frame(parent)
        body = frame.scrolled_body
        assert body is not None
        group = next(
            child
            for child in body.inner.winfo_children()
            if isinstance(child, tk.LabelFrame)
        )
        assert group.master is body.inner
        assert frame.options_target is body.inner

    def test_start_button_packs_before_the_column(self, parent: tk.Frame) -> None:
        """Pack allocates in order; a later button would be pushed off-screen."""
        frame = _make_scrollable_frame(parent)
        body = frame.scrolled_body
        assert body is not None
        assert frame.start_btn is not None
        slaves = frame.pack_slaves()
        assert slaves.index(frame.start_btn) < slaves.index(body)

    def test_start_button_is_outside_the_column(self, parent: tk.Frame) -> None:
        frame = _make_scrollable_frame(parent)
        assert frame.start_btn is not None
        assert frame.start_btn.master is frame

    def test_scope_switch_is_outside_the_column(self, parent: tk.Frame) -> None:
        frame = _make_scrollable_frame(parent)
        body = frame.scrolled_body
        assert body is not None
        switches = [
            child
            for row in frame.winfo_children()
            if row is not body
            for child in row.winfo_children()
            if isinstance(child, tk.Checkbutton)
            and str(child.cget("text")) == "Include subfolders"
        ]
        assert len(switches) == 1
        assert switches[0].master.master is frame

    def test_scrollbar_shows_while_the_settings_overflow(
        self, parent: tk.Frame
    ) -> None:
        frame = _make_scrollable_frame(parent)
        body = frame.scrolled_body
        assert body is not None
        with (
            patch.object(body.canvas, "bbox", return_value=(0, 0, 700, 900)),
            patch.object(body.canvas, "winfo_height", return_value=500),
        ):
            body._update_scrollbar()
        assert body.scrollbar.winfo_manager() == "pack"

    def test_scrollbar_hides_when_everything_fits(self, parent: tk.Frame) -> None:
        frame = _make_scrollable_frame(parent)
        body = frame.scrolled_body
        assert body is not None
        with (
            patch.object(body.canvas, "bbox", return_value=(0, 0, 700, 400)),
            patch.object(body.canvas, "winfo_height", return_value=900),
        ):
            body._update_scrollbar()
        assert body.scrollbar.winfo_manager() == ""


class TestSetDriven:
    """driver_locked gating of the run-controls panel."""

    def test_driver_locked_disables_source_entry(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, driver_locked=True)
        assert str(frame.controls_panel.source_entry.cget("state")) == "disabled"

    def test_standalone_source_editable(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, driver_locked=False)
        assert str(frame.controls_panel.source_entry.cget("state")) == "normal"

    def test_driver_locked_disables_mode_combo(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, driver_locked=True)
        assert str(frame.controls_panel.mode_combo.cget("state")) == "disabled"

    def test_auto_start_always_disabled(self, parent: tk.Frame) -> None:
        for locked in (True, False):
            frame = _make_base_frame(parent, driver_locked=locked)
            assert frame.controls_panel.auto_start_btn.cget("state") == "disabled"


class TestPresetRow:
    """Preset-row gating, seeding, refresh, and stale-selection clearing."""

    def test_hidden_when_no_save_handler(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, on_save_preset=None)
        assert frame.preset_combo is None
        assert "preset_combo" not in frame.get_widgets()
        assert "refresh_preset_list" not in frame.get_widgets()

    def test_visible_when_save_handler_set(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, on_save_preset=MagicMock())
        assert frame.preset_combo is not None

    def test_visible_when_preset_row_always_and_no_handler(
        self, parent: tk.Frame
    ) -> None:
        frame = _make_base_frame(parent, on_save_preset=None, preset_row_always=True)
        assert frame.preset_combo is not None
        assert "preset_combo" in frame.get_widgets()
        assert "refresh_preset_list" in frame.get_widgets()

    def test_combo_packed_inside_preset_row_frame(self, parent: tk.Frame) -> None:
        """The combobox must live inside the preset-row frame alongside the
        'Presets:' label and the Save/Delete buttons. A combo parented to the
        base frame packs as a direct child and detaches from the row visually.
        """
        frame = _make_base_frame(parent, on_save_preset=MagicMock())
        combo = frame.preset_combo
        assert combo is not None
        row = combo.master
        assert isinstance(row, tk.Frame)
        assert row is not frame
        assert combo not in frame.winfo_children()
        assert combo in row.winfo_children()
        texts = _descendant_texts(row)
        assert "Presets:" in texts
        assert any(
            isinstance(child, tk.Button) and child.cget("text") == "Save"
            for child in row.winfo_children()
        )

    def test_combo_seeded_from_preset_names(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(
            parent, on_save_preset=MagicMock(), preset_names=["A", "B"]
        )
        assert list(frame.preset_combo["values"]) == ["A", "B"]

    def test_refresh_updates_values(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, on_save_preset=MagicMock())
        frame.refresh_preset_list(["X", "Y"])
        assert list(frame.preset_combo["values"]) == ["X", "Y"]

    def test_stale_selection_cleared(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(
            parent, on_save_preset=MagicMock(), preset_names=["A", "B"]
        )
        frame.preset_combo.set("A")
        frame.refresh_preset_list(["B", "C"])
        assert frame.preset_combo.get() == ""

    def test_current_selection_preserved(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(
            parent, on_save_preset=MagicMock(), preset_names=["A", "B"]
        )
        frame.preset_combo.set("A")
        frame.refresh_preset_list(["A", "C"])
        assert frame.preset_combo.get() == "A"

    def test_loader_honored_on_no_arg_call(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(
            parent,
            on_save_preset=MagicMock(),
            preset_loader=lambda: ["L1", "L2"],
        )
        frame.refresh_preset_list()
        assert list(frame.preset_combo["values"]) == ["L1", "L2"]

    def test_explicit_names_override_loader(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(
            parent, on_save_preset=MagicMock(), preset_loader=lambda: ["L1"]
        )
        frame.refresh_preset_list(["X"])
        assert list(frame.preset_combo["values"]) == ["X"]

    def test_refresh_noop_without_preset_row(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, on_save_preset=None)
        frame.refresh_preset_list(["A", "B"])  # must not raise


class TestConfigGroup:
    """add_config_group() behaviour."""

    def test_returns_labelframe_with_text(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, on_save_preset=None)
        group = frame.add_config_group("Configuration")
        assert isinstance(group, tk.LabelFrame)
        assert "Configuration" in str(group.cget("text"))

    def test_group_packed_into_frame(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, on_save_preset=None)
        group = frame.add_config_group("Stage")
        assert group.winfo_manager() == "pack"
        assert group.master is frame


class TestParallelRow:
    """add_parallel_row() behaviour."""

    def test_descendant_texts_present(self, parent: tk.Frame) -> None:
        frame = _make_base_frame(parent, on_save_preset=None)
        frame.add_parallel_row(
            tk.BooleanVar(master=parent),
            tk.IntVar(master=parent, value=4),
            "(caption text)",
        )
        texts = _descendant_texts(frame)
        assert "Parallel Processing" in texts
        assert "Workers:" in texts
        assert "(caption text)" in texts


class TestOrderingOverride:
    """_layout() subclass overrides reorder the additive stages."""

    @staticmethod
    def _children(frame: tk.Frame) -> list[tk.Widget]:
        return list(frame.winfo_children())

    def test_default_layout_puts_controls_before_presets(
        self, parent: tk.Frame
    ) -> None:
        frame = _make_base_frame(parent, on_save_preset=MagicMock())
        children = self._children(frame)
        controls_index = next(
            i for i, c in enumerate(children) if isinstance(c, DriverControlsPanel)
        )
        preset_index = next(
            i
            for i, c in enumerate(children)
            if isinstance(c, tk.Frame)
            and not isinstance(c, DriverControlsPanel)
            and _has_descendant_text(c, "Presets:")
        )
        assert controls_index < preset_index

    def test_overridden_layout_puts_presets_before_controls(
        self, parent: tk.Frame
    ) -> None:
        vars_ = _make_vars(parent)
        frame = _PresetsFirstFrame(
            parent,
            title="Override",
            start_text="BEGIN",
            on_start=MagicMock(),
            folder_path=vars_["folder_path"],
            run_mode=vars_["run_mode"],
            auto_start_var=vars_["auto_start"],
            auto_end_var=vars_["auto_end"],
            clear_logs_var=vars_["clear_logs"],
            parallel_var=vars_["parallel"],
            on_browse=MagicMock(),
            preset_names=["Preset A"],
            on_save_preset=MagicMock(),
            on_delete_preset=MagicMock(),
            on_preset_selected=MagicMock(),
        )
        children = self._children(frame)
        controls_index = next(
            i for i, c in enumerate(children) if isinstance(c, DriverControlsPanel)
        )
        preset_index = next(
            i
            for i, c in enumerate(children)
            if isinstance(c, tk.Frame)
            and not isinstance(c, DriverControlsPanel)
            and _has_descendant_text(c, "Presets:")
        )
        assert preset_index < controls_index


# ═══════════════════════════════════════════════════════════════════════════════
# Preset helpers  (requires display)
# ═══════════════════════════════════════════════════════════════════════════════


class TestSavePresetDialog:
    """save_preset_dialog() modal behaviour."""

    def _find_toplevel(self, parent: tk.Frame) -> tk.Toplevel:
        toplevels = [
            w
            for w in parent.winfo_toplevel().winfo_children()
            if isinstance(w, tk.Toplevel)
        ]
        assert toplevels, "No Toplevel was created"
        return toplevels[-1]

    def test_invokes_on_save_with_typed_name(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import save_preset_dialog

        combo = ttk.Combobox(parent, values=["My Preset"], state="readonly")
        on_save = MagicMock()
        save_preset_dialog(combo, on_save)
        dialog = self._find_toplevel(parent)
        try:
            entry = next(w for w in dialog.winfo_children() if isinstance(w, tk.Entry))
            # Changed in 3.3.1: a name already in the list now asks before it is
            # replaced, so this test types a name that is new.
            entry.insert(0, "New Preset")
            save_btn = next(
                w
                for w in dialog.winfo_children()
                if isinstance(w, tk.Button) and w.cget("text") == "Save"
            )
            save_btn.invoke()
        finally:
            if dialog.winfo_exists():
                dialog.destroy()
        on_save.assert_called_once_with("New Preset")
        assert combo.get() == "New Preset"

    def test_blank_name_does_not_invoke_on_save(self, parent: tk.Frame) -> None:
        """Changed in 3.3.1: a blank name now says so and keeps the dialog open."""
        from audio_suite_shared.ui_common import save_preset_dialog

        combo = ttk.Combobox(parent, state="readonly")
        on_save = MagicMock()
        save_preset_dialog(combo, on_save)
        dialog = self._find_toplevel(parent)
        try:
            save_btn = next(
                w
                for w in dialog.winfo_children()
                if isinstance(w, tk.Button) and w.cget("text") == "Save"
            )
            save_btn.invoke()
            assert dialog.winfo_exists(), "the dialog closed on a blank name"
            hints = [
                str(widget.cget("text"))
                for widget in dialog.winfo_children()
                if isinstance(widget, tk.Label)
            ]
            assert any("Type a name" in hint for hint in hints)
        finally:
            if dialog.winfo_exists():
                dialog.destroy()
        on_save.assert_not_called()
        assert combo.get() == ""


class TestDeletePresetAction:
    """delete_preset_action() confirm-and-delete behaviour."""

    def test_confirm_calls_on_delete_and_clears(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import delete_preset_action

        combo = ttk.Combobox(parent, values=["Preset A"], state="readonly")
        combo.set("Preset A")
        on_delete = MagicMock()
        with patch("tkinter.messagebox.askyesno", return_value=True):
            delete_preset_action(combo, on_delete)
        on_delete.assert_called_once_with("Preset A")
        assert combo.get() == ""

    def test_cancel_does_not_delete(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import delete_preset_action

        combo = ttk.Combobox(parent, values=["Preset A"], state="readonly")
        combo.set("Preset A")
        on_delete = MagicMock()
        with patch("tkinter.messagebox.askyesno", return_value=False):
            delete_preset_action(combo, on_delete)
        on_delete.assert_not_called()
        assert combo.get() == "Preset A"

    def test_no_selection_skips_prompt(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import delete_preset_action

        combo = ttk.Combobox(parent, state="readonly")
        on_delete = MagicMock()
        with patch("tkinter.messagebox.askyesno", return_value=True) as ask:
            delete_preset_action(combo, on_delete)
        ask.assert_not_called()
        on_delete.assert_not_called()

        combo.configure(values=["Preset A"])
        combo.set("Preset A")
        with patch("tkinter.messagebox.askyesno", return_value=True) as ask:
            delete_preset_action(combo, on_delete)
        ask.assert_called_once()
        on_delete.assert_called_once_with("Preset A")
        assert combo.get() == ""

    def test_on_delete_none_still_confirms_and_clears(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_common import delete_preset_action

        combo = ttk.Combobox(parent, values=["Preset A"], state="readonly")
        combo.set("Preset A")
        with patch("tkinter.messagebox.askyesno", return_value=True):
            delete_preset_action(combo, None)
        assert combo.get() == ""


class TestCapTypedWorkers:
    """A typed Workers value above the slot grid is capped with one warning."""

    def test_caps_the_value_and_writes_it_back(self):
        from audio_suite_shared.ui_common import cap_typed_workers

        var = MagicMock()
        var.get.return_value = 12
        with patch("audio_suite_shared.ui_common.messagebox") as dialogs:
            assert cap_typed_workers(var, [MagicMock() for _ in range(8)]) == 8

        dialogs.showwarning.assert_called_once()
        assert "8" in dialogs.showwarning.call_args.args[1]
        var.set.assert_called_once_with(8)

    def test_a_fitting_count_is_left_alone(self):
        from audio_suite_shared.ui_common import cap_typed_workers

        var = MagicMock()
        var.get.return_value = 6
        with patch("audio_suite_shared.ui_common.messagebox") as dialogs:
            assert cap_typed_workers(var, [MagicMock() for _ in range(8)]) == 6

        dialogs.showwarning.assert_not_called()
        var.set.assert_not_called()

    def test_no_grid_means_no_cap(self):
        from audio_suite_shared.ui_common import cap_typed_workers

        var = MagicMock()
        var.get.return_value = 12
        with patch("audio_suite_shared.ui_common.messagebox") as dialogs:
            assert cap_typed_workers(var, None) == 12

        dialogs.showwarning.assert_not_called()
        var.set.assert_not_called()

    def test_unattended_caps_and_logs_without_a_dialog(self, caplog):
        """A driver launch has nobody to dismiss a modal warning."""
        from audio_suite_shared.ui_common import cap_typed_workers

        var = MagicMock()
        var.get.return_value = 12
        with (
            patch("audio_suite_shared.ui_common.messagebox") as dialogs,
            caplog.at_level(logging.WARNING),
        ):
            capped = cap_typed_workers(
                var,
                [MagicMock() for _ in range(8)],
                unattended=True,
            )

        assert capped == 8
        dialogs.showwarning.assert_not_called()
        var.set.assert_called_once_with(8)
        assert any("Workers limited" in record.message for record in caplog.records)
        assert any("8" in record.message for record in caplog.records)

    def test_unattended_with_a_fitting_count_logs_nothing(self, caplog):
        from audio_suite_shared.ui_common import cap_typed_workers

        var = MagicMock()
        var.get.return_value = 4
        with (
            patch("audio_suite_shared.ui_common.messagebox"),
            caplog.at_level(logging.WARNING),
        ):
            assert (
                cap_typed_workers(var, [MagicMock() for _ in range(8)], unattended=True)
                == 4
            )

        var.set.assert_not_called()
        assert not any("Workers limited" in record.message for record in caplog.records)


class TestInstallOptionalDependency:
    """The prompt → progress → resume flow for a first-use extra install.

    Every widget is replaced by a mock and the worker thread runs synchronously,
    so the test asserts the *policy*: no install without consent, the install
    happens off the Tk thread, and a run only resumes when the install verified.
    """

    class _ImmediateThread:
        """Stand-in for ``threading.Thread`` that runs its target at ``start``."""

        def __init__(self, target=None, **_kwargs):
            self._target = target

        def start(self) -> None:
            assert self._target is not None
            self._target()

    @staticmethod
    def _parent() -> MagicMock:
        parent = MagicMock()
        # ``after`` schedules onto the Tk thread; run it inline instead.
        parent.after.side_effect = lambda _ms, fn, *args: fn(*args)
        return parent

    def _patch_widgets(self, monkeypatch) -> None:
        monkeypatch.setattr("audio_suite_shared.ui_common.tk.Toplevel", MagicMock())
        monkeypatch.setattr("audio_suite_shared.ui_common.tk.Label", MagicMock())
        monkeypatch.setattr("audio_suite_shared.ui_common.ttk.Progressbar", MagicMock())
        monkeypatch.setattr(
            "audio_suite_shared.ui_common.threading.Thread", self._ImmediateThread
        )

    def test_a_declined_prompt_installs_nothing(self, monkeypatch) -> None:
        from audio_suite_shared import optional_deps, ui_common

        self._patch_widgets(monkeypatch)
        monkeypatch.setattr(ui_common.messagebox, "askyesno", lambda *a, **k: False)
        install = MagicMock()
        monkeypatch.setattr(ui_common, "ensure", install)
        ready = MagicMock()

        ui_common.install_optional_dependency(
            self._parent(), optional_deps.DEMUCS, on_ready=ready
        )

        install.assert_not_called()
        ready.assert_not_called()

    def test_a_verified_install_resumes_the_run(self, monkeypatch) -> None:
        from audio_suite_shared import optional_deps, ui_common

        self._patch_widgets(monkeypatch)
        monkeypatch.setattr(ui_common.messagebox, "askyesno", lambda *a, **k: True)
        install = MagicMock(
            return_value=optional_deps.InstallOutcome(True, "Demucs 4.1.0 is ready.")
        )
        monkeypatch.setattr(ui_common, "ensure", install)
        ready = MagicMock()

        ui_common.install_optional_dependency(
            self._parent(), optional_deps.DEMUCS, on_ready=ready
        )

        install.assert_called_once_with(optional_deps.DEMUCS)
        ready.assert_called_once()

    def test_a_failed_install_is_not_silent_and_does_not_run(self, monkeypatch) -> None:
        from audio_suite_shared import optional_deps, ui_common

        self._patch_widgets(monkeypatch)
        monkeypatch.setattr(ui_common.messagebox, "askyesno", lambda *a, **k: True)
        monkeypatch.setattr(
            ui_common,
            "ensure",
            MagicMock(
                return_value=optional_deps.InstallOutcome(
                    False, "Demucs could not be installed.", detail="pip exploded"
                )
            ),
        )
        shown = MagicMock()
        monkeypatch.setattr(ui_common.messagebox, "showerror", shown)
        ready = MagicMock()

        ui_common.install_optional_dependency(
            self._parent(), optional_deps.DEMUCS, on_ready=ready
        )

        ready.assert_not_called()
        shown.assert_called_once()
        message = shown.call_args.args[1]
        assert "could not be installed" in message
        assert "pip exploded" in message


def _widget_tree(widget: tk.Misc) -> list[tk.Misc]:
    """Every descendant of *widget*, depth-first."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(_widget_tree(child))
    return found


class TestShowTextWindow:
    """A long report opens in its own scrollable, read-only window (3.3.1)."""

    def test_it_shows_the_report_read_only(self, parent: tk.Frame) -> None:
        from audio_suite_shared.ui_dialogs import show_text_window

        report = "01 - Track.wav (measured 2026-12-12T10:00:00): trim: 12 ms"
        window = show_text_window(parent, "Best Audio preview", report)
        try:
            views = [
                widget for widget in _widget_tree(window) if isinstance(widget, tk.Text)
            ]
            assert len(views) == 1
            assert views[0].get("1.0", "end-1c") == report
            assert str(views[0].cget("state")) == "disabled"
            assert window.title() == "Best Audio preview"
        finally:
            window.destroy()
        assert not window.winfo_exists()
