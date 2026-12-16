"""
test_setup_tab.py — Tests for the Audio Normalizer Setup tab's Target LUFS
control.

Target LUFS was converted from a readonly combobox to a slider
(audio_suite_shared.ui_common style), snapped to the five permitted
presets: -12.0, -14.0, -16.0, -18.0, -23.0. Widget-construction tests are
gated behind ``requires_display`` (skipped on headless CI, consistent with
audio_suite_shared's own ui_common tests). The index<->value mapping logic
is pure and tested unconditionally.

Changed in 2.1.7: covers the true-peak (dBTP) and LRA (LU) sliders, their
save/restore round trip, and the ranges the GUI accepts.

Changed in 3.3.0: the slider lookup walks the whole widget tree, because a
slider's track now sits under the block that prints its value and range.  The
Target LUFS preset test builds on the session root's ``parent`` frame instead
of a second ``Tk``, so driving the slider runs its command and the test asserts
the preset it writes rather than skipping.
Changed in 3.5.1: Phase 3 locks the tolerance caption's Guide link.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any
from unittest.mock import MagicMock

import pytest

from audio_normalizer.ui.setup_tab import (
    _closest_lufs_index,
    build,
    build_config_panel,
)
from audio_suite_shared.cli_dataclasses import VALID_TARGET_LUFS_VALUES
from audio_suite_shared.ui_common import GuideLink


def _descendants(widget: tk.Misc) -> list[tk.Misc]:
    """Return every descendant widget of *widget*."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(_descendants(child))
    return found


def _has_display() -> bool:
    """Best-effort check for a usable Tk display (mirrors ui_common tests)."""
    try:
        root = tk.Tk()
        root.destroy()
        return True
    except tk.TclError:
        return False


requires_display = pytest.mark.skipif(
    not _has_display(), reason="No graphical display — Tkinter unavailable"
)


# ---------------------------------------------------------------------------
# _closest_lufs_index — pure logic, no display required
# ---------------------------------------------------------------------------


class TestClosestLufsIndex:
    """Tests for the LUFS-value -> preset-index mapping helper."""

    @pytest.mark.parametrize(
        "value,expected_index",
        [
            (-12.0, 0),
            (-14.0, 1),
            (-16.0, 2),
            (-18.0, 3),
            (-23.0, 4),
        ],
    )
    def test_exact_preset_values_map_to_correct_index(
        self, value: float, expected_index: int
    ) -> None:
        assert _closest_lufs_index(value) == expected_index

    def test_all_five_indices_round_trip_to_their_preset(self) -> None:
        for index, preset in enumerate(VALID_TARGET_LUFS_VALUES):
            assert _closest_lufs_index(preset) == index

    def test_off_preset_value_snaps_to_nearest(self) -> None:
        # -17.9 is nearest to -18.0 (index 3), not -16.0 (index 2).
        assert _closest_lufs_index(-17.9) == 3


# ---------------------------------------------------------------------------
# Slider widget construction — requires a real Tk display
# ---------------------------------------------------------------------------


