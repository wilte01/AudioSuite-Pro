"""
setup_tab.py
Builds the Setup tab for Audio Normalizer.
Returns the Start button so the app can enable/disable it.

Changed in 2.1.7: adds the true-peak (dBTP) and loudness-range (LU) sliders,
beside the target LUFS, so the loudnorm delivery targets are adjustable instead
of hard-coded.

Changed in 3.3.0: the target LUFS preset slider prints its value above the
track and the accepted preset span to its right, like every shared slider row.
Changed in 3.5.1: the tolerance caption becomes a Guide link to the Audio
Refinery guide's Audio Normaliser section (PLAN_2026-12-16, Phase 3).
Changed in 4.1.0: build_config_panel renders its display-only Select Mode row
disabled in both Audio Refinery surfaces, so the shared stage selector cannot
be mistaken for an active mode control (W5-1).
"""

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, cast

from audio_suite_shared import styles, ui_common
from audio_suite_shared.cli_dataclasses import VALID_TARGET_LUFS_VALUES
from audio_suite_shared.ui_common import BaseSetupFrame, GuideLink


def _closest_lufs_index(value: float) -> int:
    """Map a LUFS value to the index of its matching permitted preset.

    Args:
        value: A LUFS value expected to already match one of the entries
            in VALID_TARGET_LUFS_VALUES (callers pass in values that have
            been validated upstream via ``validate_target_lufs``).

    Returns:
        Index into VALID_TARGET_LUFS_VALUES of the closest preset.
    """
    return min(
        range(len(VALID_TARGET_LUFS_VALUES)),
        key=lambda i: abs(VALID_TARGET_LUFS_VALUES[i] - value),
    )


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
    target_lufs: tk.DoubleVar,
    tolerance: tk.DoubleVar,
    on_browse: Callable[[], None],
    on_start: Callable[[], None],
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar | None = None,
    parallel_var: tk.BooleanVar | None = None,
    driver_locked: bool = False,
    preset_names: list[str] | None = None,
    on_save_preset: Callable[[str], None] | None = None,
    on_delete_preset: Callable[[str], None] | None = None,
    on_preset_selected: Callable[[str], None] | None = None,
    true_peak: tk.DoubleVar | None = None,
    lra: tk.DoubleVar | None = None,
) -> tuple[tk.Button, Callable[[list[str]], None], ttk.Combobox]:
    """
    Populate the Setup tab and return the Start button widget.

    The shared Run Controls panel (source bar, 3-way Mode, Auto Start/End,
    Clear Logs, Parallel) is rendered by BaseSetupFrame; the tool-specific
    Options section keeps only the Target LUFS / tolerance configuration.
    """
    frame = _SetupFrame(
        parent,
        title="Audio Normalizer - Optimized",
        start_text="BEGIN NORMALIZATION",
        on_start=on_start,
        include_controls_panel=True,
        folder_path=folder_path,
        run_mode=run_mode,
        modes=("Dry Run", "Normalize", "Lossless Normalize"),
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse,
        driver_locked=driver_locked,
        preset_names=preset_names,
        on_save_preset=on_save_preset,
        on_delete_preset=on_delete_preset,
        on_preset_selected=on_preset_selected,
        target_lufs=target_lufs,
        tolerance=tolerance,
        true_peak=true_peak,
        lra=lra,
    )
    return (
        cast(tk.Button, frame.start_btn),
        cast(Callable[[list[str]], None], frame.refresh_preset_list),
        cast(ttk.Combobox, frame.preset_combo),
    )


