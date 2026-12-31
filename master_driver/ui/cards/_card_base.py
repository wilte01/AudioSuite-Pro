# Changed in 3.5.1: build_card_shell can start expanded for the UNDO tab.
"""
_card_base.py — Shared declarative implementation for the simple tool cards.

A "simple card" is the near-verbatim shell the Master Driver renders for a
tool-toggle module: a highlight-bordered outer frame, a header with the
toggle Checkbutton and the title, a collapsible body, and the
``▶/▼  Settings`` expand button. The body content is described as data
(:class:`SimpleCardSpec`) instead of hand-built widget code, so the card
files are specs over one ``build_simple_card()`` implementation
(iteration-7 B2, audit A3 family 2).

Cards whose body content does not fit the declarative row types use
:func:`build_card_shell`, which renders the shared outer/header/expand
shell and delegates the body to a caller-supplied builder callback.

Changed in 2.0.0: both shells report their body's open/closed state to an
optional ``on_card_expand`` hook on the frame they are built into, so the
Utilities tab can give the open card the full two-column width; and
``build_card_shell`` can render without a module checkbox, which is what the
Undo Tag Edits card needs (PLAN_feature_expansion.md D119).
Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).
Changed in 3.2.0: ``CardCheckRow`` renders a plain switch bound to one state
variable, which the Mood Analyzer card's sub-folder toggle is the first to use
(REC-2).
Changed in 3.3.0: one shared control set for every card body - ``add_scope_row``
puts *Include subfolders* at the top, ``add_slider_row`` / ``add_slider_pair``
render a numeric setting as a slider bound straight to its state variable,
``add_choice_slider_row`` / ``add_discrete_slider_row`` turn a numeric
drop-down into a slider over the values it offered, and ``add_folder_row`` /
``add_file_row`` share one row builder that adds the Browse button to an
output folder or file field.  The
declarative spec gains ``CardSliderRow``, ``CardCheckSliderRow`` and
``CardChoiceSliderRow`` so a simple card uses the same implementation.  Every
slider shows the value it holds above the track and the range it accepts to the
right of it, and
``add_check_slider_row`` builds the switch-plus-slider row the parallel tools
share.  A two-ended slider shows one range at the row's right, and either end
may carry its own limit when the tool's validator differs at the two ends.
Every card slider draws its track at the one ``_SLIDER_LENGTH`` width, so the
ReplayGain card's LUFS row lines up with the rest instead of taking the shared
row's wider default.
Changed in 3.4.0: ``add_folder_row`` returns the entry and its Browse button, so
a card can grey the field for a choice that does not use the folder (the
Duplicate Finder card's Quarantine row) without rebuilding the shared row, and
takes a ``pady`` so a card can space its fields evenly.
Changed in 3.4.0: ``add_wrapping_caption`` wraps a card's caption at the card's
own width instead of a fixed number, because a card is half the window wide in
the grid and both columns wide when its Settings are open; a fixed
``wraplength`` looked right in one of those layouts and wrapped early in the
other.
Changed in 3.4.0: ``add_folder_row`` also returns its caption label, so the
Duplicate Finder card does not search the row's children for it, and the shared
``add_required_caption`` marks a required field with the same self-wrapping
caption as the rest of the card.  A card cell that carries a step number and
readiness mark renders them in its header.
Changed in 3.5.1: ``CardGuideLink`` renders the shared GuideLink in a simple
card body so a moved card caption keeps its route to the guide section
(Phase 2 of PLAN_2026-12-16_ui_explanations_to_guides.md). Phase 6 removes the
per-card run-order note hook because the Master Driver guide holds the table.
Changed in 4.1.0: ``add_spec_choice_row`` and ``add_spec_slider_row`` render a
shared parameter specification with the same label text, colon rule, choice
order and bounds as the standalone window (parameter consistency P0-3).
``add_spec_choice_slider_row`` renders a shared ``choice_slider`` specification
so a card slider shows the window's labels while storing the ids behind them
(W2-4). ``add_scope_row`` takes an optional label so a card can take the
scope wording from its tool's shared parameter spec (W3-6).
"""

from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from tkinter import filedialog, ttk
from typing import TYPE_CHECKING, Any

from audio_suite_shared import styles
from audio_suite_shared.parameter_spec import ParameterSpec
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_rows import (
    choice_slider_row,
    discrete_slider_row,
    folder_entry_row,
    level_label,
    ordered_pair_command,
    slider_block,
    spec_bound_choice_row,
    spec_choice_slider_row,
)

if TYPE_CHECKING:
    from ...state.app_state import AppState

_COLLAPSE_LABEL = "\u25b6  Settings"
_EXPAND_LABEL = "\u25bc  Settings"

#: Attribute a host frame exposes to learn that a card's body opened or closed.
_EXPAND_HOOK_ATTR = "on_card_expand"

#: Attributes the Utilities cell exposes for the grid's step order and state.
_CARD_STEP_ATTR = "card_step"
_CARD_READY_ATTR = "card_ready"
_CARD_WATCHERS_ATTR = "card_watchers"

#: The one label every card's scan-scope switch carries.
SCOPE_TEXT = "Include subfolders"

#: The one track width every card slider uses.  A card in the Utilities grid is
#: roughly half the window wide, so the track stays short enough to fit beside
#: the label and still show its own value.
_SLIDER_LENGTH = 150


