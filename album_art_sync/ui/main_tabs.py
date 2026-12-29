# Changed in 4.1.0: the Setup tab uses the shared BaseSetupFrame, so its
# settings are flat rows with the canonical parameter labels (W3-4).
"""main_tabs.py — Builds the Album Art Sync Setup tab.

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

Changed in 4.1.0: the tab sits on the shared ``BaseSetupFrame`` and builds its
flat rows from the shared parameter definitions, so the window and card show
the same labels, stops and order with no Configuration group
(PLAN_2026-12-26_parameter_consistency.md W3-4).
"""

import tkinter as tk
from typing import Any, Callable, Optional

from audio_suite_shared import styles
from audio_suite_shared.ui_common import BaseSetupFrame
from audio_suite_shared.ui_rows import spec_choice_slider_row

from ..core import parameters
from . import rows as album_art_rows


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
    on_save_preset: Optional[Callable[[str], None]] = None,
    on_delete_preset: Optional[Callable[[str], None]] = None,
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
    frame = _SetupFrame(
        parent,
        title=title or "Album Art Synchronizer v6.0 (Optimized)",
        start_text="BEGIN ALBUM ART SYNCH",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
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
        recursive_var=recursive_var,
        size_var=size_var,
        min_dim_var=min_dim_var,
        threshold_var=threshold_var,
        purge_var=purge_var,
    )
    frame.refresh_preset_list(preset_names)
    return frame.get_widgets()


class _SetupFrame(BaseSetupFrame):
    """Album Art Sync Setup tab built on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        *,
        size_var: tk.StringVar,
        min_dim_var: tk.StringVar,
        threshold_var: tk.StringVar,
        purge_var: tk.BooleanVar,
        **kwargs: Any,
    ) -> None:
        self._size_var = size_var
        self._min_dim_var = min_dim_var
        self._threshold_var = threshold_var
        self._purge_var = purge_var
        super().__init__(
            parent,
            recursive_target="album_art_sync.setup.recursive",
            **kwargs,
        )

    def _build_options(self) -> None:
        spec_choice_slider_row(
            self,
            parameters.EMBED_SIZE,
            self._size_var,
            range_text=parameters.EMBED_SIZE_RANGE_TEXT,
            label_width=28,
            length=150,
        )
        spec_choice_slider_row(
            self,
            parameters.MIN_DIMENSION,
            self._min_dim_var,
            label_width=28,
            length=150,
        )
        spec_choice_slider_row(
            self,
            parameters.MATCH_THRESHOLD,
            self._threshold_var,
            label_width=28,
            length=150,
        )
        purge_row = tk.Frame(self, bg=styles.BG_WHITE)
        purge_row.pack(fill="x", pady=5)
        album_art_rows.switch_button(
            purge_row,
            parameters.PURGE,
            self._purge_var,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
