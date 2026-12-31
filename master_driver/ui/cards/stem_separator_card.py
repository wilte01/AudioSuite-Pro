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

Changed in 4.1.0: the card builds its headings, labels, required caption,
device row and three-column stem grid from the shared parameter definition and
rows, and saves every edit to the shared preference store (W4-5).
"""

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from master_driver.ui.cards._card_base import (
    add_folder_row,
    add_scope_row,
    build_card_shell,
)
from stem_separator.core import parameters
from stem_separator.ui import rows as stem_rows


# The card builds the same rows and stem grid as the standalone window.
def build(parent: tk.Frame, state: "AppState") -> None:
    def _body(body: tk.Frame) -> None:
        output_dir = state.stem_separator_output_dir
        output_format = state.stem_separator_format
        bit_depth = state.stem_separator_bit_depth
        sample_rate = state.stem_separator_sample_rate
        model = state.stem_separator_model
        device = state.stem_separator_device
        two_stem = state.stem_separator_two_stem
        stem_vars = {
            "vocals": state.stem_separator_vocals,
            "drums": state.stem_separator_drums,
            "bass": state.stem_separator_bass,
            "other": state.stem_separator_other,
            "guitar": state.stem_separator_guitar,
            "piano": state.stem_separator_piano,
        }
        mix = state.stem_separator_mix

        add_scope_row(
            body,
            state,
            "stem_recursive",
            text=parameters.RECURSIVE.label,
        )

        stem_rows.group_heading(body, parameters.GROUP_OUTPUT)
        add_folder_row(
            body,
            state,
            parameters.OUTPUT.label,
            parameters.STATE_VARIABLES["output_dir"],
            title=parameters.OUTPUT_DIALOG_TITLE,
            label_width=24,
            pady=1,
        )
        stem_rows.required_caption(
            body,
            output_dir=output_dir,
            model=model,
            two_stem=two_stem,
            stem_vars=stem_vars,
        )
        for spec, variable in (
            (parameters.FORMAT, output_format),
            (parameters.BIT_DEPTH, bit_depth),
            (parameters.SAMPLE_RATE, sample_rate),
        ):
            stem_rows.choice_row(
                body,
                spec,
                variable,
                label_width=24,
                combo_width=10,
            )

        stem_rows.group_heading(body, parameters.GROUP_MODEL)
        stem_rows.choice_row(
            body,
            parameters.MODEL,
            model,
            label_width=24,
            combo_width=16,
        )
        stem_rows.device_row(
            body,
            device,
            state.stem_separator_device_status,
            label_width=24,
        )

        stem_rows.group_heading(body, parameters.GROUP_STEMS)
        stem_rows.two_stem_switch(body, two_stem)
        stem_rows.stem_switch_grid(
            body,
            stem_vars,
            model,
            two_stem,
        )
        stem_rows.mix_switch(body, mix)

        stem_rows.trace_card_preferences(state)

    build_card_shell(
        parent,
        title="Stem Separator",
        toggle_var=state.module_toggles["stem_separator"],
        body_builder=_body,
    )