def _expansion_hook(parent: tk.Misc) -> "Callable[[bool], None] | None":
    """Return the host frame's expansion hook, or ``None`` when it has none.

    The Utilities tab lays its cards out in a two-column grid and gives the
    card whose Settings are open the full width, so it has to reflow when a
    body opens or closes.  The hook lives on the frame the card is built into
    rather than in a parameter, so all thirty card files keep the same
    ``build(parent, state)`` signature they are discovered by.

    Args:
        parent: The frame the card was told to build into.

    Returns:
        A callable taking the new open state, or ``None`` for a plain frame
        (the card then behaves exactly as before).
    """
    hook = getattr(parent, _EXPAND_HOOK_ATTR, None)
    return hook if callable(hook) else None


def _add_header_status(header: tk.Frame, parent: tk.Misc) -> None:
    """Pack the cell's step number and readiness mark into *header*.

    A card built outside the Utilities tab (a test's plain frame) has no step
    or readiness hook, so nothing is added there.
    """
    step = getattr(parent, _CARD_STEP_ATTR, None)
    if step is None:
        return
    tk.Label(
        header,
        text=f"{step}.",
        font=styles.FONT_CAPTION,
        bg=styles.BG_LIGHT,
        fg=styles.FG_SUB,
    ).pack(side=tk.LEFT, padx=(2, 4))
    ready_fn = getattr(parent, _CARD_READY_ATTR, None)
    if not callable(ready_fn):
        return
    mark = tk.Label(
        header,
        text="",
        font=styles.FONT_CAPTION_B,
        bg=styles.BG_LIGHT,
        fg=styles.FG_SUB,
    )
    mark.pack(side=tk.LEFT, padx=(4, 0))

    def _refresh() -> None:
        """Show whether the card's current settings can run."""
        ready = bool(ready_fn())
        mark.config(
            text="Ready" if ready else "Blocked",
            fg=styles.FG_SUB if ready else styles.COLOR_ERROR,
        )

    _refresh()
    watchers = getattr(parent, _CARD_WATCHERS_ATTR, None)
    if isinstance(watchers, list):
        watchers.append(_refresh)


# ── Body-row spec records ─────────────────────────────────────────────────────
#
# Each record declarative one widget row inside a card's collapsible body.


@dataclass(frozen=True)
class CardCaption:
    """A standalone caption label (sub-grey or amber note)."""

    text: str
    amber: bool = False
    wraplength: int | None = None
    pady: tuple[int, int] = (0, 0)


@dataclass(frozen=True)
class CardGuideLink:
    """A compact Guide link row that opens a registered guide section."""

    target_key: str
    text: str = "Guide"
    pady: tuple[int, int] = (0, 0)


@dataclass(frozen=True)
class CardEntryRow:
    """A labelled ``Entry`` bound to one state StringVar/IntVar."""

    label: str
    var_attr: str
    entry_width: int = 8
    label_width: int | None = None
    entry_padx: int | tuple[int, int] = 6
    row_pady: int | tuple[int, int] = 1


@dataclass(frozen=True)
class CardComboRow:
    """A labelled read-only ``Combobox`` bound to one state StringVar."""

    label: str
    var_attr: str
    values: tuple[str, ...]
    combo_width: int = 12
    label_width: int | None = None
    combo_padx: int | tuple[int, int] = 6
    row_pady: int | tuple[int, int] = (6, 1)


@dataclass(frozen=True)
class CardCheckEntryRow:
    """The Parallel Processing / Workers row: one Checkbutton + Entry."""

    check_text: str = "Parallel Processing"
    check_attr: str = ""
    label: str = "Workers:"
    var_attr: str = ""
    entry_width: int = 4
    row_pady: int | tuple[int, int] = 4


@dataclass(frozen=True)
class CardCheckRow:
    """A plain Checkbutton bound to one state BooleanVar."""

    text: str
    var_attr: str
    row_pady: int | tuple[int, int] = 2


@dataclass(frozen=True)
class CardSliderRow:
    """A labelled horizontal ``Scale`` bound to one numeric state variable.

    The scale is bound straight to the state StringVar, so its value and the
    variable cannot disagree, and the value it writes is already the string
    the tool's argument builder emits.
    """

    label: str
    var_attr: str
    from_: float
    to: float
    resolution: float = 1
    label_width: int | None = None
    length: int = _SLIDER_LENGTH
    row_pady: int | tuple[int, int] = 1


@dataclass(frozen=True)
class CardCheckSliderRow:
    """The Parallel Processing row: one Checkbutton + a workers slider."""

    check_text: str = "Parallel Processing"
    check_attr: str = ""
    label: str = "Workers:"
    var_attr: str = ""
    from_: float = 1
    to: float = 8
    resolution: float = 1
    length: int = _SLIDER_LENGTH
    row_pady: int | tuple[int, int] = 4


@dataclass(frozen=True)
class CardChoiceSliderRow:
    """A numeric drop-down, rendered as a slider over the same values.

    The scale moves over choice indices and the variable keeps receiving one of
    the original strings, so every reader of the variable is unchanged and the
    setting can still hold only a value the tool accepts.
    """

    label: str
    var_attr: str
    choices: tuple[str, ...]
    range_text: str = ""
    label_width: int = 26
    length: int = _SLIDER_LENGTH


