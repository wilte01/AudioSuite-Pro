"""
utilities_window.py — Builds the Utilities tab card area.

Cards are discovered via the ToolRegistry — adding a new utility tool to
the registry automatically adds its card here.

Changed in 2.0.0: the cards sit in a two-column grid rather than one tall
stack, the card whose Settings are open spans both columns, and the LAUNCH
button is pinned below the scrolling area instead of riding at the end of the
card list.  With seventeen utility tools a single column overflowed the
window before the last four cards and the launch button, so the tab now fits
and the primary action never scrolls out of reach (PLAN_feature_expansion.md
D119).

Changed in 2.3.1 (U-03, released in 2.6.0): fifteen cards, not twenty.  The grid
renders ``driver_by_category``, so the five DSP tools REFINE now runs as
pipeline stages lose their shortcut here while keeping their launcher and CLI
command (PLAN_restoration_2026-10-31.md).

Changed in 2.1.0: a plugin tool without a card module gets the generic plugin card, and
select-all includes plugin tools.

Changed in 2.3.1: an expanded card always starts a fresh row at column 0, so a
card opened from the right column spans the window like one opened from the
left instead of filling only the right half (PLAN_restoration_2026-10-31.md
L-01).

Changed in 2.6.0: the cards are grouped, not merely ordered.
``utility_sections`` splits the registry's utility population into captioned
sections - Convert & Import, Tags & Artwork, Analysis & Inspection, Repair &
Processing, Organise & File Handling, then Plugins last - so nineteen flat
cards read as six short lists.  A caption is a full-width row above its cards,
and the displayed order stays the sequential batch order, so the tab and a run
never disagree about what comes first (PLAN_2026-11-08_util_card_grouping.md).

Changed in 3.4.0: every card cell carries its step number, a readiness mark
that follows the argument builder, and its one-sentence run-order note.
Changed in 3.5.1: the per-card run-order sentences move to the Master Driver
guide's Run Order Notes table; the tab header carries one Guide: Run order
link and each card keeps its step number and readiness mark (Phase 6).
"""

from __future__ import annotations

import importlib
import logging
import os
import tkinter as tk
from tkinter import filedialog
from typing import Any, Callable

from audio_suite_shared import styles
from audio_suite_shared.plugin_system import get_plugins
from audio_suite_shared.tool_plugin import (
    ToolManifest,
    get_registry,
    utility_sections,
)
from audio_suite_shared.ui_common import GuideLink

from ..state.app_state import AppState
from .group_caption import GroupCaption

_log = logging.getLogger(__name__)

# Mapping for cards whose module name doesn't follow the
# ``{tool_id}_card`` convention.  Key = manifest id, value = module name.
_CARD_MODULE_OVERRIDES: dict[str, str] = {
    "asx_extractor": "asx_card",
}


#: Cards per row inside the scroll area.  Two columns halve the stacked
#: height; a caption row spans both of them.
_CARD_COLUMNS = 2


