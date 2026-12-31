"""controls.py — the Spectral Viewer's parameter panel and file list.

Kept out of ``app.py`` so the widget wiring has one home and the app is left
with state, rendering and export. The panel owns no logic: it exposes the
widgets and forwards the user actions (browse, export-folder browse, scan,
select, render, export, open editor) to callbacks the app supplies, which is
also what lets the GUI tests assert the wiring without a real mainloop.

Changed in 1.3.0: initial version (PLAN_feature_expansion.md Item 3.1).
Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.3.0: the colour range and FFT size are sliders bounded by the
ranges the command validates; the time window and max frequency stay typed
because they depend on the loaded file.

Changed in 3.4.0: the colour-map list is the core module's ``CMAP_CHOICES``,
which the Master Driver card reads too.

Changed in 3.4.0: the panel is 360 px wide so the slider range labels are
not clipped at the 1200 x 800 window size.

Changed in 3.6.0: adds the time-range readout and the Open in Waveform Editor
button (PLAN_2026-12-17_feature_roadmap.md WP-1).

Changed in 4.1.0: the settings rows come from the shared Spectral Viewer rows
and parameter specs, including the export folder row, the one-row Time (s):
window and the validation caption (PLAN_2026-12-26_parameter_consistency.md
W4-7).
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from tkinter import ttk

from audio_suite_shared import styles
from spectral_viewer.core import parameters
from spectral_viewer.ui import rows as spectral_rows

#: Width of the left-hand control column, in pixels.  360 leaves room for the
#: "Colour range (dB)" and "FFT size (samples)" rows and their range captions.
PANEL_WIDTH = 360


@dataclass(frozen=True)
class ViewerControls:
    """Widgets the app needs to read or enable later.

    Attributes:
        path_entry: The audio file / folder entry.
        file_list: The picked folder's audio files.
        render_button: Re-renders the current selection and settings.
        export_button: Writes the displayed figure as a PNG.
        open_editor_button: Opens the selected file in Waveform Editor.
        output_entry: The export folder entry.
        browse_output_button: Opens the export folder dialog.
        validation_label: Shows the shared window validation caption.
    """

    path_entry: tk.Entry
    file_list: tk.Listbox
    render_button: tk.Button
    export_button: tk.Button
    open_editor_button: tk.Button
    output_entry: tk.Entry
    browse_output_button: tk.Button
    validation_label: tk.Label


def build_controls(
    parent: tk.Misc,
    *,
    path_var: tk.StringVar,
    output_dir_var: tk.StringVar,
    start_var: tk.StringVar,
    end_var: tk.StringVar,
    max_freq_var: tk.StringVar,
    db_range_var: tk.StringVar,
    n_fft_var: tk.StringVar,
    cmap_var: tk.StringVar,
    time_range_var: tk.StringVar,
    on_browse: Callable[[], None],
    on_browse_output: Callable[[], None],
    on_scan: Callable[[], None],
    on_select: Callable[[object], None],
    on_render: Callable[[], None],
    on_export: Callable[[], None],
    on_open_editor: Callable[[], None],
) -> ViewerControls:
    """Build the left-hand control panel.

    Args:
        parent: Frame to build into (pack-managed by this function).
        path_var: Holds the audio file or folder path.
        output_dir_var: Holds the export folder for suggested PNG names.
        start_var: Window start in seconds.
        end_var: Window end in seconds (``0`` = to the end).
        max_freq_var: Highest displayed frequency in Hz (``0`` = Nyquist).
        db_range_var: Colour floor in dB below the peak.
        n_fft_var: FFT window size in samples.
        cmap_var: Selected colour map name.
        time_range_var: Visible time range readout text.
        on_browse: Called by the audio Browse button.
        on_browse_output: Called by the export-folder Browse button.
        on_scan: Called by the Scan button (loads the file list).
        on_select: Called when the file list selection changes.
        on_render: Called by the Render button.
        on_export: Called by the Export PNG button.
        on_open_editor: Called by the Open in Waveform Editor button.

    Returns:
        A :class:`ViewerControls` holding the widgets the app reads.
    """
    panel = tk.Frame(parent, bg=styles.BG_WHITE, width=PANEL_WIDTH)
    panel.pack(side=tk.LEFT, fill="y", padx=(0, 10))
    panel.pack_propagate(False)

    tk.Label(
        panel,
        text="Audio file or folder",
        font=styles.FONT_LABEL,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    ).pack(anchor="w")

    path_row = tk.Frame(panel, bg=styles.BG_WHITE)
    path_row.pack(fill="x", pady=(2, 0))
    path_entry = tk.Entry(
        path_row,
        textvariable=path_var,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    )
    path_entry.pack(side=tk.LEFT, fill="x", expand=True)
    action_row = tk.Frame(panel, bg=styles.BG_WHITE)
    action_row.pack(fill="x", pady=(4, 6))
    tk.Button(
        action_row,
        text="Browse",
        command=on_browse,
        font=styles.FONT_BUTTON,
        bg=styles.get_main(),
        fg="white",
        relief="flat",
        padx=8,
    ).pack(side=tk.LEFT)
    tk.Button(
        action_row,
        text="Scan",
        command=on_scan,
        font=styles.FONT_BUTTON,
        bg=styles.get_main(),
        fg="white",
        relief="flat",
        padx=8,
    ).pack(side=tk.LEFT, padx=(4, 0))

    list_row = tk.Frame(panel, bg=styles.BG_WHITE)
    list_row.pack(fill="both", expand=True)
    file_list = tk.Listbox(
        list_row,
        font=styles.FONT_MONO,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        height=12,
        activestyle="none",
        exportselection=False,
    )
    file_list.pack(side=tk.LEFT, fill="both", expand=True)
    scroll_style = ttk.Style()
    scroll_style.configure(
        "Viewer.Vertical.TScrollbar",
        background=styles.BG_TROUGH,
        troughcolor=styles.BG_LIGHT,
        arrowcolor=styles.FG_MAIN,
        bordercolor=styles.BG_LIGHT,
        lightcolor=styles.BG_TROUGH,
        darkcolor=styles.BG_TROUGH,
    )
    scroll = ttk.Scrollbar(
        list_row,
        command=file_list.yview,
        orient="vertical",
        style="Viewer.Vertical.TScrollbar",
    )
    scroll.pack(side="right", fill="y")
    file_list.configure(yscrollcommand=scroll.set)
    file_list.bind("<<ListboxSelect>>", on_select)

    # Changed in 3.6.0: visible time range readout (WP-1).
    tk.Label(
        panel,
        textvariable=time_range_var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
        anchor="w",
    ).pack(fill="x", pady=(4, 0))

    settings = tk.Frame(panel, bg=styles.BG_WHITE)
    settings.pack(fill="x", pady=(8, 0))

    output_entry, browse_output_button, _ = spectral_rows.output_row(
        settings,
        output_dir_var,
        on_browse_output,
        label_width=None,
        pady=1,
    )
    spectral_rows.time_range_row(
        settings,
        start_var,
        end_var,
        label_width=None,
        pady=1,
    )
    spectral_rows.max_freq_row(
        settings,
        max_freq_var,
        label_width=None,
        pady=1,
    )
    validation_label = spectral_rows.validation_caption(
        settings,
        start_var=start_var,
        end_var=end_var,
        max_freq_var=max_freq_var,
    )
    # The colour floor and the FFT window are bounded, so they slide; the time
    # window and max frequency stay typed because they follow the loaded file.
    spectral_rows.slider_row(
        settings,
        parameters.DB_RANGE,
        db_range_var,
        label_width=18,
        length=120,
    )
    spectral_rows.slider_row(
        settings,
        parameters.N_FFT,
        n_fft_var,
        label_width=18,
        length=120,
    )
    spectral_rows.choice_row(
        settings,
        parameters.CMAP,
        cmap_var,
        label_width=18,
        combo_width=12,
        pady=1,
    )

    button_row = tk.Frame(panel, bg=styles.BG_WHITE)
    button_row.pack(fill="x", pady=(10, 0))
    render_button = tk.Button(
        button_row,
        text="Render",
        command=on_render,
        font=styles.FONT_BUTTON,
        bg=styles.get_main(),
        fg="white",
        relief="flat",
        padx=10,
    )
    render_button.pack(side=tk.LEFT)
    export_button = tk.Button(
        button_row,
        text="Export PNG",
        command=on_export,
        font=styles.FONT_BUTTON,
        bg=styles.get_main(),
        fg="white",
        disabledforeground=styles.FG_ON_ACCENT_LOCKED,
        relief="flat",
        padx=10,
        state="disabled",
    )
    export_button.pack(side=tk.LEFT, padx=(6, 0))

    # Changed in 3.6.0: opens the selected file in the Waveform Editor (WP-1).
    open_editor_button = tk.Button(
        panel,
        text="Open in Waveform Editor",
        command=on_open_editor,
        font=styles.FONT_BUTTON,
        bg=styles.get_main(),
        fg="white",
        disabledforeground=styles.FG_ON_ACCENT_LOCKED,
        relief="flat",
        padx=10,
        state="disabled",
    )
    open_editor_button.pack(fill="x", pady=(6, 0))

    return ViewerControls(
        path_entry=path_entry,
        file_list=file_list,
        render_button=render_button,
        export_button=export_button,
        open_editor_button=open_editor_button,
        output_entry=output_entry,
        browse_output_button=browse_output_button,
        validation_label=validation_label,
    )