@dataclass(frozen=True)
class SimpleCardSpec:
    """Declarative state for one simple tool card.

    Attributes:
        toggle: Either ``"module_toggles:<key>"`` — the Master Driver's
            canonical per-module BooleanVar — or a plain attribute name on
            the state object (e.g. ``asx_extractor_toggle``).
        title:  Text of the header title Label.
        scope_attr: Name of the ``BooleanVar`` behind the body's leading
            *Include subfolders* switch, or ``""`` for a card that does not
            scan a folder.  It is rendered before *description*, so the scope
            choice is the body's first line on every card that has one.
        description: Optional first-body caption paragraph.
        description_justify: ``tk.LEFT`` when the caption must word-wrap
            multi-line, None for the plain one-line look.
        description_wraplength: Only used when *description* is set.
        rows:   The remaining body rows, in pack order.
    """

    toggle: str
    title: str
    scope_attr: str = ""
    description: str | None = None
    description_wraplength: int = 480
    rows: tuple[
        CardCaption
        | CardGuideLink
        | CardEntryRow
        | CardComboRow
        | CardCheckRow
        | CardCheckEntryRow
        | CardSliderRow
        | CardCheckSliderRow
        | CardChoiceSliderRow,
        ...,
    ] = ()


def _state_var(state: "AppState", spec_attr: str) -> tk.Variable:
    """Resolve a spec attribute reference to the state variable it names."""
    if spec_attr.startswith("module_toggles:"):
        var = state.module_toggles[spec_attr.removeprefix("module_toggles:")]
    else:
        var = getattr(state, spec_attr)
    var_typed: tk.Variable = var  # bind past the AppState Any for mypy strict
    return var_typed


def build_simple_card(
    parent: tk.Frame, state: "AppState", spec: SimpleCardSpec
) -> None:
    """Render one :class:`SimpleCardSpec` into *parent*.

    The single implementation of the collapsible outer/header shell and the
    row-level body builders shared by the simple cards; each card file
    delegates its ``build(parent, state)`` to this function.

    Args:
        parent: Parent frame for the card's outer frame.
        state:  Master Driver AppState carrying the real Tk variables.
        spec:   The card's data description.
    """
    outer = tk.Frame(
        parent,
        bg=styles.BG_LIGHT,
        highlightbackground=styles.FG_SUB,
        highlightthickness=1,
    )
    outer.pack(fill="x", pady=4, padx=2)

    header = tk.Frame(outer, bg=styles.BG_LIGHT)
    header.pack(fill="x", padx=8, pady=4)

    tk.Checkbutton(
        header,
        variable=_state_var(state, spec.toggle),
        bg=styles.BG_LIGHT,
        fg=styles.FG_MAIN,
        activebackground=styles.BG_LIGHT,
        activeforeground=styles.FG_MAIN,
        selectcolor=styles.BG_LIGHT,
        disabledforeground=styles.FG_SUB,
    ).pack(side=tk.LEFT)

    _add_header_status(header, parent)

    tk.Label(
        header,
        text=spec.title,
        font=styles.FONT_BODY,
        bg=styles.BG_LIGHT,
        fg=styles.FG_MAIN,
    ).pack(side=tk.LEFT, expand=True, fill="x")

    expand_var = tk.StringVar(value=_COLLAPSE_LABEL)
    expanded = [False]
    body = tk.Frame(outer, bg=styles.BG_WHITE, padx=12, pady=8)

    if spec.scope_attr:
        add_scope_row(body, state, spec.scope_attr)

    if spec.description is not None:
        tk.Label(
            body,
            text=spec.description,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            wraplength=spec.description_wraplength,
            justify=tk.LEFT,
        ).pack(anchor="w")

    for row in spec.rows:
        if isinstance(row, CardCaption):
            caption_kwargs: dict[str, Any] = {
                "bg": styles.BG_WHITE,
                "fg": styles.AMBER if row.amber else styles.FG_SUB,
                "font": styles.FONT_CAPTION,
                "text": row.text,
            }
            if row.wraplength is not None:
                caption_kwargs["wraplength"] = row.wraplength
            tk.Label(body, **caption_kwargs).pack(anchor="w", pady=row.pady)
        elif isinstance(row, CardGuideLink):
            GuideLink(body, row.target_key, text=row.text, bg=styles.BG_WHITE).pack(
                anchor="w", pady=row.pady
            )
        elif isinstance(row, CardEntryRow):
            entry_frame = tk.Frame(body, bg=styles.BG_WHITE)
            entry_frame.pack(fill="x", pady=row.row_pady)
            if row.label_width is not None:
                _pack_caption_label(
                    entry_frame,
                    row.label,
                    width=row.label_width,
                )
            else:
                _pack_plain_label(entry_frame, row.label)
            tk.Entry(
                entry_frame,
                textvariable=getattr(state, row.var_attr),
                width=row.entry_width,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                insertbackground=styles.FG_MAIN,
            ).pack(side=tk.LEFT, padx=row.entry_padx)
        elif isinstance(row, CardComboRow):
            combo_frame = tk.Frame(body, bg=styles.BG_WHITE)
            combo_frame.pack(fill="x", pady=row.row_pady)
            if row.label_width is not None:
                _pack_caption_label(combo_frame, row.label, width=row.label_width)
            else:
                _pack_plain_label(combo_frame, row.label)
            ttk.Combobox(
                combo_frame,
                textvariable=getattr(state, row.var_attr),
                state="readonly",
                width=row.combo_width,
                font=styles.FONT_BODY,
                values=row.values,
            ).pack(side=tk.LEFT, padx=row.combo_padx)
        elif isinstance(row, CardCheckRow):
            tk.Checkbutton(
                body,
                text=row.text,
                variable=getattr(state, row.var_attr),
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                selectcolor=styles.BG_WHITE,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
            ).pack(anchor="w", pady=row.row_pady)
        elif isinstance(row, CardCheckEntryRow):
            check_frame = tk.Frame(body, bg=styles.BG_WHITE)
            check_frame.pack(fill="x", pady=row.row_pady)
            tk.Checkbutton(
                check_frame,
                text=row.check_text,
                variable=getattr(state, row.check_attr),
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                selectcolor=styles.BG_WHITE,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
            ).pack(side=tk.LEFT)
            tk.Label(
                check_frame,
                text=row.label,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
            ).pack(side=tk.LEFT, padx=(12, 2))
            tk.Entry(
                check_frame,
                textvariable=getattr(state, row.var_attr),
                width=row.entry_width,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
            ).pack(side=tk.LEFT)
        elif isinstance(row, CardSliderRow):
            add_slider_row(
                body,
                state,
                row.label,
                row.var_attr,
                from_=row.from_,
                to=row.to,
                resolution=row.resolution,
                label_width=row.label_width,
                length=row.length,
                pady=row.row_pady,
            )
        elif isinstance(row, CardCheckSliderRow):
            add_check_slider_row(
                body,
                state,
                row.check_text,
                row.check_attr,
                row.label,
                row.var_attr,
                from_=row.from_,
                to=row.to,
                resolution=row.resolution,
                length=row.length,
                pady=row.row_pady,
            )
        elif isinstance(row, CardChoiceSliderRow):
            add_choice_slider_row(
                body,
                state,
                row.label,
                row.var_attr,
                row.choices,
                range_text=row.range_text,
                label_width=row.label_width,
                length=row.length,
            )

    def _toggle() -> None:
        is_open = not expanded[0]
        if is_open:
            body.pack(fill="x", padx=4, pady=(0, 4))
            expand_var.set(_EXPAND_LABEL)
        else:
            body.pack_forget()
            expand_var.set(_COLLAPSE_LABEL)
        expanded[0] = is_open
        hook = _expansion_hook(parent)
        if hook is not None:
            hook(is_open)

    tk.Button(
        header,
        textvariable=expand_var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_LIGHT,
        fg=styles.FG_SUB,
        relief=tk.FLAT,
        cursor="hand2",
        command=_toggle,
    ).pack(side=tk.RIGHT)


