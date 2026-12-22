# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1).
"""
setup_tab.py
Setup tab for the Stem Separator.

Holds the source and output directory pickers, the output format choices, the
model and stem selection, the optional mix, and the compute device.  The device
caption states what torch actually reported, so a CPU-only torch build is
visible before a run starts rather than only in the log afterwards.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.2.0: the tab offers the *Include subfolders* switch, bound to
the window's own variable so the choice is restored and mirrored.

Changed in 3.3.0: the tab scrolls its settings.  The three groups need 822 px
of a 857 px notebook at the shipped 850x950 window, so a shorter saved window
clipped the start button; the groups now sit in the shared scrolling column,
under the scope switch and above the button.

Changed in 3.4.0: the Device drop-down reads the shared ``DEVICE_CHOICES``, so
the tab and the Master Driver card offer one list.

Changed in 3.5.1: the output layout and mix explanations become Guide links
(Phase 5).

Changed in 3.7.0: adds the six stem switches with guitar and piano disabled
for four-stem models, the two-stem switch, and the format, bit-depth and
sample-rate drop-downs, with Model and device above Stems and the two-stem
switch above the stem switches it disables (WP-6, D42).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from audio_suite_shared import styles
from audio_suite_shared.gpu_utils import DEVICE_CHOICES
from audio_suite_shared.ui_common import BaseSetupFrame, GuideLink, path_row

from ..core.models import (
    BIT_DEPTH_CHOICES,
    MODEL_CHOICES,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    SIX_STEM_NAMES,
    selectable_stems,
)


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    output_dir: tk.StringVar,
    model: tk.StringVar,
    stem_vars: dict[str, tk.BooleanVar],
    write_mix: tk.BooleanVar,
    device: tk.StringVar,
    device_status: tk.StringVar,
    run_mode: tk.StringVar,
    on_browse: Callable[[], None],
    on_browse_output: Callable[[], None],
    on_refresh_device: Callable[[], None],
    on_start: Callable[[], None],
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    two_stem: tk.BooleanVar,
    output_format: tk.StringVar,
    bit_depth: tk.StringVar,
    sample_rate: tk.StringVar,
    clear_logs_var: tk.BooleanVar | None = None,
    parallel_var: tk.BooleanVar | None = None,
    recursive: tk.BooleanVar | None = None,
    driver_locked: bool = False,
) -> dict[str, Any]:
    """Populate the Setup tab and return widget references."""
    frame = _SetupFrame(
        parent,
        title="Stem Separator",
        start_text="BEGIN STEM SEPARATION",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        recursive=recursive,
        on_browse=on_browse,
        driver_locked=driver_locked,
        output_dir=output_dir,
        model=model,
        stem_vars=stem_vars,
        two_stem=two_stem,
        output_format=output_format,
        bit_depth=bit_depth,
        sample_rate=sample_rate,
        write_mix=write_mix,
        device=device,
        device_status=device_status,
        on_browse_output=on_browse_output,
        on_refresh_device=on_refresh_device,
    )
    return frame.get_widgets()


class _SetupFrame(BaseSetupFrame):
    """Stem Separator Setup tab built on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        output_dir: tk.StringVar,
        model: tk.StringVar,
        stem_vars: dict[str, tk.BooleanVar],
        two_stem: tk.BooleanVar,
        output_format: tk.StringVar,
        bit_depth: tk.StringVar,
        sample_rate: tk.StringVar,
        write_mix: tk.BooleanVar,
        device: tk.StringVar,
        device_status: tk.StringVar,
        on_browse_output: Callable[[], None],
        on_refresh_device: Callable[[], None],
        recursive: tk.BooleanVar | None = None,
        **kwargs: Any,
    ) -> None:
        self._output_dir = output_dir
        self._model = model
        self._stem_vars = stem_vars
        self._two_stem = two_stem
        self._output_format = output_format
        self._bit_depth = bit_depth
        self._sample_rate = sample_rate
        self._write_mix = write_mix
        self._device = device
        self._device_status = device_status
        self._on_browse_output = on_browse_output
        self._on_refresh_device = on_refresh_device
        self._stem_buttons: dict[str, tk.Checkbutton] = {}
        super().__init__(
            parent,
            recursive_var=recursive,
            recursive_target="stem_separator.setup.recursive",
            scrollable_options=True,
            **kwargs,
        )

    def _sync_stem_controls(self, *_args: Any) -> None:
        """Disable guitar/piano for four-stem models; disable all in two-stem."""
        if self._two_stem.get():
            for button in self._stem_buttons.values():
                button.config(state="disabled")
            return
        allowed = selectable_stems(self._model.get())
        for stem, button in self._stem_buttons.items():
            button.config(state="normal" if stem in allowed else "disabled")

    def _build_options(self) -> None:
        output_group = self.add_config_group("Output")
        path_row(
            output_group,
            "Stem output folder",
            self._output_dir,
            self._on_browse_output,
        )
        format_row = tk.Frame(output_group, bg=styles.BG_WHITE)
        format_row.pack(fill="x", pady=(6, 0))
        for label, variable, values, width in (
            ("Format:", self._output_format, OUTPUT_FORMATS, 6),
            ("Bit depth:", self._bit_depth, BIT_DEPTH_CHOICES, 7),
            ("Sample rate:", self._sample_rate, SAMPLE_RATE_CHOICES, 8),
        ):
            tk.Label(
                format_row,
                text=label,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
            ).pack(side=tk.LEFT)
            ttk.Combobox(
                format_row,
                textvariable=variable,
                values=list(values),
                state="readonly",
                width=width,
                font=styles.FONT_BODY,
            ).pack(side=tk.LEFT, padx=(4, 12))
        GuideLink(
            output_group,
            "stem_separator.output_layout",
            text="Guide: Output layout",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 0))

        model_group = self.add_config_group("Model and device")
        model_row = tk.Frame(model_group, bg=styles.BG_WHITE)
        model_row.pack(fill="x")
        tk.Label(
            model_row,
            text="Demucs model:",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=14,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            model_row,
            textvariable=self._model,
            values=list(MODEL_CHOICES),
            state="readonly",
            width=16,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)

        device_row = tk.Frame(model_group, bg=styles.BG_WHITE)
        device_row.pack(fill="x", pady=(6, 0))
        tk.Label(
            device_row,
            text="Device:",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=14,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            device_row,
            textvariable=self._device,
            values=list(DEVICE_CHOICES),
            state="readonly",
            width=8,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        tk.Button(
            device_row,
            text="Re-check",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_CAPTION,
            padx=8,
            command=self._on_refresh_device,
        ).pack(side=tk.LEFT, padx=8)

        tk.Label(
            model_group,
            textvariable=self._device_status,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            wraplength=720,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(6, 0))

        stems_group = self.add_config_group("Stems")
        # Changed in 3.7.0: Two stems disables the individual stem switches, so
        # the switch sits above them (D42 field-order rule).
        two_stem_row = tk.Frame(stems_group, bg=styles.BG_WHITE)
        two_stem_row.pack(fill="x")
        tk.Checkbutton(
            two_stem_row,
            text="Two stems: vocals and instrumental",
            variable=self._two_stem,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)
        row = tk.Frame(stems_group, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=(6, 0))
        for stem in SIX_STEM_NAMES:
            button = tk.Checkbutton(
                row,
                text=stem.capitalize(),
                variable=self._stem_vars[stem],
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                selectcolor=styles.BG_WHITE,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
            )
            button.pack(side=tk.LEFT, padx=(0, 12))
            self._stem_buttons[stem] = button
        mix_row = tk.Frame(stems_group, bg=styles.BG_WHITE)
        mix_row.pack(fill="x", pady=(6, 0))
        tk.Checkbutton(
            mix_row,
            text="Also write the mix",
            variable=self._write_mix,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)
        GuideLink(
            mix_row,
            "stem_separator.setup.mix",
            text="Guide: Mix file",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))

        self._model.trace_add("write", self._sync_stem_controls)
        self._two_stem.trace_add("write", self._sync_stem_controls)
        self._sync_stem_controls()