class _SetupFrame(BaseSetupFrame):
    """Audio Normalizer Setup tab skeleton on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        *,
        target_lufs: tk.DoubleVar,
        tolerance: tk.DoubleVar,
        true_peak: tk.DoubleVar | None = None,
        lra: tk.DoubleVar | None = None,
        **kwargs: Any,
    ) -> None:
        # Tool-specific option state must be bound before super().__init__,
        # which calls _layout() -> _build_options() during construction.
        self._target_lufs = target_lufs
        self._tolerance = tolerance
        self._true_peak = true_peak
        self._lra = lra
        super().__init__(parent, **kwargs)

    def _build_options(self) -> None:
        # The shared Run Controls panel already renders the Source bar
        # (source directory + Browse) and the 3-way Mode combo; keep only
        # the Target LUFS / tolerance / delivery-target configuration here.
        cfg_frame = self.add_config_group("Configuration")
        build_config_panel(
            cfg_frame,
            None,
            self._target_lufs,
            self._tolerance,
            true_peak=self._true_peak,
            lra=self._lra,
        )


def build_config_panel(
    parent: tk.Misc,
    run_mode: tk.StringVar | None,
    target_lufs: tk.DoubleVar,
    tolerance: tk.DoubleVar,
    true_peak: tk.DoubleVar | None = None,
    lra: tk.DoubleVar | None = None,
) -> None:
    """Reusable configuration panel for Audio Normalizer.

    The Target LUFS control is a slider restricted to the five permitted
    preset values: -12.0, -14.0, -16.0, -18.0, -23.0.  Because those presets
    are not evenly spaced (2.0 LUFS apart for the first four, then 5.0 LUFS
    to the last), the slider operates on the preset's *index* (0-4, evenly
    spaced stops) rather than directly on the LUFS value — free-form values
    between presets are unreachable, and the backing DoubleVar is only ever
    set to one of the five permitted values. The readout label always shows
    the actual LUFS value for the selected index, not the index itself.

    Args:
        parent: Parent frame to populate.
        run_mode: Display-only mode StringVar, or None to omit the row; Audio
            Refinery renders the row disabled in both surfaces (W5-1).
        target_lufs: DoubleVar that holds the currently selected LUFS preset.
        tolerance: DoubleVar for the skip-tolerance value.
        true_peak: Optional DoubleVar for the loudnorm true-peak ceiling in
            dBTP.  When omitted, no ceiling control is rendered and the
            caller's stage default applies (Audio Refinery embeds this panel).
        lra: Optional DoubleVar for the loudnorm target loudness range in LU.
    """
    # Display-only mode selection: the run follows the Mode and Strategy controls.
    if run_mode is not None:
        mode_row = tk.Frame(parent, bg=styles.BG_WHITE)
        mode_row.pack(fill="x", pady=5)
        tk.Label(
            mode_row,
            text="Select Mode:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT)
        mode_menu = ttk.Combobox(
            mode_row, textvariable=run_mode, state="disabled", font=styles.FONT_BODY
        )
        mode_menu["values"] = ("Dry Run", "Normalize", "Lossless Normalize")
        mode_menu.pack(side=tk.LEFT, padx=10)

    # Target LUFS — index-based slider restricted to permitted presets.
    # Built locally (rather than via ui_common.slider_row) because the five
    # presets are unevenly spaced: the slider must snap across preset
    # *index* (0-4), not the raw LUFS value, and the readout must display
    # the resolved LUFS value rather than the index. slider_row's generic
    # value-scale API doesn't support that index<->value indirection, and
    # extending it would affect every other tool that shares it.
    lufs_row = tk.Frame(parent, bg=styles.BG_WHITE)
    lufs_row.pack(fill="x", pady=1)

    tk.Label(
        lufs_row,
        text="Target LUFS:",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=28,
        anchor="w",
    ).pack(side=tk.LEFT, anchor="n")

    lufs_block = tk.Frame(lufs_row, bg=styles.BG_WHITE)
    lufs_block.pack(side=tk.LEFT)

    # IntVar drives the slider position (preset index); the caller's
    # target_lufs DoubleVar is only ever set to one of the five permitted
    # values, resolved from that index.
    _lufs_index_var = tk.IntVar(value=_closest_lufs_index(target_lufs.get()))
    _lufs_readout_var = tk.StringVar(
        value=f"{VALID_TARGET_LUFS_VALUES[_lufs_index_var.get()]:.1f}"
    )

    def _on_lufs_index_changed(*_trace_args: object) -> None:
        selected = VALID_TARGET_LUFS_VALUES[_lufs_index_var.get()]
        target_lufs.set(selected)
        _lufs_readout_var.set(f"{selected:.1f}")

    # A variable trace is used instead of Scale's `command` option: Tk only
    # invokes `command` in response to live mouse/keyboard interaction, not
    # programmatic `.set()` calls on the widget or the variable — a trace
    # fires on any change to the index, regardless of source.
    _lufs_index_var.trace_add("write", _on_lufs_index_changed)

    # The value sits above the track and the accepted span to its right, as on
    # every other slider the suite shows.
    tk.Label(
        lufs_block,
        textvariable=_lufs_readout_var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        anchor="w",
    ).pack(anchor="w")

    lufs_track = tk.Frame(lufs_block, bg=styles.BG_WHITE)
    lufs_track.pack(anchor="w")

    tk.Scale(
        lufs_track,
        from_=0,
        to=len(VALID_TARGET_LUFS_VALUES) - 1,
        resolution=1,
        orient=tk.HORIZONTAL,
        variable=_lufs_index_var,
        showvalue=False,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        troughcolor=styles.BG_LIGHT,
        highlightthickness=0,
        font=styles.FONT_CAPTION,
        length=220,
    ).pack(side=tk.LEFT)

    tk.Label(
        lufs_track,
        text=(
            f"{min(VALID_TARGET_LUFS_VALUES):g} to "
            f"{max(VALID_TARGET_LUFS_VALUES):g} LUFS"
        ),
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
        anchor="w",
    ).pack(side=tk.LEFT, padx=(6, 0))

    # Tolerance
    ui_common.slider_row(parent, "Tolerance (LUFS)", tolerance, 0.1, 2.0, 0.1)

    GuideLink(
        parent,
        "audio_refinery.normalise.tolerance",
        text="Guide: Tolerance",
        bg=styles.BG_WHITE,
    ).pack(anchor="w", padx=5)

    # Delivery targets (F-09). The ceiling defaults to the shipped -1.5 dBTP;
    # > -1.0 is allowed but the app warns before a run, because a lossy
    # re-encode of a file mastered that hot can clip.
    if true_peak is not None:
        ui_common.slider_row(
            parent, "True peak ceiling (dBTP)", true_peak, -6.0, 0.0, 0.1
        )
    if lra is not None:
        ui_common.slider_row(parent, "Loudness range (LU)", lra, 1.0, 20.0, 1.0)