# ── Shared body controls ─────────────────────────────────────────────────────


def add_scope_row(
    body: tk.Frame,
    state: "AppState",
    var_attr: str,
    *,
    pady: int | tuple[int, int] = (0, 6),
    text: str = SCOPE_TEXT,
) -> tk.Checkbutton:
    """Pack the card's *Include subfolders* switch as the body's first row.

    Every card that scans a folder offers the same scope choice in the same
    place: the first thing after the header, above any description or
    tool-specific option.  A card calls this before it packs anything else.

    Args:
        body: The card's collapsible body frame.
        state: The Master Driver state holding the card variables.
        var_attr: Name of the ``BooleanVar`` the switch is bound to.
        pady: Pack padding below the row.
        text: Label text; defaults to the shared *Include subfolders*
            wording.

    Returns:
        The Checkbutton, for a test that asserts its position.
    """
    scope = tk.Checkbutton(
        body,
        text=text,
        variable=getattr(state, var_attr),
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        activeforeground=styles.FG_MAIN,
        activebackground=styles.BG_WHITE,
        selectcolor=styles.BG_WHITE,
        disabledforeground=styles.FG_SUB,
        anchor="w",
    )
    scope.pack(fill="x", pady=pady)
    return scope


def _scale_kwargs_for(var: tk.Variable, from_: float, to: float) -> dict[str, Any]:
    """Return the shared ``Scale`` keywords for one resolved variable.

    The scale is bound directly to the variable, so the slider is the value
    rather than a second copy of it.  Tk's own value bubble is off: the row
    prints the value above the track instead, where it cannot cover the thumb.

    Args:
        var: The variable the scale writes.
        from_: Lowest selectable value.
        to: Highest selectable value.

    Returns:
        Keyword arguments accepted by ``tk.Scale``.
    """
    return {
        "from_": from_,
        "to": to,
        "orient": tk.HORIZONTAL,
        "variable": var,
        "showvalue": False,
        "bg": styles.BG_WHITE,
        "fg": styles.FG_MAIN,
        "troughcolor": styles.BG_LIGHT,
        "highlightthickness": 0,
        "font": styles.FONT_CAPTION,
    }


def scale_kwargs(
    state: "AppState", var_attr: str, from_: float, to: float
) -> dict[str, Any]:
    """Return the shared ``Scale`` keyword arguments for one numeric setting.

    Args:
        state: The Master Driver state holding the card variables.
        var_attr: Name of the numeric ``StringVar`` the scale writes.
        from_: Lowest selectable value.
        to: Highest selectable value.

    Returns:
        Keyword arguments accepted by ``tk.Scale``.
    """
    return _scale_kwargs_for(getattr(state, var_attr), from_, to)