@requires_display
class TestTargetLufsSlider:
    """Tests for the Target LUFS slider built by build_config_panel."""

    @staticmethod
    def _all_scales(parent: tk.Misc) -> list[tk.Scale]:
        """Every Scale under *parent*, at any depth."""
        found: list[tk.Scale] = []
        for child in parent.winfo_children():
            if isinstance(child, tk.Scale):
                found.append(child)
            found.extend(TestTargetLufsSlider._all_scales(child))
        return found

    def test_does_not_raise_with_valid_args(self, parent: tk.Frame) -> None:
        target_lufs = tk.DoubleVar(master=parent, value=-16.0)
        tolerance = tk.DoubleVar(master=parent, value=0.5)
        run_mode = tk.StringVar(master=parent, value="Dry Run")
        build_config_panel(parent, run_mode, target_lufs, tolerance)

    def test_initial_index_matches_preset_of_starting_value(
        self, parent: tk.Frame
    ) -> None:
        target_lufs = tk.DoubleVar(master=parent, value=-18.0)
        tolerance = tk.DoubleVar(master=parent, value=0.5)
        run_mode = tk.StringVar(master=parent, value="Dry Run")
        build_config_panel(parent, run_mode, target_lufs, tolerance)

        # Locate the Scale widget within the Target LUFS row; its track is a
        # grandchild now that the value and range sit beside it.
        scales = self._all_scales(parent)
        # Exactly two sliders: Target LUFS (index 0-4) and Tolerance (0.1-2.0).
        assert len(scales) == 2
        lufs_scale = scales[0]
        assert float(lufs_scale.cget("from")) == 0
        assert float(lufs_scale.cget("to")) == len(VALID_TARGET_LUFS_VALUES) - 1
        assert float(lufs_scale.cget("resolution")) == 1

    def test_moving_slider_updates_target_lufs_to_permitted_preset(
        self, parent: tk.Frame
    ) -> None:
        target_lufs = tk.DoubleVar(master=parent, value=-16.0)
        tolerance = tk.DoubleVar(master=parent, value=0.5)
        run_mode = tk.StringVar(master=parent, value="Dry Run")
        build_config_panel(parent, run_mode, target_lufs, tolerance)

        lufs_scale = self._all_scales(parent)[0]

        # Drive the slider to each index and confirm target_lufs always
        # lands on a value from the permitted preset tuple (never a
        # free-form or interpolated value).  The frame lives on the session
        # root, so the Scale fires its command as a drag would: on a second
        # ``Tk`` Tk updates the index variable but never calls the command,
        # which is what the old skip reported as a broken environment.
        for index in range(len(VALID_TARGET_LUFS_VALUES)):
            lufs_scale.set(index)
            parent.update_idletasks()
            assert target_lufs.get() == VALID_TARGET_LUFS_VALUES[index]

    def test_embedded_mode_with_run_mode_none_does_not_raise(
        self, parent: tk.Frame
    ) -> None:
        # Audio Refinery embeds this panel with run_mode=None.
        target_lufs = tk.DoubleVar(master=parent, value=-23.0)
        tolerance = tk.DoubleVar(master=parent, value=0.5)
        build_config_panel(parent, None, target_lufs, tolerance)

    def test_tolerance_caption_is_a_guide_link(self, parent: tk.Frame) -> None:
        build_config_panel(
            parent,
            None,
            tk.DoubleVar(master=parent, value=-16.0),
            tk.DoubleVar(master=parent, value=0.5),
        )
        links = [
            widget for widget in _descendants(parent) if isinstance(widget, GuideLink)
        ]
        assert [
            link.target_key
            for link in links
            if link.target_key == "audio_refinery.normalise.tolerance"
        ] == ["audio_refinery.normalise.tolerance"]
        assert not any(
            "± tolerance of target" in str(widget.cget("text"))
            for widget in _descendants(parent)
            if isinstance(widget, tk.Label)
        )


@requires_display
class TestSharedControlsPanel:
    """The Setup tab renders the shared Run Controls panel (not a tool-local
    Source/Mode row), with the normalizer's three-way mode labels."""

    @pytest.fixture(autouse=True)
    @staticmethod
    def setup_tk():
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            pytest.skip(f"tkinter not available: {exc}")
        root.withdraw()
        yield root
        try:
            root.destroy()
        except tk.TclError:
            pass

    def _all_combos(self, widget: Any) -> list[Any]:
        combos = [w for w in widget.winfo_children() if isinstance(w, ttk.Combobox)]
        for child in widget.winfo_children():
            combos.extend(self._all_combos(child))
        return combos

    def test_build_wires_shared_panel_with_three_way_modes(self, setup_tk) -> None:
        parent = tk.Frame(setup_tk)
        # Bind the vars to the fixture root explicitly: after test_app.py's
        # shared root exists, tk._default_root no longer points at this
        # fixture's Tk, so masterless variables land in a different
        # interpreter and the Source bar would show stale/empty values.
        folder_path = tk.StringVar(master=setup_tk, value="/music")
        run_mode = tk.StringVar(master=setup_tk, value="Dry Run")
        target_lufs = tk.DoubleVar(master=setup_tk, value=-16.0)
        tolerance = tk.DoubleVar(master=setup_tk, value=0.5)
        auto_start_var = tk.BooleanVar(master=setup_tk, value=False)
        auto_end_var = tk.BooleanVar(master=setup_tk, value=False)
        clear_logs_var = tk.BooleanVar(master=setup_tk, value=False)
        parallel_var = tk.BooleanVar(master=setup_tk, value=False)
        build(
            parent,
            folder_path=folder_path,
            run_mode=run_mode,
            target_lufs=target_lufs,
            tolerance=tolerance,
            on_browse=MagicMock(),
            on_start=MagicMock(),
            auto_start_var=auto_start_var,
            auto_end_var=auto_end_var,
            clear_logs_var=clear_logs_var,
            parallel_var=parallel_var,
        )

        frame = parent.winfo_children()[0]
        assert frame.controls_panel is not None
        assert list(frame.controls_panel.mode_combo["values"]) == [
            "Dry Run",
            "Normalize",
            "Lossless Normalize",
        ]
        # The shared panel's Source bar binds the folder variable, replacing
        # the old tool-local "Music Directory:" row.
        assert frame.controls_panel.source_entry.get() == "/music"
        # Exactly one Mode combobox: the shared panel's. The Configuration
        # group must not duplicate the mode row.
        assert len(self._all_combos(frame)) == 1


