"""
stem_separator_card.py — Stem Separator module card.
Holds the destination, model, stem selection, output options and device for a
driver run.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 2.1.0: the Output Folder row gains a Browse button, so the
    destination is picked the same way it is on the tool's own Setup tab
    instead of having to be typed, and the card states the required-field rule
    the arg builder enforces (an output folder and at least one stem).

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.2.0: the card carries the batch's *Include subfolders*
switch (REC-2), built from the shared default.

Changed in 3.3.0: the scope switch leads the body, and the Output Folder row is
the shared folder control so every card picks a destination the same way.

Changed in 3.4.0: the Model drop-down reads the tool's own ``MODEL_CHOICES``
instead of a copy of the same two names, and the body prints the window's own
sentence about the per-track subfolder and the mix.

Changed in 3.4.0: the Device row reads the shared ``DEVICE_CHOICES`` and the
card shows the window's device sentence, refreshed when the choice changes, so
a batch says up front whether torch will use the GPU.

Changed in 3.4.0: the required hint uses the shared self-wrapping caption and
hides once an output folder and at least one stem are set.

Changed in 3.7.0: adds the guitar and piano stem switches, the two-stem switch,
and the format, bit-depth and sample-rate drop-downs; guitar and piano are
disabled for four-stem models and every stem switch is disabled in two-stem
mode, like the tool's own Setup tab (WP-6).

Changed in 3.7.0: field order follows dependencies (D43): the Two stems switch
precedes the Stems row it disables, and the output options follow Output Folder
and the model fields, mirroring the tool's own Setup tab.
"""

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_suite_shared import styles
from audio_suite_shared.gpu_utils import DEVICE_CHOICES, status_line
from master_driver.ui.cards._card_base import (
    add_folder_row,
    add_required_caption,
    add_scope_row,
    build_card_shell,
)
from stem_separator.core.models import (
    BIT_DEPTH_CHOICES,
    MODEL_CHOICES,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    SIX_STEM_NAMES,
    selectable_stems,
)


def _row(body: tk.Frame, label: str) -> tk.Frame:
    """Add a label + control row and return the row frame."""
    row = tk.Frame(body, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=1)
    tk.Label(
        row,
        text=f"  {label}:",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        anchor="w",
        width=16,
    ).pack(side=tk.LEFT)
    return row


def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "stem_recursive")

        add_folder_row(
            body,
            state,
            "Output Folder:",
            "stem_separator_output_dir",
            title="Select Stem Output Directory",
            label_width=16,
        )

        stem_vars = {
            "vocals": state.stem_separator_vocals,
            "drums": state.stem_separator_drums,
            "bass": state.stem_separator_bass,
            "other": state.stem_separator_other,
            "guitar": state.stem_separator_guitar,
            "piano": state.stem_separator_piano,
        }
        stem_buttons: dict[str, tk.Checkbutton] = {}

        def _needs_required() -> bool:
            if not state.stem_separator_output_dir.get().strip():
                return True
            if state.stem_separator_two_stem.get():
                return False
            names = selectable_stems(state.stem_separator_model.get())
            return not any(stem_vars[name].get() for name in names)

        add_required_caption(
            body,
            (
                "Required \u2014 each track gets its own subfolder here: vocals, "
                "drums, bass, other. At least one stem must be ticked."
            ),
            _needs_required,
            [
                state.stem_separator_output_dir,
                state.stem_separator_model,
                state.stem_separator_two_stem,
                *(stem_vars[stem] for stem in SIX_STEM_NAMES),
            ],
        )

        # Changed in 3.7.0: output options follow Output Folder and come before
        # the model and stem fields (D43).
        for label, variable, values in (
            ("Format", state.stem_separator_format, OUTPUT_FORMATS),
            ("Bit depth", state.stem_separator_bit_depth, BIT_DEPTH_CHOICES),
            ("Sample rate", state.stem_separator_sample_rate, SAMPLE_RATE_CHOICES),
        ):
            option_row = _row(body, label)
            ttk.Combobox(
                option_row,
                textvariable=variable,
                state="readonly",
                width=10,
                font=styles.FONT_BODY,
                values=list(values),
            ).pack(side=tk.LEFT, padx=6)

        model_row = _row(body, "Model")
        ttk.Combobox(
            model_row,
            textvariable=state.stem_separator_model,
            state="readonly",
            width=14,
            font=styles.FONT_BODY,
            values=MODEL_CHOICES,
        ).pack(side=tk.LEFT, padx=6)

        def _refresh_device_status() -> None:
            state.stem_separator_device_status.set(
                status_line(state.stem_separator_device.get())
            )

        device_row = _row(body, "Device")
        ttk.Combobox(
            device_row,
            textvariable=state.stem_separator_device,
            state="readonly",
            width=8,
            font=styles.FONT_BODY,
            values=list(DEVICE_CHOICES),
        ).pack(side=tk.LEFT, padx=6)
        tk.Button(
            device_row,
            text="Re-check",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_CAPTION,
            padx=8,
            command=_refresh_device_status,
        ).pack(side=tk.LEFT, padx=8)

        tk.Label(
            body,
            textvariable=state.stem_separator_device_status,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            wraplength=460,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(0, 4))

        _refresh_device_status()
        state.stem_separator_device.trace_add(
            "write", lambda *_args: _refresh_device_status()
        )

        # Changed in 3.7.0: the Two stems switch precedes the Stems row it
        # disables (D43).
        tk.Checkbutton(
            body,
            text="Two stems: vocals and instrumental",
            variable=state.stem_separator_two_stem,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w", pady=(4, 0))

        stems_row = _row(body, "Stems")
        stems_grid = tk.Frame(stems_row, bg=styles.BG_WHITE)
        stems_grid.pack(side=tk.LEFT)
        for index, stem in enumerate(SIX_STEM_NAMES):
            button = tk.Checkbutton(
                stems_grid,
                text=stem.capitalize(),
                variable=stem_vars[stem],
                font=styles.FONT_CAPTION,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                disabledforeground=styles.FG_SUB,
                selectcolor=styles.BG_WHITE,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
            )
            button.grid(
                row=index // 3,
                column=index % 3,
                sticky="w",
                padx=(0, 8),
                pady=1,
            )
            stem_buttons[stem] = button

        def _sync_stem_controls(*_args: object) -> None:
            if state.stem_separator_two_stem.get():
                for button in stem_buttons.values():
                    button.config(state="disabled")
                return
            allowed = selectable_stems(state.stem_separator_model.get())
            for stem, button in stem_buttons.items():
                button.config(state="normal" if stem in allowed else "disabled")

        tk.Checkbutton(
            body,
            text="Also write the mix (sum of the selected stems)",
            variable=state.stem_separator_mix,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w", pady=(4, 0))

        state.stem_separator_model.trace_add("write", _sync_stem_controls)
        state.stem_separator_two_stem.trace_add("write", _sync_stem_controls)
        _sync_stem_controls()

    build_card_shell(
        parent,
        title="Stem Separator",
        toggle_var=state.module_toggles["stem_separator"],
        body_builder=_body,
    )
