"""ui/plugins_panel.py — the Refinery's plugin chain card (F-M1 order #3).

The card is the chain's only editor: the list is the render order, each row's
bypass switch is the slot's own, and the Parameters… dialog pins a plugin's
parameter values by name.  Per F-M1 D-2 there is no bespoke editor per plugin —
the dialog lists whatever the scan or the slot already knows, which is the
generic surface the plan asked for.

It is a **collapsible card**, built from the same chrome as every other stage
panel (a bordered header with a Settings expander): closed it adds exactly one
row to a tab that already fits the screen, and the chain editor appears only
when asked for.  A chain has no boolean on/off field — it is on when it holds a
slot — so the header carries the chain summary where the other cards carry
their enable checkbox.

*Safe mode* bypasses every slot for the render in one action, and remembers the
switches it changed: turning it off restores exactly those.  It is the card's
answer to "this run must not touch a plugin I do not trust yet".  The memory is
keyed to each slot's bundle and reconciled whenever the card redraws, so a
settings file or preset that rewrites the chain mid-session neither loses the
record nor smuggles an unbypassed plugin past Safe mode.

The chain itself is stored on ``StageConfig.plugins``, so it round-trips through
the settings file with the rest of the pipeline.

Changed in 3.0.0: new module — the plugin chain card and its parameter dialog
(F-M1 order-of-work #3).
Changed in 3.0.0: the panel is a collapsed card like the other stage panels, so
it does not push the tab's launch button off a laptop screen.
Changed in 3.0.0: Safe mode remembers its switches by bundle, not by row, and
re-applies them when a reload replaces the chain.
Changed in 3.5.1: the worker-isolation caption and the empty parameter message
become Guide links to the Audio Refinery guide (PLAN_2026-12-16,
Phase 3).
Changed in 3.7.0: Safe mode moves above the chain list because it bypasses the
whole list (D43).
"""

from __future__ import annotations

import logging
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any, Callable

from audio_refinery.core.models import StageConfig
from audio_refinery.core.plugins import parameter_rows
from audio_suite_shared import styles
from audio_suite_shared.plugin_host.chain import PluginChain, PluginSlot
from audio_suite_shared.ui_common import GuideLink

logger = logging.getLogger(__name__)

#: What the Add… dialog shows.
BUNDLE_FILETYPES: tuple[tuple[str, str], ...] = (
    ("VST3 / AU bundles", "*.vst3 *.component"),
    ("All files", "*.*"),
)

_COLLAPSED = "▶  Settings"
_EXPANDED = "▼  Settings"


def _chain(config: StageConfig) -> PluginChain:
    """Return the config's chain, empty when it has none."""
    return config.plugins if config.plugins is not None else PluginChain(())


def _store(config: StageConfig, slots: list[PluginSlot]) -> None:
    """Store *slots* as the config's chain, or clear it when empty."""
    config.plugins = PluginChain(tuple(slots)) if slots else None


def _row_text(index: int, slot: PluginSlot) -> str:
    """Return one list row's label."""
    state = "bypassed" if slot.bypass else "active"
    return f"{index + 1}. {slot.plugin_name}  [{state}]"


def _slot_keys(slots: list[PluginSlot]) -> list[tuple[str, int]]:
    """Return each slot's identity: its bundle path and its place among twins.

    A row number cannot identify a switch across an edit: reordering, removing
    or reloading the chain moves every row after the change.  The bundle path
    does survive those, and the ordinal keeps a chain that holds the same bundle
    twice from reading the second copy as the first.
    """
    seen: dict[str, int] = {}
    keys: list[tuple[str, int]] = []
    for slot in slots:
        ordinal = seen.get(slot.plugin_path, 0)
        seen[slot.plugin_path] = ordinal + 1
        keys.append((slot.plugin_path, ordinal))
    return keys


