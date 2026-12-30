# Changed in 4.1.0: W3-8 builds the setup controls from the shared parameter
# definitions, using the same labels, order and bounds as the Master Driver card.
# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1).
"""
setup_tab.py
Builds the Setup tab widgets for Lyrics Manager.
Receives parent frame and tk variables; returns a dict of widgets.

Changed in 3.2.0: the tab offers the *Include subfolders* switch when the
window passes its own variable (REC-2).

Changed in 3.3.0: the switch packs above the lyric-source settings, in the
shared global-options stage every Setup tab opens with.  The request timeout
is a slider over 1-60 seconds, showing its value above the track and the span
to its right.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from audio_suite_shared import styles
from audio_suite_shared.ui_common import BaseSetupFrame, GuideLink, load_preset_names
from audio_suite_shared.ui_rows import spec_choice_row, spec_slider_row

from ..core import parameters
from . import rows as lyrics_rows


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
    provider: tk.StringVar,
    request_timeout: tk.StringVar,
    skip_existing: tk.BooleanVar,
    plain_fallback: tk.BooleanVar,
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar,
    parallel_var: tk.BooleanVar,
    on_browse: Callable[[], None],
    on_start: Callable[[], None],
    driver_locked: bool = False,
    parallel_mode: tk.BooleanVar | None = None,
    max_workers: tk.IntVar | None = None,
    on_preset_selected: Callable[[str], None] | None = None,
    on_save_preset: Callable[[str], None] | None = None,
    on_delete_preset: Callable[[str], None] | None = None,
    recursive: tk.BooleanVar | None = None,
) -> dict[str, Any]:
    """
    Populate the Setup tab.

    Args:
        parent:            The tab Frame to populate.
        folder_path:       StringVar bound to folder entry.
        run_mode:          StringVar for Dry Run / Live Update combobox.
        provider:          StringVar holding the selected lyric provider.
        request_timeout:   StringVar holding the per-request timeout seconds.
        skip_existing:     BooleanVar for the skip-already-tagged toggle.
        plain_fallback:    BooleanVar for the store-unsynced-lyrics toggle.
        auto_start_var:    BooleanVar bound to the Auto Start checkbox.
        auto_end_var:      BooleanVar bound to the Auto End checkbox.
        clear_logs_var:    Tk variable mirroring the driver's Clear Logs
                           state (checkbox stays inert).
        parallel_var:      Tk variable mirroring the driver's Parallel
                           state (checkbox stays inert).
        on_browse:         Callback for Browse button.
        on_start:          Callback for Begin button.
        driver_locked:     True when launched via the Master Driver; locks
                           the Run Controls panel to inherited values.
        parallel_mode:     BooleanVar for the tool-specific parallel
                           processing toggle (functional worker setting).
        max_workers:       IntVar for worker count.
        on_preset_selected: Name-taking callback for preset selection.
        on_save_preset:    Name-taking callback for Save Preset button.
        on_delete_preset:  Name-taking callback for Delete Preset button.
        recursive:         The window's *Include subfolders* variable;
                           ``None`` leaves the switch out.

    Returns:
        Dict with keys: start_btn (tk.Button), preset_combo (ttk.Combobox),
        refresh_preset_list (Callable[[], None]), controls_panel.
    """
    frame = _SetupFrame(
        parent,
        title="Lyrics Manager",
        start_text="BEGIN LYRIC LOOKUP",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse,
        driver_locked=driver_locked,
        preset_loader=lambda: load_preset_names("lyrics_presets_list"),
        on_preset_selected=on_preset_selected,
        on_save_preset=on_save_preset,
        on_delete_preset=on_delete_preset,
        recursive=recursive,
        provider=provider,
        request_timeout=request_timeout,
        skip_existing=skip_existing,
        plain_fallback=plain_fallback,
        parallel_mode=parallel_mode,
        max_workers=max_workers,
    )
    return frame.get_widgets()


class _SetupFrame(BaseSetupFrame):
    """Lyrics Manager Setup tab skeleton on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        *,
        provider: tk.StringVar,
        request_timeout: tk.StringVar,
        skip_existing: tk.BooleanVar,
        plain_fallback: tk.BooleanVar,
        parallel_mode: tk.BooleanVar | None = None,
        max_workers: tk.IntVar | None = None,
        recursive: tk.BooleanVar | None = None,
        **kwargs: Any,
    ) -> None:
        # Tool-specific option state must be bound before super().__init__,
        # which calls _layout() -> _build_options() during construction.
        self._provider = provider
        self._request_timeout = request_timeout
        self._skip_existing = skip_existing
        self._plain_fallback = plain_fallback
        self._parallel_mode = parallel_mode
        self._max_workers = max_workers
        super().__init__(
            parent,
            recursive_var=recursive,
            recursive_label=parameters.RECURSIVE.label,
            recursive_target="lyrics_manager.setup.recursive",
            **kwargs,
        )

    def _build_options(self) -> None:
        # --- Lyric source (provider) ---
        spec_choice_row(
            self.options_target,
            parameters.provider_spec(str(self._provider.get())),
            self._provider,
            label_width=24,
            combo_width=25,
            pady=(15, 0),
        )
        GuideLink(
            self.options_target,
            "lyrics_manager.setup.lyric_source",
            text="Guide: Lyric matching",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        # --- Request timeout ---
        spec_slider_row(
            self.options_target,
            parameters.TIMEOUT,
            self._request_timeout,
            label_width=24,
            length=220,
        )

        # --- Skip existing lyrics ---
        tk.Checkbutton(
            self.options_target,
            text=parameters.SKIP_EXISTING.label,
            variable=self._skip_existing,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY_B,
        ).pack(anchor="w", pady=(15, 0))
        GuideLink(
            self.options_target,
            "lyrics_manager.setup.skip_existing",
            text="Guide: Skip existing",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        # --- Plain-text fallback ---
        tk.Checkbutton(
            self.options_target,
            text=parameters.PLAIN_FALLBACK.label,
            variable=self._plain_fallback,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY_B,
        ).pack(anchor="w", pady=(15, 0))
        GuideLink(
            self.options_target,
            "lyrics_manager.setup.plain_fallback",
            text="Guide: Plain-text storage",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        # --- Parallel processing (tool-specific worker setting) ---
        if self._parallel_mode is not None and self._max_workers is not None:
            lyrics_rows.parallel_row(
                self.options_target,
                self._parallel_mode,
                self._max_workers,
                font=styles.FONT_BODY,
                length=220,
                pady=(10, 0),
            )