class _CardCell(tk.Frame):
    """One grid cell holding one card, plus the hook the card reports to.

    A card's shell looks for ``on_card_expand`` on the frame it was built into
    (``_card_base._expansion_hook``), so the grid can hand the open card the
    full width without every card file learning about the layout.
    """

    def __init__(
        self,
        parent: tk.Misc,
        on_card_expand: Callable[[bool], None],
        *,
        step: int = 0,
        ready: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__(parent, bg=styles.BG_APP)
        self.on_card_expand = on_card_expand
        self.card_step = step
        self.card_ready = ready
        self.card_watchers: list[Callable[[], None]] = []


def build(
    parent: tk.Frame,
    state: AppState,
    on_run: "Callable[[], None]",
    on_open_undo: "Callable[[], None] | None" = None,
) -> tk.Button:
    """Build the Utilities tab content. Returns the LAUNCH button.

    Cards are laid out in :data:`_CARD_COLUMNS` weighted columns under one
    full-width caption per group; opening a card's Settings re-lays the grid so
    that card spans both columns and the cards after it continue on the
    following row.  The LAUNCH button is packed before the scroll area, so it
    keeps a strip at the bottom of the tab and cannot scroll away.

    Args:
        parent: The parent frame to pack into.
        state: The shared driver app state.
        on_run: Callback for the LAUNCH UTILITY PROCESS button.
        on_open_undo: Callback that opens the Undo Tag Edits window, or
            ``None`` to render the undo card without a live button.
    """
    # ── Pinned launch button ─────────────────────────────────────────────────
    # Packed first (side=BOTTOM) so the canvas below takes the remaining space;
    # it is the tab's primary action and must not need scrolling to reach.
    launch_frame = tk.Frame(parent, bg=styles.BG_APP)
    launch_frame.pack(side=tk.BOTTOM, fill="x", padx=20, pady=(8, 12))
    util_run_btn = tk.Button(
        launch_frame,
        text="LAUNCH UTILITY PROCESS",
        font=styles.FONT_TITLE,
        bg=styles.get_main(),
        fg="white",
        height=2,
        command=on_run,
    )
    util_run_btn.pack(fill="x", expand=True)

    GuideLink(
        parent,
        "master_driver.run_order",
        text="Guide: Run order",
        bg=styles.BG_APP,
    ).pack(side=tk.TOP, anchor="w", padx=20, pady=(6, 0))

    canvas = tk.Canvas(parent, bg=styles.BG_APP, highlightthickness=0)
    scrollbar = tk.Scrollbar(parent, orient="vertical", command=canvas.yview)
    scroll_frame = tk.Frame(canvas, bg=styles.BG_APP)

    window_id = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True, padx=(20, 0), pady=10)
    scrollbar.pack(side="right", fill="y", padx=(0, 5))

    # Stretch scroll_frame to fill the full canvas width
    canvas.bind("<Configure>", lambda e: canvas.itemconfig(window_id, width=e.width))

    def _sync_scrollregion(_event: "tk.Event[tk.Misc] | None" = None) -> None:
        canvas.configure(scrollregion=canvas.bbox("all"))

    scroll_frame.bind("<Configure>", _sync_scrollregion)

    grid_host = tk.Frame(scroll_frame, bg=styles.BG_APP)
    grid_host.pack(fill="x")
    for column in range(_CARD_COLUMNS):
        grid_host.columnconfigure(column, weight=1, uniform="util_card")
    grid_host.bind("<Configure>", _sync_scrollregion)

    cells: list[_CardCell] = []
    expanded: dict[_CardCell, bool] = {}
    #: Captions and cells in render order.  One list, so a caption is laid out
    #: by the same pass that places the cards and cannot drift out of step.
    items: list[GroupCaption | _CardCell] = []

    def _relayout() -> None:
        """Place every item again: captions take a row, cards two cells."""
        for item in items:
            item.grid_forget()
        row = column = 0
        for item in items:
            if isinstance(item, GroupCaption):
                # A caption is a full-width row, so its group always starts at
                # the left edge; a half-filled row above it goes unused.
                if column > 0:
                    column = 0
                    row += 1
                item.grid(row=row, column=0, columnspan=_CARD_COLUMNS, sticky="ew")
                row += 1
                continue
            span = _CARD_COLUMNS if expanded.get(item, False) else 1
            if span > 1 and column > 0:
                # A spanning card must start at the left edge.  Gridded at
                # column 1 it would claim columns 1 and 2, and column 2 is an
                # implicit third column no ``columnconfigure`` weights - so a
                # right-column card's Settings filled the right half of the
                # window instead of all of it (it must wrap to a fresh row).
                column = 0
                row += 1
            item.grid(row=row, column=column, columnspan=span, sticky="new")
            column += span
            if column >= _CARD_COLUMNS:
                column = 0
                row += 1
        # Re-gridding can change the content height without changing the
        # scroll frame's own size, so the scrollregion is refreshed explicitly.
        canvas.after_idle(_sync_scrollregion)

    def _card_is_ready(tool_id: str) -> bool:
        """Return whether a ticked card's builder accepts its current settings."""
        toggle = state.module_toggles.get(tool_id)
        if toggle is not None and not toggle.get():
            return True
        from ..runner import arg_builder

        mode_flag = (
            "--live" if state.util_global_mode.get() == "Live Update" else "--dry"
        )
        start_flag = "--start" if state.util_auto_start.get() else "--no-start"
        end_flag = "--end" if state.util_auto_end.get() else "--no-end"
        args = arg_builder._build_utility_tool_args(
            tool_id,
            state.dir_path.get(),
            mode_flag,
            start_flag,
            end_flag,
            state,
        )
        return bool(args)

    def _add_cell(step: int, tool_id: str) -> _CardCell:
        """Create the next cell, wired to reflow the grid when its card opens."""
        holder: list[_CardCell] = []

        def _on_card_expand(is_open: bool) -> None:
            opened = holder[0]
            expanded[opened] = is_open
            _relayout()

        def _ready(tid: str = tool_id) -> bool:
            return _card_is_ready(tid)

        cell = _CardCell(
            grid_host,
            _on_card_expand,
            step=step,
            ready=_ready,
        )
        holder.append(cell)
        cells.append(cell)
        expanded[cell] = False
        return cell

    # Build the cards group by group.  A plugin that ships only a CLI entry
    # point has no launcher for the driver to open, so it gets no cell at all
    # rather than an empty one; a section whose every card failed to build is
    # dropped with them, never left as a caption over nothing.
    registry = get_registry()
    step_number = 0
    for heading, manifests in utility_sections(registry.driver_by_category("utility")):
        caption = GroupCaption(grid_host, heading)
        section: list[_CardCell] = []
        for manifest in manifests:
            step_number += 1
            cell = _add_cell(step_number, manifest.id)
            if manifest.id == "converter":
                # converter card has extra callbacks — handle specially
                _build_converter_card(cell, state)
            elif manifest.id == "undo_tag_edits":
                # undo card has a dedicated open callback — handle specially
                _build_undo_card(cell, state, on_open_undo)
            else:
                _build_card(manifest.id, cell, state)
            if not cell.winfo_children():
                # No card was built (a failed import, or undo without a
                # callback).  Drop the cell so the grid keeps no empty slot.
                cells.remove(cell)
                del expanded[cell]
                cell.destroy()
                continue
            section.append(cell)
        if section:
            items.append(caption)
            items.extend(section)
        else:
            # Every card in the section failed to build; a caption over
            # nothing would read as a broken group.
            caption.destroy()

    # One update path for every readiness mark: a trace on every live state
    # variable, so a typed field, a slider, a checkbox or a pre-fill all refresh
    # the card header the same way.
    def _refresh_marks() -> None:
        """Re-ask every cell's builder whether its card is ready."""
        for cell in cells:
            for refresh in list(cell.card_watchers):
                refresh()

    watched: list[Any] = []
    for value in vars(state).values():
        if isinstance(value, tk.Variable):
            watched.append(value)
    toggles_value: Any = getattr(state, "module_toggles", {})
    if isinstance(toggles_value, dict):
        watched.extend(
            var for var in toggles_value.values() if isinstance(var, tk.Variable)
        )
    for variable in watched:
        try:
            variable.trace_add("write", lambda *_args: _refresh_marks())
        except tk.TclError:
            pass

    _relayout()

    canvas.bind(
        "<MouseWheel>",
        lambda e: canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"),
    )

    return util_run_btn