class _ChainCard:
    """The Plugins card's widgets and its edit actions."""

    def __init__(
        self,
        parent: tk.Frame,
        config: StageConfig,
        *,
        chooser: Callable[..., str],
        scanner: Callable[..., Any] | None,
    ) -> None:
        self.config = config
        self.chooser = chooser
        self.scanner = scanner
        self.expanded = False
        self.pre_safe: dict[tuple[str, int], bool] = {}
        self.scan_result: Any | None = None

        self.outer = tk.Frame(
            parent,
            bg=styles.BG_LIGHT,
            highlightbackground=styles.FG_SUB,
            highlightthickness=1,
        )
        self.outer.pack(fill="x", pady=4, padx=2)
        self.expand_var = tk.StringVar(value=_COLLAPSED)
        self.summary_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="")
        self.safe_var = tk.BooleanVar(master=self.outer, value=False)

        self._build_header()
        self.body = tk.Frame(self.outer, bg=styles.BG_WHITE, padx=12, pady=8)
        self._build_body()
        self.refresh()

    # ── Construction ─────────────────────────────────────────────────────────

    def _build_header(self) -> None:
        """Add the title row, the chain summary and the Settings expander."""
        header = tk.Frame(self.outer, bg=styles.BG_LIGHT)
        header.pack(fill="x", padx=8, pady=4)
        tk.Label(
            header,
            text="Plugins (VST3 / AU)",
            font=styles.FONT_BODY,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
        ).pack(side=tk.LEFT)
        tk.Label(
            header,
            textvariable=self.summary_var,
            font=styles.FONT_CAPTION,
            bg=styles.BG_LIGHT,
            fg=styles.FG_SUB,
        ).pack(side=tk.LEFT, padx=(10, 0))
        tk.Button(
            header,
            textvariable=self.expand_var,
            font=styles.FONT_CAPTION,
            bg=styles.BG_LIGHT,
            fg=styles.FG_SUB,
            relief=tk.FLAT,
            cursor="hand2",
            command=self.toggle,
        ).pack(side=tk.RIGHT)

    def _build_body(self) -> None:
        """Add Safe mode, the chain list, its buttons, status line and footer."""
        # Changed in 3.7.0: Safe mode bypasses every slot, so it sits above the
        # list it governs (D43).
        safe_row = tk.Frame(self.body, bg=styles.BG_WHITE)
        safe_row.pack(fill="x", pady=(0, 4))
        tk.Checkbutton(
            safe_row,
            text="Safe mode",
            variable=self.safe_var,
            command=self._on_safe_toggle,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
        ).pack(side=tk.LEFT)
        list_row = tk.Frame(self.body, bg=styles.BG_WHITE)
        list_row.pack(fill="x")
        self.listbox = tk.Listbox(list_row, height=4, exportselection=False)
        self.listbox.pack(side=tk.LEFT, fill="x", expand=True)
        buttons = tk.Frame(list_row, bg=styles.BG_WHITE)
        buttons.pack(side=tk.LEFT, padx=(6, 0), fill="y")
        for text, command in (
            ("Add…", self.add),
            ("Remove", self.remove),
            ("Up", self.move_up),
            ("Down", self.move_down),
            ("Bypass", self.toggle_bypass),
            ("Parameters…", self.parameters),
        ):
            tk.Button(buttons, text=text, command=command).pack(fill="x")
        tk.Label(
            self.body,
            textvariable=self.status_var,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(4, 0))
        self._build_footer()

    def _build_footer(self) -> None:
        """Add the scan button and the guide link."""
        footer = tk.Frame(self.body, bg=styles.BG_WHITE)
        footer.pack(fill="x", pady=(4, 0))
        tk.Button(footer, text="Scan plugins…", command=self.scan).pack(side=tk.LEFT)
        GuideLink(
            footer,
            "audio_refinery.plugins.worker",
            text="Guide: Plugins",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))

    # ── State ────────────────────────────────────────────────────────────────

    def toggle(self) -> None:
        """Open or close the body, swapping the expander's arrow."""
        if self.expanded:
            self.body.pack_forget()
            self.expand_var.set(_COLLAPSED)
        else:
            self.body.pack(fill="x", padx=4, pady=(0, 4))
            self.expand_var.set(_EXPANDED)
        self.expanded = not self.expanded

    def refresh(self, keep: int | None = None) -> None:
        """Redraw the list, the status line and the header summary."""
        self._reconcile_safe_mode()
        chain = _chain(self.config)
        self.listbox.delete(0, tk.END)
        for index, slot in enumerate(chain.slots):
            self.listbox.insert(tk.END, _row_text(index, slot))
        if keep is not None and 0 <= keep < len(chain.slots):
            self.listbox.selection_set(keep)
            self.listbox.activate(keep)
        count = len(chain)
        self.summary_var.set(
            f"{count} plugin{'s' if count != 1 else ''}" if count else "no plugins"
        )
        self.status_var.set(
            chain.describe() if count else "No plugins - the stage is off"
        )

    def _selected(self) -> int | None:
        selection = self.listbox.curselection()
        return int(selection[0]) if selection else None

    def _reconcile_safe_mode(self) -> None:
        """Carry Safe mode's record across a chain that was replaced.

        Every route that can change ``config.plugins`` ends in a redraw - a
        settings file or preset load, the Add/Remove buttons, or the user's own
        switch - so this is the one place the record can be kept honest.  A
        slot the record has never seen (the chain a reload just wrote) has its
        own switch remembered before Safe mode bypasses it; a slot that is gone
        drops out; and an already-bypassed slot stays remembered only if it was
        remembered before.
        """
        if not self.safe_var.get():
            return
        chain = _chain(self.config)
        remembered: dict[tuple[str, int], bool] = {}
        for key, slot in zip(_slot_keys(list(chain.slots)), chain.slots):
            if key in self.pre_safe:
                remembered[key] = self.pre_safe[key]
            elif not slot.bypass:
                remembered[key] = False
        self.pre_safe = remembered
        if any(not slot.bypass for slot in chain.slots):
            self._mutate(lambda slots: [replace(slot, bypass=True) for slot in slots])

    def _mutate(self, callback: Callable[[list[PluginSlot]], list[PluginSlot]]) -> None:
        slots = list(_chain(self.config).slots)
        _store(self.config, callback(slots))

    # ── Actions ──────────────────────────────────────────────────────────────

    def add(self) -> None:
        """Choose a bundle and append it to the chain."""
        chosen = self.chooser(
            title="Add a plugin bundle", filetypes=list(BUNDLE_FILETYPES)
        )
        if not chosen:
            return
        self._mutate(lambda slots: slots + [PluginSlot(str(Path(chosen)))])
        self.refresh(len(_chain(self.config).slots) - 1)

    def remove(self) -> None:
        """Remove the selected slot."""
        index = self._selected()
        if index is None:
            self.status_var.set("Select a plugin to remove.")
            return
        self._mutate(lambda slots: slots[:index] + slots[index + 1 :])
        self.refresh()

    def move(self, offset: int) -> None:
        """Move the selected slot by *offset* places."""
        index = self._selected()
        if index is None:
            self.status_var.set("Select a plugin to move.")
            return
        target = index + offset
        if not 0 <= target < len(_chain(self.config)):
            return

        def swap(slots: list[PluginSlot]) -> list[PluginSlot]:
            slots[index], slots[target] = slots[target], slots[index]
            return slots

        self._mutate(swap)
        self.refresh(target)

    def move_up(self) -> None:
        """Move the selected slot one place earlier."""
        self.move(-1)

    def move_down(self) -> None:
        """Move the selected slot one place later."""
        self.move(1)

    def toggle_bypass(self) -> None:
        """Flip the selected slot's bypass switch."""
        index = self._selected()
        if index is None:
            self.status_var.set("Select a plugin to bypass.")
            return
        if self.safe_var.get():
            self.status_var.set(
                "Safe mode bypasses every plugin - turn it off to change a switch."
            )
            return
        slot = _chain(self.config).slots[index]

        def flip(slots: list[PluginSlot]) -> list[PluginSlot]:
            slots[index] = replace(slots[index], bypass=not slot.bypass)
            return slots

        self._mutate(flip)
        self.refresh(index)

    def parameters(self) -> None:
        """Open the generic parameter dialog for the selected slot."""
        index = self._selected()
        if index is None:
            self.status_var.set("Select a plugin to edit its parameters.")
            return
        slot = _chain(self.config).slots[index]
        record = (
            self.scan_result.record_for(slot.plugin_path)
            if self.scan_result is not None
            else None
        )
        _open_parameters(
            self.body, self.config, index, slot, record, on_apply=self.refresh
        )

    def scan(self) -> None:
        """Scan the standard plugin folders and remember what was read."""
        if self.scanner is None:
            from audio_suite_shared.plugin_host.scan import scan as host_scan

            self.scanner = host_scan
        try:
            result = self.scanner()
        except Exception as exc:  # noqa: BLE001 - a scan is a UI action, not a run
            logger.warning("Plugin scan failed: %s", exc, exc_info=True)
            self.status_var.set(f"Scan failed: {exc}")
            return
        self.scan_result = result
        self.status_var.set(
            f"Found {len(result.records)} plugin(s); Parameters… lists the ones "
            "the scan read."
        )

    def _on_safe_toggle(self) -> None:
        self.set_safe_mode(bool(self.safe_var.get()))

    def set_safe_mode(self, on: bool) -> None:
        """Bypass every slot, or restore the switches Safe mode changed."""
        chain = _chain(self.config)
        if on:
            self.pre_safe = {
                key: slot.bypass
                for key, slot in zip(_slot_keys(list(chain.slots)), chain.slots)
                if not slot.bypass
            }
            self._mutate(lambda slots: [replace(slot, bypass=True) for slot in slots])
        else:
            remembered = self.pre_safe
            self.pre_safe = {}

            def restore(slots: list[PluginSlot]) -> list[PluginSlot]:
                for index, key in enumerate(_slot_keys(slots)):
                    if key in remembered:
                        slots[index] = replace(slots[index], bypass=remembered[key])
                return slots

            self._mutate(restore)
        self.safe_var.set(on)
        self.refresh()

    def widgets(self) -> dict[str, Any]:
        """Return the card's widgets and actions for embedding and tests."""
        return {
            "frame": self.outer,
            "body": self.body,
            "listbox": self.listbox,
            "status": self.status_var,
            "summary": self.summary_var,
            "refresh": self.refresh,
            "toggle": self.toggle,
            "set_safe_mode": self.set_safe_mode,
            "add": self.add,
            "remove": self.remove,
            "move_up": self.move_up,
            "move_down": self.move_down,
            "toggle_bypass": self.toggle_bypass,
            "parameters": self.parameters,
            "scan": self.scan,
        }


