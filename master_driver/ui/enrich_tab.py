"""
ui/enrich_tab.py
Builds the ENRICH tab — tag and metadata tools only.

Modules are stacked in a single column, each as a collapsible panel
matching the style used in the REFINE section (audio_refinery setup_tab).

Cards are discovered dynamically via the ToolRegistry — adding a new
enrich tool to the registry automatically adds its card here.

Changed in 2.1.0: a plugin tool without a card module gets the generic plugin card.

Changed in 2.6.0: the cards are grouped, like the Utilities tab's.  A
full-width caption above each run of cards names the step it belongs to - Tag
Cleanup, Identification, Loudness & Genre, Analysis, Artwork & Lyrics - and the
groups are contiguous runs of the existing enrich order, so the run a
sequential batch performs is unchanged
(PLAN_2026-11-08_enrich_card_grouping.md).
Changed in 3.2.0: one *Include subfolders* switch above the cards sets every
enrich card's own scope, the way SELECT ALL sets their module toggles
(Q-2 follow-up).
Changed in 3.3.0: Album Art Sync gains its scope card, so
``art_sync_recursive`` joins the set the global switch writes
(``PLAN_2026-12-06_3.3.0_album_grouping.md``).
Changed in 3.5.1: the global *Include subfolders* switch links to its
Master Driver guide section.
"""

from __future__ import annotations

import importlib
import logging
import tkinter as tk
from typing import Callable, cast

from audio_suite_shared import styles
from audio_suite_shared.plugin_system import get_plugins
from audio_suite_shared.tool_plugin import enrich_sections, get_registry
from audio_suite_shared.ui_common import GuideLink

from ..state.app_state import AppState
from .group_caption import GroupCaption

_log = logging.getLogger(__name__)

#: The ENRICH cards that own an *Include subfolders* switch, in tab order.
#: Album Art Sync treats the chosen folder as one album and has none; a utility
#: card's scope is not the ENRICH batch's to change.  `test_enrich_tab.py`
#: derives this map from the card sources, so a new scope row cannot be missed.
RECURSIVE_CARD_VARS: tuple[str, ...] = (
    "scrubber_recursive",
    "fingerprinter_recursive",
    "rg_recursive",
    "album_genre_recursive",
    "art_sync_recursive",
    "genre_sync_recursive",
    "bpm_recursive",
    "tempo_recursive",
    "key_recursive",
    "mood_recursive",
    "lyrics_recursive",
)


def _toggle_recursive_cards(state: AppState, value: bool) -> None:
    """Set every ENRICH card's *Include subfolders* switch to *value*.

    The global switch is a command, like SELECT ALL: it writes only a card
    variable whose value differs, so a repeat click cannot re-trigger dependent
    state, and the cards remain the run's source of truth.

    Args:
        state: The Master Driver state holding the card variables.
        value: The value the global switch now shows.
    """
    for attr in RECURSIVE_CARD_VARS:
        var = cast(tk.BooleanVar, getattr(state, attr))
        if var.get() != value:
            var.set(value)


def build(parent: tk.Frame, state: AppState, on_run: "Callable[[], None]") -> tk.Button:
    """
    Build the Enrich tab content into parent.
    Returns the LAUNCH button so app.py can disable/enable it.
    """
    # ── Global scan scope ────────────────────────────────────────────────────
    # One switch above the cards, so a library sweep does not need ten ticks.
    # It mirrors SELECT ALL: the command writes every card's own variable, and
    # the cards stay what the arg builders read.
    scope_bar = tk.Frame(parent, bg=styles.BG_APP)
    scope_bar.pack(side="top", fill="x", padx=20, pady=(6, 0))
    tk.Checkbutton(
        scope_bar,
        text="Include subfolders",
        variable=state.enrich_recursive,
        command=lambda: _toggle_recursive_cards(state, state.enrich_recursive.get()),
        font=styles.FONT_BODY_B,
        bg=styles.BG_APP,
        fg=styles.FG_MAIN,
        activeforeground=styles.FG_MAIN,
        activebackground=styles.BG_APP,
        selectcolor=styles.BG_APP,
    ).pack(side=tk.LEFT)
    tk.Label(
        scope_bar,
        text="applies to every card below",
        font=styles.FONT_CAPTION,
        bg=styles.BG_APP,
        fg=styles.FG_SUB,
    ).pack(side=tk.LEFT, padx=(10, 0))
    GuideLink(
        scope_bar,
        "master_driver.enrich.include_subfolders",
        text="Guide: Include Subfolders",
        bg=styles.BG_APP,
    ).pack(side=tk.LEFT, padx=(16, 0))

    canvas = tk.Canvas(parent, bg=styles.BG_APP, highlightthickness=0)
    scrollbar = tk.Scrollbar(parent, orient="vertical", command=canvas.yview)
    scroll_frame = tk.Frame(canvas, bg=styles.BG_APP)

    scroll_frame.bind(
        "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )
    window_id = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True, padx=(20, 0), pady=10)
    scrollbar.pack(side="right", fill="y", padx=(0, 5))

    # Stretch scroll_frame to fill the full canvas width
    canvas.bind("<Configure>", lambda e: canvas.itemconfig(window_id, width=e.width))

    # Build the cards group by group, in registry order inside each group.  A
    # CLI-only plugin has no launcher for the driver to open, so it gets no
    # card; a group whose every card failed to build loses its caption too,
    # rather than leaving a heading over nothing.
    registry = get_registry()
    for heading, manifests in enrich_sections(registry.driver_by_category("enrich")):
        caption = GroupCaption(scroll_frame, heading)
        caption.pack(fill="x", padx=2, pady=(12, 2))
        built = sum(
            _build_card(manifest.id, scroll_frame, state) for manifest in manifests
        )
        if not built:
            caption.destroy()

    # ── Launch button ─────────────────────────────────────────────────────────
    btn_frame = tk.Frame(scroll_frame, bg=styles.BG_APP)
    btn_frame.pack(fill="x", pady=20, padx=2)
    run_btn = tk.Button(
        btn_frame,
        text="LAUNCH ENRICH PROCESS",
        font=styles.FONT_TITLE,
        bg=styles.get_main(),
        fg="white",
        height=2,
        command=on_run,
    )
    run_btn.pack(fill="x", expand=True)

    canvas.bind(
        "<MouseWheel>",
        lambda e: canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"),
    )

    return run_btn


def _build_card(tool_id: str, parent: tk.Frame, state: AppState) -> bool:
    """Build the card for *tool_id*, plugin-aware.

    Convention: card modules live at
    ``master_driver.ui.cards.{tool_id}_card`` and expose a ``build(parent,
    state)`` function.  A plugin tool instead supplies ``[tool.ui].entry`` in
    its manifest, and falls back to the generic plugin card when it ships none.

    Args:
        tool_id: The manifest id of the card to build.
        parent: The frame the card is built into.
        state: The Master Driver state holding the module toggles.

    Returns:
        True when a card was built, False when the tool has none to show (a
        first-party id with no card module).  The caller uses it to drop a
        group caption that would otherwise introduce nothing.
    """
    try:
        mod = importlib.import_module(f"master_driver.ui.cards.{tool_id}_card")
        mod.build(parent, state)
        return True
    except (ImportError, AttributeError) as exc:
        manifest = get_registry().get(tool_id)
        if manifest is None or not manifest.plugin:
            _log.warning("No card UI for tool %r: %s", tool_id, exc)
            return False
    if manifest.ui_entry:
        try:
            get_plugins().resolve(manifest.ui_entry)(parent, state)
            return True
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
    return True
