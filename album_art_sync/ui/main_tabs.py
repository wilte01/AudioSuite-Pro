# Changed in 3.5.1: *Include subfolders* carries the shared Guide link.
"""
main_tabs.py — Builds the Album Art Sync Setup tab.

The Processing and Results tabs come from the shared ``SuiteApp`` shell, so
this module owns only the tool's own settings panel.

Changed in 2.9.0: the Processing and Results builders moved to the shell (C1
stage 2), and the Setup panel now shows the tool's title.

Changed in 3.3.0: renders *Include subfolders* only when the window passes a
variable, above the Configuration group and the Presets, so the tab reads
control strip, global options, local options, start button.  The embedded
resolution is a slider over the command's own valid-size set, rather than a
second copy of the four values.  The minimum candidate dimension and the album
match threshold are sliders too, so every option the Master Driver card offers
is also shown - and editable - here.
"""

import tkinter as tk
from tkinter import filedialog, ttk
from typing import Any, Callable, Optional

from audio_suite_shared import styles
from audio_suite_shared.constants import (
    ART_MATCH_THRESHOLD_CHOICES,
    ART_MIN_DIMENSION_CHOICES,
)
from audio_suite_shared.ui_common import (
    GuideLink,
    choice_slider_row,
    discrete_slider_row,
)
from audio_suite_shared.ui_driver_controls import DriverControlsPanel

from ..utils.cli_args import VALID_EMBED_SIZES