def build(
    parent: tk.Frame,
    config: StageConfig,
    *,
    askopenfilename: Callable[..., str] | None = None,
    scan_fn: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Build the plugin chain card.

    Parameters
    ----------
    parent : tk.Frame
        The stages frame the other stage panels live in.
    config : StageConfig
        The run's configuration; the card edits ``config.plugins`` in place.
    askopenfilename : Callable[..., str] | None
        The bundle chooser.  ``None`` uses ``filedialog``; a test injects one.
    scan_fn : Callable[..., Any] | None
        The scan.  ``None`` uses the plugin host's; a test injects one.

    Returns
    -------
    dict[str, Any]
        The card's widgets and actions, as :meth:`_ChainCard.widgets` names
        them.  The body starts collapsed: the tab keeps its previous height
        until Settings is opened.
    """
    card = _ChainCard(
        parent,
        config,
        chooser=(
            askopenfilename
            if askopenfilename is not None
            else filedialog.askopenfilename
        ),
        scanner=scan_fn,
    )
    return card.widgets()


def _open_parameters(
    parent: tk.Misc,
    config: StageConfig,
    index: int,
    slot: PluginSlot,
    record: Any | None,
    *,
    on_apply: Callable[[], None],
) -> None:
    """Open the generic parameter dialog for one slot.

    The rows are the slot's own overrides first, then whatever parameters the
    last scan reported; a plugin the scan never read still shows its overrides,
    which is what makes the dialog usable without a metadata read (F-M1 D-5).
    """
    window = tk.Toplevel(parent)
    window.title(f"{slot.plugin_name} — parameters")
    window.transient(parent.winfo_toplevel())

    rows = parameter_rows(slot, record)
    entries: dict[str, tk.StringVar] = {}
    frame = tk.Frame(window, padx=12, pady=10)
    frame.pack(fill="both", expand=True)
    if not rows:
        empty_row = tk.Frame(frame)
        empty_row.pack(anchor="w")
        tk.Label(
            empty_row,
            text="No parameters known for this plugin yet.",
        ).pack(side=tk.LEFT)
        GuideLink(
            empty_row,
            "audio_refinery.plugins.parameters",
            text="Guide: Plugin parameters",
        ).pack(side=tk.LEFT, padx=(8, 0))
    for name, value in rows:
        row = tk.Frame(frame)
        row.pack(fill="x", pady=2)
        tk.Label(row, text=name, width=24, anchor="w").pack(side=tk.LEFT)
        var = tk.StringVar(value=f"{value:g}")
        entries[name] = var
        ttk.Entry(row, textvariable=var, width=12).pack(side=tk.LEFT)

    def _apply() -> None:
        overrides: dict[str, float] = {}
        for name, var in entries.items():
            try:
                overrides[name] = float(var.get())
            except ValueError:
                messagebox.showerror(
                    "Parameters", f"{name} must be a number.", parent=window
                )
                return
        chain = _chain(config)
        if index >= len(chain):
            window.destroy()
            return
        slots = list(chain.slots)
        slots[index] = replace(slots[index], parameter_overrides=overrides)
        _store(config, slots)
        window.destroy()
        on_apply()

    def _clear() -> None:
        chain = _chain(config)
        if index < len(chain):
            slots = list(chain.slots)
            slots[index] = replace(slots[index], parameter_overrides={})
            _store(config, slots)
        window.destroy()
        on_apply()

    actions = tk.Frame(frame)
    actions.pack(fill="x", pady=(8, 0))
    tk.Button(actions, text="Apply", command=_apply).pack(side=tk.RIGHT)
    tk.Button(actions, text="Clear overrides", command=_clear).pack(
        side=tk.RIGHT, padx=6
    )
    tk.Button(actions, text="Cancel", command=window.destroy).pack(side=tk.RIGHT)


__all__ = ["BUNDLE_FILETYPES", "build"]
