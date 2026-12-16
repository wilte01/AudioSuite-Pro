# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1).
"""
setup_tab.py — Setup tab for Album Art Normalizer.

Builds the directory picker, resolution selector, and DriverControlsPanel.

Changed in 3.2.0: the tab offers the *Include subfolders* switch when the
window passes its own variable (REC-2).

Changed in 3.3.0: the switch packs above the resolution selector, in the
shared global-options stage every Setup tab opens with.  The resolution
selector is a slider that snaps to the same four sizes the drop-down offered,
read from the processor's own list rather than a second copy.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.ui_common import BaseSetupFrame, choice_slider_row

from ..core.art_processor import RESOLUTION_LABELS


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    resolution: tk.StringVar,
    run_mode: tk.StringVar,
    on_browse: Callable[[], None],
    on_start: Callable[[], None],
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar,
    parallel_var: tk.BooleanVar,
    recursive: tk.BooleanVar | None = None,
    driver_locked: bool = False,
) -> dict[str, Any]:
    """Populate the Setup tab.

    Args:
        parent: The tab Frame to populate.
        folder_path: StringVar bound to the directory entry.
        resolution: StringVar for the selected embedded resolution label.
        run_mode: StringVar for the Dry Run / Live Update combobox.
        on_browse: Callback for the Browse button.
        on_start: Callback for the Start button.
        auto_start_var: Mirrors the driver's Auto Start (display only).
        auto_end_var: Mirrors the driver's Auto End.
        clear_logs_var: Mirrors the driver's Clear Logs (display only).
        parallel_var: Mirrors the driver's Parallel option (display only).
        recursive: The window's *Include subfolders* variable; ``None``
            leaves the switch out.
        driver_locked: True after a Master Driver launch — locks the
            Run Controls panel to the inherited values.

    Returns:
        Dict with keys: start_btn (tk.Button), controls_panel.
    """
    frame = _SetupFrame(
        parent,
        title="Album Art Normalizer",
        start_text="BEGIN ARTWORK NORMALIZATION",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse,
        driver_locked=driver_locked,
        recursive=recursive,
        resolution=resolution,
    )
    return frame.get_widgets()


class _SetupFrame(BaseSetupFrame):
    """Album Art Normalizer Setup tab built on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        resolution: tk.StringVar,
        recursive: tk.BooleanVar | None = None,
        **kwargs: Any,
    ) -> None:
        self._resolution = resolution
        super().__init__(
            parent,
            recursive_var=recursive,
            recursive_target="album_art_normalizer.setup.recursive",
            **kwargs,
        )

    def _build_options(self) -> None:
        tk.Label(
            self,
            text=(
                "Select the folder containing .mp3 or .flac files whose embedded\n"
                "artwork you want to resize to a consistent standard."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(2, 20))

        # The four sizes are a range, so the selector is a slider that can
        # only land on one of them; the variable still holds the label the
        # normaliser reads.
        choice_slider_row(
            self,
            "Embedded Image Resolution",
            self._resolution,
            list(RESOLUTION_LABELS),
            range_text="600 to 1200 px",
            length=160,
        )

        tk.Label(
            self,
            text=(
                "Artwork that does not match the chosen size will be centre-cropped\n"
                "and resized. folder.jpg (if present) is"
                " always normalised to 1000×1000."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(2, 30))