@requires_display
class TestDeliveryTargetSliders:
    """F-09: the ceiling and LRA controls are rendered when wired."""

    @pytest.fixture(autouse=True)
    @staticmethod
    def setup_tk():
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            pytest.skip(f"tkinter not available: {exc}")
        root.withdraw()
        yield root
        try:
            root.destroy()
        except tk.TclError:
            pass

    def _scales(self, parent: tk.Frame) -> list[tk.Scale]:
        """Every Scale under *parent*, at any depth.

        A slider now sits under its own value/range block, so the track is a
        grandchild of the row rather than a direct child.
        """
        found: list[tk.Scale] = []
        for child in parent.winfo_children():
            if isinstance(child, tk.Scale):
                found.append(child)
            found.extend(self._scales(child))
        return found

    def test_two_extra_sliders_when_targets_are_wired(self, setup_tk) -> None:
        parent = tk.Frame(setup_tk)
        target_lufs = tk.DoubleVar(master=setup_tk, value=-16.0)
        tolerance = tk.DoubleVar(master=setup_tk, value=0.5)
        true_peak = tk.DoubleVar(master=setup_tk, value=-1.5)
        lra = tk.DoubleVar(master=setup_tk, value=11.0)

        build_config_panel(
            parent, None, target_lufs, tolerance, true_peak=true_peak, lra=lra
        )

        scales = self._scales(parent)
        assert len(scales) == 4
        assert float(scales[2].cget("from")) == -6.0
        assert float(scales[2].cget("to")) == 0.0
        assert float(scales[2].cget("resolution")) == 0.1
        assert float(scales[3].cget("from")) == 1.0
        assert float(scales[3].cget("to")) == 20.0
        assert float(scales[3].cget("resolution")) == 1.0

    def test_sliders_write_the_shared_variables(self, setup_tk) -> None:
        parent = tk.Frame(setup_tk)
        target_lufs = tk.DoubleVar(master=setup_tk, value=-16.0)
        tolerance = tk.DoubleVar(master=setup_tk, value=0.5)
        true_peak = tk.DoubleVar(master=setup_tk, value=-1.5)
        lra = tk.DoubleVar(master=setup_tk, value=11.0)

        build_config_panel(
            parent, None, target_lufs, tolerance, true_peak=true_peak, lra=lra
        )

        scales = self._scales(parent)
        scales[2].set(-1.0)
        scales[3].set(7.0)
        setup_tk.update_idletasks()

        assert true_peak.get() == pytest.approx(-1.0)
        assert lra.get() == pytest.approx(7.0)

    def test_embedded_refinery_panel_keeps_only_two_sliders(self, setup_tk) -> None:
        parent = tk.Frame(setup_tk)
        build_config_panel(
            parent,
            None,
            tk.DoubleVar(master=setup_tk, value=-23.0),
            tk.DoubleVar(master=setup_tk, value=0.5),
        )
        assert len(self._scales(parent)) == 2