def add_slider_row(
    body: tk.Frame,
    state: "AppState",
    label: str,
    var_attr: str,
    *,
    from_: float,
    to: float,
    resolution: float = 1,
    label_width: int | None = 26,
    length: int = _SLIDER_LENGTH,
    pady: int | tuple[int, int] = 1,
) -> tk.Scale:
    """Pack a labelled numeric slider bound to one state variable.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        label: Text of the leading caption.
        var_attr: Name of the numeric ``StringVar`` the scale writes.
        from_: Lowest selectable value.
        to: Highest selectable value.
        resolution: Step between selectable values.
        label_width: Fixed caption width in characters, or ``None`` to size it.
        length: Scale length in pixels.
        pady: Pack padding for the row.

    Returns:
        The Scale, for a test that reads its binding back.
    """
    row = tk.Frame(body, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    label_kwargs: dict[str, Any] = {
        "text": label,
        "font": styles.FONT_CAPTION,
        "bg": styles.BG_WHITE,
        "fg": styles.FG_MAIN,
        "anchor": "w",
    }
    if label_width is not None:
        label_kwargs["width"] = label_width
    tk.Label(row, **label_kwargs).pack(side=tk.LEFT, anchor="n")
    return slider_block(
        row, getattr(state, var_attr), from_, to, resolution, length=length
    )


def add_spec_choice_row(
    body: tk.Frame,
    state: "AppState",
    spec: ParameterSpec,
    var_attr: str,
    *,
    label_width: int = 22,
    combo_width: int = 16,
    pady: int | tuple[int, int] = 1,
) -> ttk.Combobox:
    """Pack a labelled read-only combobox from a shared parameter spec.

    The state variable keeps its stored id; the combobox shows the spec's
    friendly label and writes the id back when the user picks one.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        spec: The parameter description.
        var_attr: Name of the stored-id state variable.
        label_width: Character width reserved for the label column.
        combo_width: Character width of the combobox.
        pady: Pack padding for the row.

    Returns:
        The read-only Combobox.
    """
    stored_var: tk.StringVar = getattr(state, var_attr)
    return spec_bound_choice_row(
        body,
        spec,
        stored_var,
        label_width=label_width,
        combo_width=combo_width,
        pady=pady,
    )


def add_spec_choice_slider_row(
    body: tk.Frame,
    state: "AppState",
    spec: ParameterSpec,
    var_attr: str,
    *,
    range_text: str = "",
    label_width: int = 26,
    length: int = _SLIDER_LENGTH,
) -> tk.Scale:
    """Pack a snapping slider from a shared choice specification.

    The slider shows the specification's labels and writes the stored id
    behind each label into the card's state variable, so the card and the
    standalone window offer the same stops with the same stored values.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        spec: The choice-slider parameter description.
        var_attr: Name of the stored-id state variable.
        range_text: Caption for the span, when the labels do not name it.
        label_width: Character width reserved for the label column.
        length: Track length in pixels.

    Returns:
        The Scale.
    """
    stored_var: tk.StringVar = getattr(state, var_attr)
    return spec_choice_slider_row(
        body,
        spec,
        stored_var,
        range_text=range_text,
        label_width=label_width,
        length=length,
    )


def add_spec_slider_row(
    body: tk.Frame,
    state: "AppState",
    spec: ParameterSpec,
    var_attr: str,
    *,
    label_width: int = 22,
    length: int = _SLIDER_LENGTH,
    pady: int | tuple[int, int] = 1,
) -> tk.Scale:
    """Pack a labelled slider from a shared parameter spec.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        spec: The parameter description; it must hold slider bounds.
        var_attr: Name of the numeric state variable.
        label_width: Character width reserved for the label column.
        length: Track length in pixels.
        pady: Pack padding for the row.

    Returns:
        The Scale.

    Raises:
        ValueError: If *spec* does not declare both bounds.
    """
    if spec.minimum is None or spec.maximum is None:
        raise ValueError(f"{spec.key}: a slider spec needs minimum and maximum")
    step = 1.0 if spec.step is None else float(spec.step)
    return add_slider_row(
        body,
        state,
        spec.label,
        var_attr,
        from_=float(spec.minimum),
        to=float(spec.maximum),
        resolution=step,
        label_width=label_width,
        length=length,
        pady=pady,
    )


def add_choice_slider_row(
    body: tk.Frame,
    state: "AppState",
    label: str,
    var_attr: str,
    choices: tuple[str, ...],
    *,
    range_text: str = "",
    label_width: int = 26,
    length: int = _SLIDER_LENGTH,
) -> tk.Scale:
    """Pack a numeric drop-down as a slider over the same values.

    The card shows one control where it used to show a read-only Combobox: the
    scale snaps to exactly the values the drop-down offered, and the state
    variable still receives one of those strings, so the tool's argument
    builder and validator need no change.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        label: Text of the leading caption.
        var_attr: Name of the state variable the slider writes.
        choices: The exact values the drop-down offered, in display order.
        range_text: Caption for the span, when the labels do not name it.
        label_width: Fixed caption width in characters.
        length: Track length in pixels.

    Returns:
        The Scale, for a test that reads its binding back.
    """
    return choice_slider_row(
        body,
        label,
        getattr(state, var_attr),
        choices,
        range_text=range_text,
        label_width=label_width,
        length=length,
    )


def add_discrete_slider_row(
    body: tk.Frame,
    state: "AppState",
    label: str,
    var_attr: str,
    values: list[float],
    *,
    value_format: str = "{:.1f}",
    label_width: int = 26,
    length: int = _SLIDER_LENGTH,
) -> None:
    """Pack an unevenly spaced numeric choice list as a snapping slider.

    The values are formatted and handed to :func:`discrete_slider_row`, so the
    state variable keeps holding the formatted numeric string the tool parses.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        label: Text of the leading caption.
        var_attr: Name of the state variable the slider writes.
        values: The exact stops the drop-down offered, in display order.
        value_format: Format spec applied to each stop.
        label_width: Fixed caption width in characters.
        length: Track length in pixels.
    """
    discrete_slider_row(
        body,
        label,
        getattr(state, var_attr),
        values,
        label_width=label_width,
        value_format=value_format,
        length=length,
    )


def _add_browse_row(
    body: tk.Frame,
    var: tk.StringVar,
    label: str,
    *,
    browse: Callable[[], None],
    label_width: int | None = 26,
    pady: int | tuple[int, int] = 1,
) -> tuple[tk.Entry, tk.Button, tk.Label]:
    """Pack a caption, a path entry and the shared Browse button.

    The output-folder field and the output-file field differ only in the dialog
    they open, so both build this one row and pass their own *browse* callback.

    Args:
        body: The card's body frame.
        var: The ``StringVar`` holding the path.
        label: Text of the leading caption.
        browse: Callback the Browse button runs.
        label_width: Fixed caption width in characters, or ``None`` to size it.
        pady: Pack padding for the row.

    Returns:
        The entry, the Browse button and the caption label, for a card that
        changes their state.
    """
    return folder_entry_row(
        body, label, var, browse, label_width=label_width, pady=pady
    )


def add_file_row(
    body: tk.Frame,
    state: "AppState",
    label: str,
    var_attr: str,
    *,
    title: str,
    defaultextension: str,
    filetypes: list[tuple[str, str]],
    label_width: int | None = 26,
) -> tk.Button:
    """Pack an optional output-file field with the shared Browse button.

    Browse opens a save dialog, so the user chooses a new path instead of a
    folder that must already exist.  A typed path still works, and cancelling
    the dialog leaves the value untouched.  The field is optional: an empty one
    means the run writes no such file.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        label: Text of the leading caption.
        var_attr: Name of the ``StringVar`` holding the file path.
        title: Title of the save dialog.
        defaultextension: Extension the dialog adds to a name without one.
        filetypes: The save dialog's file-type list.
        label_width: Fixed caption width in characters, or ``None`` to size it.

    Returns:
        The Browse button, for a test that invokes it.
    """
    var = getattr(state, var_attr)

    def _browse() -> None:
        """Pick an output file, starting in the current value's folder."""
        current = str(var.get()).strip()
        folder = os.path.dirname(current)
        path = filedialog.asksaveasfilename(
            title=title,
            initialdir=(folder if folder and os.path.isdir(folder) else ""),
            initialfile=(os.path.basename(current) if current else ""),
            defaultextension=defaultextension,
            filetypes=filetypes,
        )
        if path:
            var.set(path)

    return _add_browse_row(body, var, label, browse=_browse, label_width=label_width)[1]


def add_slider_pair(
    body: tk.Frame,
    state: "AppState",
    label: str,
    min_attr: str,
    max_attr: str,
    *,
    from_: float,
    to: float,
    resolution: float = 1,
    label_width: int | None = 26,
    length: int = _SLIDER_LENGTH,
    pady: int | tuple[int, int] = 1,
    low_to: float | None = None,
    high_from: float | None = None,
) -> tuple[tk.Scale, tk.Scale]:
    """Pack a two-ended numeric range as two sliders that cannot cross.

    The tool refuses a range whose minimum is not below its maximum, so the
    card keeps the pair ordered while the user drags: moving the low thumb up to
    the high one carries the high thumb with it, instead of building an argument
    list the run will reject.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        label: Text of the leading caption.
        min_attr: Name of the state variable holding the low end.
        max_attr: Name of the state variable holding the high end.
        from_: Lowest selectable value on the low thumb.
        to: Highest selectable value on the high thumb.
        resolution: Step between selectable values.
        label_width: Fixed caption width in characters, or ``None`` to size it.
        length: Length of each scale in pixels.
        pady: Pack padding for the row.
        low_to: Highest value the low thumb may take, when the two ends have
            different limits (defaults to *to*).
        high_from: Lowest value the high thumb may take (defaults to *from_*).

    Returns:
        The ``(low, high)`` Scale pair for a test that reads the bindings back.
    """
    row = tk.Frame(body, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    label_kwargs: dict[str, Any] = {
        "text": label,
        "font": styles.FONT_CAPTION,
        "bg": styles.BG_WHITE,
        "fg": styles.FG_MAIN,
        "anchor": "w",
    }
    if label_width is not None:
        label_kwargs["width"] = label_width
    tk.Label(row, **label_kwargs).pack(side=tk.LEFT, anchor="n")

    low_var = getattr(state, min_attr)
    high_var = getattr(state, max_attr)
    keep_ordered = ordered_pair_command(low_var, high_var)

    # Both thumbs are slider blocks of their own, so each prints its own value
    # above its track; the span is printed once, at the row's right.
    low = slider_block(
        row,
        low_var,
        from_,
        to if low_to is None else low_to,
        resolution,
        length=length,
        caption=False,
    )
    low.configure(command=keep_ordered)
    level_label(row, "to", fg=styles.FG_MAIN)
    high = slider_block(
        row,
        high_var,
        from_ if high_from is None else high_from,
        to,
        resolution,
        length=length,
        caption=False,
    )
    high.configure(command=keep_ordered)
    level_label(row, f"{from_:g} to {to:g}", padx=(8, 0))
    return low, high


def add_check_slider_row(
    body: tk.Frame,
    state: "AppState",
    check_text: str,
    check_attr: str,
    label: str,
    var_attr: str,
    *,
    from_: float,
    to: float,
    resolution: float = 1,
    length: int = _SLIDER_LENGTH,
    pady: int | tuple[int, int] = 4,
) -> tk.Scale:
    """Pack a Checkbutton and a slider bound to one numeric setting.

    The row every parallel tool shares: the switch turns the workers count on
    and off, and the count itself is a slider showing its value above the track
    and its accepted range beside it.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        check_text: Text of the Checkbutton (e.g. ``"Parallel Processing"``).
        check_attr: Name of the ``BooleanVar`` the switch is bound to.
        label: Text between the switch and the slider.
        var_attr: Name of the numeric state variable the slider writes.
        from_: Lowest selectable value.
        to: Highest selectable value.
        resolution: Step between selectable values.
        length: Track length in pixels.
        pady: Pack padding for the row.

    Returns:
        The Scale, for a test that reads its binding back.
    """
    row = tk.Frame(body, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    tk.Checkbutton(
        row,
        text=check_text,
        variable=getattr(state, check_attr),
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        disabledforeground=styles.FG_SUB,
    ).pack(side=tk.LEFT)
    tk.Label(
        row,
        text=label,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        anchor="e",
    ).pack(side=tk.LEFT, padx=(12, 2), anchor="n")
    return slider_block(
        row, getattr(state, var_attr), from_, to, resolution, length=length
    )


#: Narrowest a card caption wraps at, so a squeezed label stays readable.
_CAPTION_WRAP_FLOOR = 120


def caption_wraplength(width: int) -> int:
    """Return the wrap width a card caption uses for a label this wide.

    A card in the Utilities grid is about half the window wide, and one whose
    Settings are open spans both columns, so a fixed ``wraplength`` is right for
    one of those layouts and wrong for the other.  The caption wraps at its own
    width, less a small margin so the last word of a line never touches the
    border.

    Args:
        width: The label's allocated width in pixels.

    Returns:
        The ``wraplength`` to set, never below the caption's floor.
    """
    return max(_CAPTION_WRAP_FLOOR, width - 8)


def add_wrapping_caption(
    body: tk.Frame,
    text: str = "",
    *,
    pady: int | tuple[int, int] = (2, 4),
) -> tk.Label:
    """Pack a caption that wraps to the width the card gives it.

    The label keeps its own ``wraplength`` equal to its width, so a long
    sentence fills the line it has instead of wrapping at a number chosen for a
    different layout.  The first ``<Configure>`` sets the real width; until then
    the caption wraps at ``_CAPTION_WRAP_INITIAL`` so its request cannot widen
    the card.

    Args:
        body: The card's body frame.
        text: The caption's first text; a card may rewrite it later.
        pady: Pack padding for the caption.

    Returns:
        The Label, for the card that rewrites its text.
    """
    label = tk.Label(
        body,
        text=text,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
        anchor="w",
        justify=tk.LEFT,
        # Until the first ``<Configure>`` reports a width, wrap at a value
        # small enough that the request cannot widen the card.
        wraplength=480,
    )
    label.pack(fill="x", pady=pady)

    def _on_configure(event: "tk.Event[tk.Misc]") -> None:
        """Keep the wrap equal to the width this caption now has."""
        rewrap_caption(label, event.width)

    label.bind("<Configure>", _on_configure)
    return label


def rewrap_caption(label: tk.Label, width: int) -> None:
    """Set *label*'s wraplength from its new *width* in pixels."""
    wanted = caption_wraplength(width)
    if int(str(label.cget("wraplength"))) != wanted:
        label.config(wraplength=wanted)


def add_folder_row(
    body: tk.Frame,
    state: "AppState",
    label: str,
    var_attr: str,
    *,
    title: str,
    label_width: int | None = 26,
    pady: int | tuple[int, int] = 1,
) -> tuple[tk.Entry, tk.Button, tk.Label]:
    """Pack an output-directory field with the shared Browse button.

    The entry still accepts a typed path; Browse opens a folder dialog at the
    current value when that value is a real folder, so a re-pick starts where
    the user left off.  A cancelled dialog leaves the value untouched.

    Args:
        body: The card's body frame.
        state: The Master Driver state holding the card variables.
        label: Text of the leading caption.
        var_attr: Name of the ``StringVar`` holding the folder path.
        title: Title of the folder-selection dialog.
        label_width: Fixed caption width in characters, or ``None`` to size it.
        pady: Pack padding for the row.

    Returns:
        The entry, the Browse button and the caption label, so a card can change
        their state (the Duplicate Finder card greys the row when a run would
        not use it).
    """
    var = getattr(state, var_attr)

    def _browse() -> None:
        """Pick the output folder, starting from the current value if real."""
        current = str(var.get()).strip()
        folder = filedialog.askdirectory(
            title=title,
            initialdir=(current if current and os.path.isdir(current) else ""),
        )
        if folder:
            var.set(folder)

    return _add_browse_row(
        body, var, label, browse=_browse, label_width=label_width, pady=pady
    )


def add_card_message(
    body: tk.Frame,
    message_for_state: Callable[[], str],
    variables: Sequence[tk.Variable],
    *,
    pady: int | tuple[int, int] = (2, 4),
) -> tk.Label:
    """Pack a self-wrapping caption that follows *variables*.

    The label's text is recomputed on every write to any variable and once on
    build, so a validation message or required-field hint is right whichever
    route changed the setting (typing, a trace set from code, a prefill).

    Args:
        body: The card's body frame.
        message_for_state: Returns the caption text (empty to hide the line).
        variables: Variables whose writes refresh the caption.
        pady: Pack padding for the caption.

    Returns:
        The Label, for a test that reads its text and colour back.
    """
    label = add_wrapping_caption(body, message_for_state(), pady=pady)
    label.config(fg=styles.COLOR_ERROR)

    def _refresh(*_args: object) -> None:
        text = message_for_state()
        if str(label.cget("text")) != text:
            label.config(text=text)

    for var in variables:
        var.trace_add("write", _refresh)
    return label


def add_required_caption(
    body: tk.Frame,
    text: str,
    is_required: Callable[[], bool],
    variables: Sequence[tk.Variable],
    *,
    pady: int | tuple[int, int] = (2, 4),
) -> tk.Label:
    """Pack a required-field hint that shows only while the field is needed.

    Uses the same self-wrapping caption as every other card note and reads the
    card's error colour, so the hint clears itself as soon as the field is
    filled or the requirement no longer applies.

    Args:
        body: The card's body frame.
        text: The required-field sentence.
        is_required: Returns whether the hint must show right now.
        variables: Variables whose writes refresh the hint.
        pady: Pack padding for the hint.

    Returns:
        The Label, for a test that reads its text and colour back.
    """
    return add_card_message(
        body,
        lambda: text if is_required() else "",
        variables,
        pady=pady,
    )


def _pack_caption_label(frame: tk.Frame, text: str, width: int) -> None:
    tk.Label(
        frame,
        text=text,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=width,
        anchor="w",
    ).pack(side=tk.LEFT)


def _pack_plain_label(frame: tk.Frame, text: str) -> None:
    tk.Label(
        frame,
        text=text,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    ).pack(side=tk.LEFT)


def build_card_shell(
    parent: tk.Frame,
    title: str,
    toggle_var: tk.BooleanVar | None,
    body_builder: "Callable[[tk.Frame], None]",
    *,
    toggle_command: "Callable[[], None] | None" = None,
    start_expanded: bool = False,
) -> None:
    """Render the shared collapsible card shell and delegate body content.

    Every tool card shares an identical outer frame, header (Checkbutton +
    title Label), and ``▶/▼  Settings`` expand button.  The card-specific
    body content is supplied by *body_builder*, which receives the body
    frame and packs its widgets into it.

    Args:
        parent: Parent frame for the card's outer frame.
        title:  Header title text.
        toggle_var: The ``tk.BooleanVar`` bound to the header Checkbutton, or
            ``None`` for a card that is not part of a batch run (Undo Tag
            Edits is opened on demand, so it has no module toggle).
        body_builder: Callback that populates the collapsible body frame.
        toggle_command: Optional callback for the header Checkbutton, run after
            the variable has changed (the converter re-scans its folder).
        start_expanded: Open the body on first build.  The default keeps the
            card collapsed; the UNDO tab opens its single card so the action
            and guide link are visible at once.
    """
    outer = tk.Frame(
        parent,
        bg=styles.BG_LIGHT,
        highlightbackground=styles.FG_SUB,
        highlightthickness=1,
    )
    outer.pack(fill="x", pady=4, padx=2)

    header = tk.Frame(outer, bg=styles.BG_LIGHT)
    header.pack(fill="x", padx=8, pady=4)

    if toggle_var is not None:
        toggle = tk.Checkbutton(
            header,
            variable=toggle_var,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_LIGHT,
            activeforeground=styles.FG_MAIN,
            selectcolor=styles.BG_LIGHT,
            disabledforeground=styles.FG_SUB,
        )
        if toggle_command is not None:
            toggle.configure(command=toggle_command)
        toggle.pack(side=tk.LEFT)

    _add_header_status(header, parent)

    tk.Label(
        header,
        text=title,
        font=styles.FONT_BODY,
        bg=styles.BG_LIGHT,
        fg=styles.FG_MAIN,
    ).pack(side=tk.LEFT, expand=True, fill="x")

    expand_var = tk.StringVar(
        value=_EXPAND_LABEL if start_expanded else _COLLAPSE_LABEL
    )
    expanded = [start_expanded]
    body = tk.Frame(outer, bg=styles.BG_WHITE, padx=12, pady=8)

    body_builder(body)
    if start_expanded:
        body.pack(fill="x", padx=4, pady=(0, 4))

    def _toggle() -> None:
        is_open = not expanded[0]
        if is_open:
            body.pack(fill="x", padx=4, pady=(0, 4))
            expand_var.set(_EXPAND_LABEL)
        else:
            body.pack_forget()
            expand_var.set(_COLLAPSE_LABEL)
        expanded[0] = is_open
        hook = _expansion_hook(parent)
        if hook is not None:
            hook(is_open)

    tk.Button(
        header,
        textvariable=expand_var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_LIGHT,
        fg=styles.FG_SUB,
        relief=tk.FLAT,
        cursor="hand2",
        command=_toggle,
    ).pack(side=tk.RIGHT)