def _build_card(tool_id: str, parent: tk.Frame, state: AppState) -> None:
    """Build the card for *tool_id*, plugin-aware.

    A first-party tool is looked up by its module name, as it always has been.
    A plugin supplies its own builder through ``[tool.ui].entry``; if it ships
    none (or that builder fails), the generic plugin card renders instead, so
    the tool is always reachable from the tab.

    Args:
        tool_id: The manifest id of the card to build.
        parent: The cell the card is built into.
        state: The Master Driver state holding the module toggles.
    """
    mod_name = _CARD_MODULE_OVERRIDES.get(tool_id, f"{tool_id}_card")
    try:
        mod = importlib.import_module(f"master_driver.ui.cards.{mod_name}")
        mod.build(parent, state)
        return
    except (ImportError, AttributeError) as exc:
        manifest = get_registry().get(tool_id)
        if manifest is None or not manifest.plugin:
            _log.warning("No card UI for tool %r: %s", tool_id, exc)
            return
    _build_plugin_card(manifest, parent, state)


def _build_plugin_card(
    manifest: ToolManifest, parent: tk.Frame, state: AppState
) -> None:
    """Build a plugin's own card, falling back to the generic one.

    Args:
        manifest: The plugin's tool manifest.
        parent: The cell the card is built into.
        state: The Master Driver state holding the module toggles.
    """
    if manifest.ui_entry:
        try:
            hook = get_plugins().resolve(manifest.ui_entry)
            hook(parent, state)
            return
        # Changed in 2.4.1: BLE001 triage (WP-7 of
        # PLAN_2026-11-03_2.4.1_stop_the_drift.md, D-31).
        except Exception as exc:  # noqa: BLE001 - a plugin card must not kill the tab
            _log.warning(
                "Plugin card for %r failed (%s); using the generic card",
                manifest.id,
                exc,
            )
    from .cards import plugin_card

    plugin_card.build(parent, state, manifest)