def build_setup_tab(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
    size_var: tk.StringVar,
    min_dim_var: tk.StringVar,
    threshold_var: tk.StringVar,
    purge_var: tk.BooleanVar,
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar,
    parallel_var: tk.BooleanVar,
    on_start: Callable[[], None],
    driver_locked: bool = False,
    on_browse: Optional[Callable[[], None]] = None,
    preset_names: Optional[list[str]] = None,
    on_save_preset: Optional[Callable[[], None]] = None,
    on_delete_preset: Optional[Callable[[], None]] = None,
    on_preset_selected: Optional[Callable[[str], None]] = None,
    title: str = "",
    recursive_var: Optional[tk.BooleanVar] = None,
) -> dict[str, Any]:
    """
    Returns:
        {
            'start_btn':          tk.Button,
            'refresh_preset_list': Callable[[list[str]], None],
            'preset_combo':        ttk.Combobox,
            'controls_panel':      DriverControlsPanel,
        }
    """
    setup_frame = tk.Frame(parent, padx=30, pady=30, bg=styles.BG_WHITE)
    setup_frame.pack(expand=True, fill="both")

    if title:
        tk.Label(
            setup_frame,
            text=title,
            font=styles.FONT_TITLE,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(pady=(0, 15))

    # ── Run Controls panel (mirrors the Master Driver control strip) ─────────
    controls_panel = DriverControlsPanel(
        setup_frame,
        source_var=folder_path,
        mode_var=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse or (lambda: folder_path.set(filedialog.askdirectory())),
    )
    controls_panel.pack(fill="x", pady=(0, 15))
    controls_panel.set_driven(driver_locked)

    # Changed in 3.3.0: the run-wide options pack under the control strip and
    # above the tool's own Configuration group, so the tab reads the same as
    # every other Setup tab.
    if recursive_var is not None:
        s_f = tk.Frame(setup_frame, bg=styles.BG_WHITE)
        s_f.pack(fill="x", pady=(0, 10))
        tk.Checkbutton(
            s_f,
            text="Include subfolders",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            variable=recursive_var,
        ).pack(side=tk.LEFT)
        GuideLink(
            s_f,
            "album_art_sync.setup.recursive",
            text="Guide: Include Subfolders",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(10, 0))

    cfg = tk.LabelFrame(
        setup_frame,
        text=" Configuration ",
        fg=styles.FG_MAIN,
        bg=styles.BG_WHITE,
        padx=15,
        pady=15,
    )

    r_f = tk.Frame(cfg, bg=styles.BG_WHITE)
    r_f.pack(fill="x", pady=5)
    # The four sizes are a range, so they are one slider; the variable keeps
    # the pixel string the run reads.
    choice_slider_row(
        r_f,
        "Embedded Res",
        size_var,
        tuple(str(size) for size in sorted(VALID_EMBED_SIZES)),
        range_text="600 to 1200 px",
        length=150,
    )

    # The candidate floor and the fuzzy-match threshold are the two values the
    # Master Driver card passes on every run; showing them here keeps the tab
    # and the card offering the same options (3.3.0).
    min_f = tk.Frame(cfg, bg=styles.BG_WHITE)
    min_f.pack(fill="x", pady=5)
    discrete_slider_row(
        min_f,
        "Min Image Dimension (px)",
        min_dim_var,
        [float(size) for size in ART_MIN_DIMENSION_CHOICES],
        value_format="{:.0f}",
        length=150,
    )

    thr_f = tk.Frame(cfg, bg=styles.BG_WHITE)
    thr_f.pack(fill="x", pady=5)
    discrete_slider_row(
        thr_f,
        "Album Match Threshold",
        threshold_var,
        list(ART_MATCH_THRESHOLD_CHOICES),
        value_format="{:.2f}",
        length=150,
    )

    p_f = tk.Frame(cfg, bg=styles.BG_WHITE)
    p_f.pack(fill="x", pady=5)
    tk.Checkbutton(
        p_f,
        text="Purge Hidden System Art",
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        variable=purge_var,
    ).pack(side=tk.LEFT)

    # ── Presets ─────────────────────────────────────────────────────
    preset_frame = tk.LabelFrame(
        setup_frame,
        text=" Presets ",
        fg=styles.FG_MAIN,
        bg=styles.BG_WHITE,
        padx=15,
        pady=15,
    )
    preset_frame.pack(fill="x", pady=(0, 20))

    # The tool's own settings come after the run-wide ones (3.3.0).
    cfg.pack(fill="x", pady=20)

    preset_sel_frame = tk.Frame(preset_frame, bg=styles.BG_WHITE)
    preset_sel_frame.pack(fill="x", pady=5)

    tk.Label(
        preset_sel_frame,
        text="Load Preset:",
        fg=styles.FG_MAIN,
        bg=styles.BG_WHITE,
        font=styles.FONT_BODY,
    ).pack(side=tk.LEFT)

    preset_combo = ttk.Combobox(
        preset_sel_frame,
        values=preset_names or [],
        font=styles.FONT_BODY,
        state="readonly",
        width=20,
    )
    preset_combo.pack(side=tk.LEFT, padx=10)

    if on_preset_selected:
        preset_combo.bind(
            "<<ComboboxSelected>>",
            lambda e: on_preset_selected(preset_combo.get()),
        )

    preset_btn_frame = tk.Frame(preset_frame, bg=styles.BG_WHITE)
    preset_btn_frame.pack(fill="x", pady=5)

    tk.Button(
        preset_btn_frame,
        text="Save Preset",
        bg=styles.get_main(),
        fg="white",
        font=styles.FONT_BUTTON,
        command=on_save_preset or (lambda: None),
    ).pack(side=tk.LEFT, padx=(0, 5))

    tk.Button(
        preset_btn_frame,
        text="Delete Preset",
        bg="#999",
        fg="white",
        font=styles.FONT_BUTTON,
        command=on_delete_preset or (lambda: None),
    ).pack(side=tk.LEFT)

    def refresh_preset_list(names: list[str]) -> None:
        preset_combo["values"] = names
        if not names:
            preset_combo.set("")

    # ── Start button ────────────────────────────────────────────────
    start_btn = tk.Button(
        setup_frame,
        text="BEGIN ALBUM ART SYNCH",
        bg=styles.get_main(),
        fg="white",
        font=styles.FONT_BUTTON,
        height=2,
        command=on_start,
    )
    start_btn.pack(side=tk.BOTTOM, fill="x", pady=10)

    return {
        "start_btn": start_btn,
        "refresh_preset_list": refresh_preset_list,
        "preset_combo": preset_combo,
        "controls_panel": controls_panel,
    }