def _build_converter_card(parent: tk.Frame, state: AppState) -> None:
    """Build the converter card with its extra callbacks."""
    from .cards import converter_card

    converter_card.build(
        parent,
        state,
        on_browse_output=lambda: _browse_output(state),
        on_toggle=lambda: update_format_detection(state),
    )


def _build_undo_card(
    parent: tk.Frame,
    state: AppState,
    on_open: "Callable[[], None] | None" = None,
) -> None:
    """Build the Undo Tag Edits card with its dedicated open callback."""
    from .cards import undo_tag_edits_card

    if on_open is None:
        return
    undo_tag_edits_card.build(parent, state, on_open)


def _browse_output(state: AppState) -> None:
    folder = filedialog.askdirectory()
    if folder:
        state.converter_output_dir.set(folder)


def update_format_detection(state: AppState) -> None:
    dir_path = state.dir_path.get()
    detected_label = getattr(state, "_converter_detected_label", None)
    format_menu = getattr(state, "_converter_format_menu", None)

    if not dir_path or not os.path.isdir(dir_path):
        if detected_label:
            detected_label.config(text="")
        return

    # The converter's own scanner owns the rules: it walks subfolders,
    # accepts mixed source formats, and reports the per-format counts.
    from music_format_converter.core.formats import scan_input_directory

    result = scan_input_directory(dir_path)

    if not result.ok:
        _log.warning(
            "Format discovery failed for %s: %s",
            dir_path,
            result.error_message,
            exc_info=True,
        )
        state.converter_available_formats = list(state.converter_all_formats)
        if format_menu:
            format_menu["values"] = tuple(state.converter_all_formats)
        if detected_label:
            detected_label.config(text="")
        return

    if not result.file_count:
        state.converter_available_formats = list(state.converter_all_formats)
        if format_menu:
            format_menu["values"] = tuple(state.converter_all_formats)
        if detected_label:
            detected_label.config(
                text="\u26a0 No audio files found", fg=styles.COLOR_ERROR
            )
        return

    if detected_label:
        detected_label.config(
            text=result.status_text,
            fg=styles.COLOR_SUCCESS,
        )

    state.converter_available_formats = list(result.output_formats)

    if format_menu:
        format_menu["values"] = tuple(state.converter_available_formats)
        current = state.converter_output_format.get()
        if current not in state.converter_available_formats:
            if state.converter_available_formats:
                new_fmt = (
                    "mp3"
                    if "mp3" in state.converter_available_formats
                    else state.converter_available_formats[0]
                )
                state.converter_output_format.set(new_fmt)
            else:
                state.converter_output_format.set("")
