"""ui_rows.py - the shared label/entry/slider row builders.

Split out of :mod:`audio_suite_shared.ui_common` in 2.4.3 (WP-9); the facade
re-exports each name, so existing importers are unchanged.

Changed in 2.4.3: split out of ``audio_suite_shared.ui_common``
(PLAN_2026-11-03_2.4.3_structure.md WP-9).

Changed in 3.3.0: every slider row reads the same way - the current value above
the track and the allowed range to its right - through ``slider_block``, which
``slider_row`` and ``choice_slider_row`` both build on; ``discrete_slider_row``
formats its presets, takes the same track length, and delegates to the choice
row, so one implementation serves an index slider.  ``slider_pair_row`` adds
an ordered two-ended range
whose thumbs each print their own value above their track with one span at the
row's right, and ``choice_slider_row`` snaps only to a fixed list of choices,
which is what a numeric drop-down becomes; a rebuilt choice slider drops its
variable trace when its widget is destroyed.  ``level_label`` packs a caption
level with the tracks and ``ordered_pair_command`` is the drag handler that
keeps a pair's ends from crossing, so the Master Driver's cards build their
two-ended range from the same pieces as the standalone tools.
"""
# Changed in 3.3.1: the value above a slider is a box the user can type into.
# Changed in 3.4.0: a choice slider can be updated in place with
# ``update_choice_slider``, so a format-dependent quality row keeps one Scale
# instead of rebuilding its widgets on every format change.
# Changed in 3.6.0: slider tracks use ``styles.BG_TROUGH`` so they stay visible
# in both themes.
# Changed in 4.1.0: a spec choice combobox carries the theme foreground and
# background so its text follows Dark and System(Dark) themes (W3-8).  Rows can
# be built from a shared ``ParameterSpec``, a card
# combobox can bind its displayed labels to a stored-id variable, and both
# surfaces can build a multi-line pattern box from the same spec
# (PLAN_2026-12-26_parameter_consistency.md P0-3, CT-3, W2-2).  A folder field
# and a single-line text field share one row builder each (W2-3).  A choice
# slider can show labels while writing stored ids through
# ``spec_choice_slider_row`` (W2-4).  A typed whole value on a slider with a
# whole-number step stays integer text, so the Audio Fingerprinter's
# whole-second length parser accepts it.  The parallel-processing row and the
# preference write trace are shared by the analysis tools (W3-5, W3-6).  A
# labelled ordered-list row is shared by the Restoration window and card
# (W4-1); it takes an optional vertical scrollbar for the Audio Joiner editor
# (W4-4).  The multi-line text binding detaches on destroy, and a shared
# caption label plus object preference tracer serve the Phase 4 rows (W4-1 to
# W4-3).  A self-wrapping caption label is shared by the Stem Separator and
# Waveform Editor surfaces (W4-5, W4-6).  ``traced_caption_label`` keeps a
# validation caption current and detaches its traces on destroy, and
# ``folder_entry_row`` takes an optional ``entry_width`` for the narrow
# Spectral Viewer panel (W4-7).

import tkinter as tk
from collections.abc import Mapping, Sequence
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from tkinter import ttk
from typing import Any, Callable, cast

from . import styles
from .exceptions import AudioConfigurationError
from .parameter_spec import ParameterSpec


def path_row(
    parent: tk.Misc, label: str, var: tk.StringVar, on_browse: Callable[[], None]
) -> None:
    """Standard label + entry + browse button row."""
    tk.Label(
        parent,
        text=label,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    ).pack(anchor="w", pady=(6, 0))

    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=3)

    tk.Entry(
        row,
        textvariable=var,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
    ).pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))

    tk.Button(
        row,
        text="Browse",
        bg=styles.get_main(),
        fg="white",
        font=styles.FONT_BUTTON,
        command=on_browse,
    ).pack(side=tk.RIGHT)


def folder_entry_row(
    parent: tk.Misc,
    label: str,
    var: tk.StringVar,
    on_browse: Callable[[], None],
    *,
    label_width: int | None = 22,
    entry_width: int | None = None,
    pady: int | tuple[int, int] = 2,
) -> tuple[tk.Entry, tk.Button, tk.Label]:
    """Pack a labelled folder field and the shared Browse button on one row.

    The card's folder rows and the standalone panels use this builder, so the
    caption, entry and Browse button sit on one row with the same label column.

    Args:
        parent: Container frame.
        label: Text of the leading caption.
        var: The ``StringVar`` holding the folder path.
        on_browse: Callback the Browse button runs.
        label_width: Fixed caption width in characters, or ``None`` to size it.
        entry_width: Fixed entry width in characters, or ``None`` for Tk's
            default.
        pady: Pack padding for the row.

    Returns:
        The entry, the Browse button and the caption label.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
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
    caption = tk.Label(row, **label_kwargs)
    caption.pack(side=tk.LEFT)
    entry_kwargs: dict[str, Any] = {
        "textvariable": var,
        "font": styles.FONT_BODY,
        "bg": styles.BG_WHITE,
        "fg": styles.FG_MAIN,
        "insertbackground": styles.FG_MAIN,
    }
    if entry_width is not None:
        entry_kwargs["width"] = entry_width
    entry = tk.Entry(row, **entry_kwargs)
    entry.pack(side=tk.LEFT, fill="x", expand=True, padx=6)
    button = tk.Button(
        row,
        text="Browse",
        command=on_browse,
        font=styles.FONT_BUTTON,
        bg=styles.get_main(),
        fg="white",
    )
    button.pack(side=tk.LEFT)
    return entry, button, caption


def ordered_list_row(
    parent: tk.Misc,
    label: str,
    *,
    label_width: int | None = 22,
    height: int = 4,
    font: tuple[Any, ...] | None = None,
    label_font: tuple[Any, ...] | None = None,
    pady: int | tuple[int, int] = (2, 4),
    scrollbar: bool = False,
) -> tuple[tk.Frame, tk.Listbox]:
    """Pack a labelled Listbox directly in its row frame.

    The caption and the Listbox share one row frame, so the parity reader
    finds the caption one level above the Listbox.  The window and the card
    use this builder for their ordered stage-list editor.

    Args:
        parent: Container frame.
        label: Exact caption text, including any trailing colon.
        label_width: Fixed caption width in characters, or ``None`` to size it.
        height: Number of visible rows in the Listbox.
        font: Listbox font, or ``None`` for the body font.
        label_font: Caption font, or ``None`` for the caption font.
        pady: Pack padding for the row.
        scrollbar: Whether to pack a vertical scrollbar beside the Listbox.

    Returns:
        The row frame and its Listbox.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    label_kwargs: dict[str, Any] = {
        "text": label,
        "font": label_font or styles.FONT_CAPTION,
        "bg": styles.BG_WHITE,
        "fg": styles.FG_MAIN,
        "anchor": "nw",
    }
    if label_width is not None:
        label_kwargs["width"] = label_width
    tk.Label(row, **label_kwargs).pack(side=tk.LEFT)
    scroll: ttk.Scrollbar | None = None
    if scrollbar:
        scroll = ttk.Scrollbar(row, orient="vertical")
        scroll.pack(side=tk.RIGHT, fill="y", padx=(2, 0))
    listbox_kwargs: dict[str, Any] = {
        "height": height,
        "exportselection": False,
        "font": font or styles.FONT_BODY,
        "activestyle": "dotbox",
    }
    if scroll is not None:
        listbox_kwargs["yscrollcommand"] = scroll.set
    listbox = tk.Listbox(row, **listbox_kwargs)
    listbox.pack(side=tk.LEFT, fill="x", expand=True, padx=(6, 0))
    if scroll is not None:
        scroll.configure(command=listbox.yview)
    return row, listbox


def spec_text_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    var: tk.StringVar,
    *,
    label_width: int = 22,
    entry_width: int = 8,
    pady: int | tuple[int, int] = 2,
) -> tk.Entry:
    """Pack a labelled single-line text field from a shared parameter spec.

    Both surfaces use this builder for a text parameter such as a read-attempt
    count, so its label and label column cannot drift apart.  The entry is
    returned so the caller can disable it while a dependency makes it
    inapplicable.

    Args:
        parent: Container frame.
        spec: The text parameter description.
        var: The ``StringVar`` the entry reads and writes.
        label_width: Character width reserved for the label column.
        entry_width: Character width of the entry.
        pady: Pack padding for the row.

    Returns:
        The Entry.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    tk.Label(
        row,
        text=spec.label,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=label_width,
        anchor="w",
    ).pack(side=tk.LEFT)
    entry = tk.Entry(
        row,
        textvariable=var,
        width=entry_width,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
        disabledbackground=styles.BG_LIGHT,
        disabledforeground=styles.FG_SUB,
    )
    entry.pack(side=tk.LEFT, padx=6)
    return entry


def _spec_choice_row_base(
    parent: tk.Misc,
    spec: ParameterSpec,
    *,
    label_width: int,
    combo_width: int,
    pady: int | tuple[int, int],
) -> ttk.Combobox:
    """Pack the row frame, label and read-only combobox shared by both rows."""
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    tk.Label(
        row,
        text=spec.label,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=label_width,
        anchor="w",
    ).pack(side=tk.LEFT)
    combo = ttk.Combobox(
        row,
        state="readonly",
        width=combo_width,
        font=styles.FONT_BODY,
        foreground=styles.FG_MAIN,
        background=styles.BG_WHITE,
    )
    combo.pack(side=tk.LEFT, padx=6)
    return combo


def spec_choice_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    var: tk.StringVar,
    *,
    label_width: int = 22,
    combo_width: int = 16,
    pady: int | tuple[int, int] = 2,
) -> ttk.Combobox:
    """Pack a labelled read-only combobox from a shared parameter spec.

    The label text, colon and choice order come straight from *spec*, so the
    standalone window and the card cannot word or order them differently.

    Args:
        parent: Container frame.
        spec: The parameter description.
        var: String variable holding the displayed choice label.
        label_width: Character width reserved for the label column.
        combo_width: Character width of the combobox.
        pady: Pack padding for the row.

    Returns:
        The read-only Combobox.
    """
    box = _spec_choice_row_base(
        parent,
        spec,
        label_width=label_width,
        combo_width=combo_width,
        pady=pady,
    )
    box.configure(textvariable=var, values=spec.display_values())
    return box


def spec_bound_choice_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    stored_var: tk.Variable,
    *,
    label_width: int = 22,
    combo_width: int = 16,
    pady: int | tuple[int, int] = 2,
) -> ttk.Combobox:
    """Pack a labelled read-only combobox bound to a stored-id variable.

    Selecting a displayed label writes its stored id to *stored_var*, and an
    external change of *stored_var* shows the matching label, so both surfaces
    can keep the stable stored id while showing the friendly choices.

    Args:
        parent: Container frame.
        spec: The choice parameter description.
        stored_var: Variable holding the stored id.
        label_width: Character width reserved for the label column.
        combo_width: Character width of the combobox.
        pady: Pack padding for the row.

    Returns:
        The read-only Combobox.
    """
    combo = _spec_choice_row_base(
        parent,
        spec,
        label_width=label_width,
        combo_width=combo_width,
        pady=pady,
    )
    bind_spec_choice(combo, stored_var, spec)
    return combo


#: Narrowest a wrapped caption uses, so a squeezed label stays readable.
_CAPTION_WRAP_FLOOR = 120


def wrapping_caption_label(
    parent: tk.Misc,
    *,
    text: str = "",
    textvariable: tk.StringVar | None = None,
    fg: str,
    pady: int | tuple[int, int],
) -> tk.Label:
    """Pack a caption that wraps to the width the surface gives it."""
    kwargs: dict[str, Any] = {
        "font": styles.FONT_CAPTION,
        "bg": styles.BG_WHITE,
        "fg": fg,
        "anchor": "w",
        "justify": tk.LEFT,
        "wraplength": 480,
    }
    if textvariable is None:
        kwargs["text"] = text
    else:
        kwargs["textvariable"] = textvariable
    label = tk.Label(parent, **kwargs)
    label.pack(fill="x", pady=pady)

    def _on_configure(event: "tk.Event[tk.Misc]") -> None:
        wanted = max(_CAPTION_WRAP_FLOOR, event.width - 8)
        if int(str(label.cget("wraplength"))) != wanted:
            label.config(wraplength=wanted)

    label.bind("<Configure>", _on_configure)
    return label


def traced_caption_label(
    parent: tk.Misc,
    *,
    message: Callable[[], str],
    variables: Sequence[tk.Variable],
    fg: str,
    pady: int | tuple[int, int] = (2, 4),
) -> tk.Label:
    """Pack a wrapping caption that follows *variables* and detaches on destroy.

    Args:
        parent: Container frame.
        message: Callable returning the caption's wanted text from the variables.
        variables: Variables whose writes refresh the caption.
        fg: Caption text colour.
        pady: Pack padding for the caption.

    Returns:
        The wrapped caption label.
    """
    label = wrapping_caption_label(parent, text=message(), fg=fg, pady=pady)

    def _refresh(*_args: object) -> None:
        wanted = message()
        if str(label.cget("text")) != wanted:
            label.config(text=wanted)

    trace_ids = [var.trace_add("write", _refresh) for var in variables]

    def _detach(event: tk.Event) -> None:
        if event.widget is not label:
            return
        for var, trace_id in zip(variables, trace_ids, strict=True):
            try:
                var.trace_remove("write", trace_id)
            except (tk.TclError, ValueError):
                pass

    label.bind("<Destroy>", _detach, add="+")
    return label


def caption_label(
    row: tk.Misc,
    text: str,
    *,
    width: int | None = None,
    fg: str | None = None,
) -> tk.Label:
    """Pack a caption label into *row* and return it.

    Args:
        row: Container widget the label is packed into.
        text: Caption text.
        width: Optional character width reserved for the label column.
        fg: Text colour; the main theme colour when omitted.

    Returns:
        The packed Label.
    """
    label = tk.Label(
        row,
        text=text,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN if fg is None else fg,
        anchor="w",
    )
    if width is not None:
        label.configure(width=width)
    label.pack(side=tk.LEFT)
    return label


def bind_text_and_variable(box: tk.Text, var: tk.StringVar) -> None:
    """Keep a multi-line box and a StringVar equal in both directions.

    Typing in the box writes the variable, and an external change of the
    variable (a saved restore, a preset or a driver value) rewrites the box.
    The re-entrancy flag stops one direction's write bouncing back through
    the other.  The variable trace is removed when the box is destroyed, so a
    rebuilt card against long-lived variables never calls a dead widget.

    Args:
        box: The Text widget holding the pattern text.
        var: The StringVar the box and the batch share.
    """
    syncing = [False]

    def _from_box(_event: object = None) -> None:
        """Write the box's text to the variable when the user edited it."""
        if syncing[0]:
            return
        try:
            text = box.get("1.0", "end-1c")
        except tk.TclError:
            return
        if text == var.get():
            return
        syncing[0] = True
        try:
            var.set(text)
        finally:
            syncing[0] = False

    def _from_var(*_args: object) -> None:
        """Rewrite the box when the variable changes elsewhere."""
        if syncing[0]:
            return
        try:
            current = box.get("1.0", "end-1c")
        except tk.TclError:
            return
        text = var.get()
        if current == text:
            return
        syncing[0] = True
        try:
            box.delete("1.0", tk.END)
            box.insert("1.0", text)
            box.edit_modified(False)
        finally:
            syncing[0] = False

    def _on_modified(_event: object) -> None:
        """Forward a user edit once, then clear Tk's modified flag."""
        if box.edit_modified():
            box.edit_modified(False)
            _from_box()

    box.bind("<<Modified>>", _on_modified)
    trace_id = var.trace_add("write", _from_var)

    def _detach(event: tk.Event) -> None:
        """Drop the variable trace when this box is destroyed."""
        if event.widget is not box:
            return
        try:
            var.trace_remove("write", trace_id)
        except (tk.TclError, ValueError):
            pass

    box.bind("<Destroy>", _detach, add="+")
    _from_var()


def spec_multiline_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    var: tk.StringVar | None = None,
    *,
    label_width: int = 22,
    height: int = 5,
    width: int = 60,
) -> tk.Text:
    """Pack a labelled multi-line text box from a shared parameter spec.

    Both surfaces use this builder for a multi-line pattern template.  When
    *var* is supplied the box stays equal to the variable in both directions;
    otherwise it starts at the spec's default and the caller reads the widget.

    Args:
        parent: Container frame.
        spec: The multi-line parameter description.
        var: Optional StringVar the box shares with the run or the card.
        label_width: Character width reserved for the label column.
        height: Number of visible text lines.
        width: Requested box width in characters.

    Returns:
        The Text widget.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=2)
    tk.Label(
        row,
        text=spec.label,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=label_width,
        anchor="w",
    ).pack(side=tk.LEFT, anchor="n")
    box = tk.Text(
        row,
        height=height,
        width=width,
        wrap=tk.NONE,
        font=styles.FONT_MONO,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
        highlightthickness=1,
        highlightcolor=styles.FG_SUB,
        relief=tk.SOLID,
        borderwidth=1,
    )
    box.pack(side=tk.LEFT, fill="x", expand=True, padx=6, pady=2)
    box.insert("1.0", str(spec.default) if var is None else var.get())
    box.edit_modified(False)
    if var is not None:
        bind_text_and_variable(box, var)
    return box


def spec_slider_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    var: tk.Variable,
    *,
    label_width: int = 22,
    length: int = 220,
) -> tk.Scale:
    """Pack a labelled slider from a shared parameter spec.

    Args:
        parent: Container frame.
        spec: The parameter description; it must hold slider bounds.
        var: Numeric variable the scale writes and the value label reads.
        label_width: Character width reserved for the label column.
        length: Track length in pixels.

    Returns:
        The Scale.

    Raises:
        ValueError: If *spec* does not declare both bounds.
    """
    if spec.minimum is None or spec.maximum is None:
        raise ValueError(f"{spec.key}: a slider spec needs minimum and maximum")
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=1)
    tk.Label(
        row,
        text=spec.label,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=label_width,
        anchor="w",
    ).pack(side=tk.LEFT, anchor="n")
    step = 1.0 if spec.step is None else float(spec.step)
    return slider_block(
        row,
        var,
        float(spec.minimum),
        float(spec.maximum),
        step,
        length=length,
    )


def _bind_spec_choice_variables(
    display: tk.StringVar,
    stored_var: tk.Variable,
    spec: ParameterSpec,
) -> Callable[..., None]:
    """Keep a choice control's display labels and stored id in step.

    Choosing a label writes its stored id to *stored_var*, and an external
    change of *stored_var* (a saved restore, a test or the driver) updates
    the shown label.  The two traces guard each other so neither loops.

    Args:
        display: Variable holding the label the control shows.
        stored_var: Variable holding the stored id.
        spec: The choice parameter description.

    Returns:
        The label-to-id callback, which takes an optional event argument so a
        widget event can call it directly.
    """
    updating = [False]

    def _from_stored(*_args: object) -> None:
        """Show the label for a stored id written from elsewhere."""
        if updating[0]:
            return
        shown = spec.display_for_stored(str(stored_var.get()))
        if display.get() != shown:
            updating[0] = True
            try:
                display.set(shown)
            finally:
                updating[0] = False

    def _from_display(*_args: object) -> None:
        """Write the stored id for the label the control picked."""
        if updating[0]:
            return
        stored = spec.to_stored(display.get())
        if stored is not None and str(stored_var.get()) != stored:
            updating[0] = True
            try:
                stored_var.set(stored)
            finally:
                updating[0] = False

    stored_var.trace_add("write", _from_stored)
    display.trace_add("write", _from_display)
    return _from_display


def bind_spec_choice(
    combo: ttk.Combobox,
    stored_var: tk.Variable,
    spec: ParameterSpec,
) -> tk.StringVar:
    """Bind a combobox's display labels to a stored-id variable.

    The variable keeps the stable stored id; the combobox shows the friendly
    label.  Selecting a label writes its id, and an external change of the
    variable (a saved restore, a test or the driver) updates the label.

    Args:
        combo: A read-only Combobox without a text variable yet.
        stored_var: Variable holding the stored id.
        spec: The choice parameter description.

    Returns:
        The display ``StringVar`` bound to the combobox.
    """
    display = tk.StringVar(
        master=combo,
        value=spec.display_for_stored(str(stored_var.get())),
    )
    combo.configure(textvariable=display, values=spec.display_values())
    sync = _bind_spec_choice_variables(display, stored_var, spec)
    combo.bind("<<ComboboxSelected>>", sync, add="+")
    return display


#: Attribute a bound choice slider keeps its stored-id variable under.
_BOUND_STORED_VAR_ATTR = "_bound_stored_variable"


def spec_choice_slider_row(
    parent: tk.Misc,
    spec: ParameterSpec,
    stored_var: tk.StringVar,
    *,
    range_text: str = "",
    label_width: int = 22,
    length: int = 220,
) -> tk.Scale:
    """Pack a snapping slider that shows labels and writes stored ids.

    The slider prints the friendly choice label above its track and moves over
    the choice indices, while *stored_var* keeps the stable id behind the
    shown label, so a saved file, a CLI launch or a batch argument reads the
    same value it always did.  The Scale carries *stored_var* under
    ``_bound_stored_variable`` so a layout contract can see both variables.

    Args:
        parent: Container frame.
        spec: The choice parameter description; it must declare choices.
        stored_var: Variable holding the stored id.
        range_text: Caption for the span, when the labels do not name it.
        label_width: Character width reserved for the label column.
        length: Track length in pixels.

    Returns:
        The Scale.

    Raises:
        ValueError: If *spec* declares no choices.
    """
    if not spec.choices:
        raise ValueError("spec_choice_slider_row: spec needs choices")
    display = tk.StringVar(
        master=parent,
        value=spec.display_for_stored(str(stored_var.get())),
    )
    label = spec.label[:-1] if spec.label.endswith(":") else spec.label
    scale = choice_slider_row(
        parent,
        label,
        display,
        spec.display_values(),
        range_text=range_text,
        label_width=label_width,
        length=length,
    )
    setattr(scale, _BOUND_STORED_VAR_ATTR, stored_var)
    _bind_spec_choice_variables(display, stored_var, spec)()
    return scale


def _range_text(low: float, high: float) -> str:
    """Return a slider's allowed span as ``"low to high"``."""
    return f"{low:g} to {high:g}"


def _format_number(value: Any) -> str:
    """Return a slider value as the short text its box shows."""
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return ""


def _apply_typed_value(
    var: tk.Variable,
    text: tk.StringVar,
    from_: float,
    to: float,
    resolution: float,
) -> None:
    """Write a value box's text into its slider variable.

    A typed value is treated like a dragged one: it is clamped to the slider's
    own span and snapped to its own step, so the run reads a value the track
    could also have produced.  Text that is not a number puts the slider's
    current value back in the box and changes nothing.

    Args:
        var: The variable the slider writes.
        text: The box's text variable.
        from_: Lowest value the slider accepts.
        to: Highest value the slider accepts.
        resolution: Step between selectable values.
    """
    try:
        amount = Decimal(text.get().strip())
    except (InvalidOperation, TypeError, ValueError):
        text.set(_format_number(var.get()))
        return
    if not amount.is_finite():
        text.set(_format_number(var.get()))
        return
    low = Decimal(str(from_))
    high = Decimal(str(to))
    step = Decimal(str(resolution)) if resolution else Decimal(0)
    amount = min(high, max(low, amount))
    if step > 0:
        steps = ((amount - low) / step).to_integral_value(rounding=ROUND_HALF_EVEN)
        amount = min(high, max(low, low + steps * step))
    # An integer step keeps whole values whole even when the slider is bound
    # to a StringVar: storing 180.0 turned the fingerprinter's integer parser
    # into a failed conversion and fell back to its default.  Decimal keeps a
    # fractional step such as 0.05 from storing 0.7000000000000001.
    if isinstance(var, tk.IntVar) or (
        step == step.to_integral_value() and amount == amount.to_integral_value()
    ):
        var.set(int(amount))
    elif isinstance(var, tk.StringVar):
        var.set(format(amount.normalize(), "f"))
    else:
        var.set(float(amount))
    text.set(_format_number(var.get()))


def value_entry(
    parent: tk.Misc,
    var: tk.Variable,
    from_: float,
    to: float,
    resolution: float,
) -> tk.Entry:
    """Pack the value above a slider as a box the user can type into.

    The suite made every number a slider in 3.3.0, so a fine value took many
    small drags.  The box keeps the same look and the same variable: a typed
    value is clamped to the slider's own span and snapped to its own step, then
    written where the track writes it, so presets, restored settings and the
    run read one value as before.  Dragging still updates the box.

    Args:
        parent: The slider block; the box packs at its top left.
        var: The variable the slider writes; the box reads and writes it.
        from_: Lowest value the slider accepts.
        to: Highest value the slider accepts.
        resolution: Step between selectable values.

    Returns:
        The Entry, for a test that types into it.
    """
    text = tk.StringVar(parent, value=_format_number(var.get()))
    entry = tk.Entry(
        parent,
        textvariable=text,
        width=7,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        insertbackground=styles.FG_MAIN,
        relief="flat",
        highlightthickness=1,
        highlightbackground=styles.BG_LIGHT,
        highlightcolor=styles.FG_SUB,
        justify="left",
    )
    entry.pack(anchor="w")

    def _from_var(*_args: object) -> None:
        """Mirror a value the track, a preset or a saved setting wrote."""
        shown = _format_number(var.get())
        if text.get() != shown:
            text.set(shown)

    def _commit(_event: object = None) -> None:
        """Apply a typed value, clamped and snapped like a drag."""
        _apply_typed_value(var, text, from_, to, resolution)

    entry.bind("<Return>", _commit)
    entry.bind("<KP_Enter>", _commit)
    entry.bind("<FocusOut>", _commit)
    trace = var.trace_add("write", _from_var)

    def _drop_trace(_event: object = None) -> None:
        """Remove the write trace when the box is rebuilt away."""
        try:
            var.trace_remove("write", trace)
        except tk.TclError:
            pass

    entry.bind("<Destroy>", _drop_trace, add="+")
    return entry


def slider_block(
    parent: tk.Misc,
    var: tk.Variable,
    from_: float,
    to: float,
    resolution: float,
    *,
    length: int = 220,
    value_var: tk.Variable | None = None,
    range_text: str | None = None,
    caption: bool = True,
) -> tk.Scale:
    """Pack a slider with its value above the track and its range to the right.

    Every slider in the suite reads the same way: the value it currently holds
    is a label directly above the thumb, so moving the thumb visibly changes a
    number without hiding any of the track, and the span the tool accepts is a
    caption to the right of the track rather than text the user has to guess.
    The value label is bound to the same variable as the scale, so a preset, a
    restored settings file or a CLI launch moves both together.

    Args:
        parent: Container frame; the block packs itself to the left.
        var: The variable the scale writes and the value label reads.
        from_: Lowest selectable value.
        to: Highest selectable value.
        resolution: Step between selectable values.
        length: Track length in pixels.
        value_var: Variable printed above the track, when it differs from the
            one the scale writes (a log-mapped frequency, say).
        range_text: Range caption, when the scale's own units are not the
            units the user reads (a log scale in Hz).
        caption: Whether to print the range caption beside the track. A pair
            of thumbs that share one span passes ``False`` and prints that
            span once at the row's right.

    Returns:
        The Scale, for a test that reads its binding back.
    """
    block = tk.Frame(parent, bg=styles.BG_WHITE)
    block.pack(side=tk.LEFT)

    if value_var is None:
        # A slider the user can also type into.  A slider over choice indices
        # prints a label instead (``value_var``): a typed index would name a
        # choice the tool never offers, so that row keeps its read-only text.
        value_entry(block, var, from_, to, resolution)
    else:
        tk.Label(
            block,
            textvariable=value_var,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            anchor="w",
        ).pack(anchor="w")

    track = tk.Frame(block, bg=styles.BG_WHITE)
    track.pack(anchor="w")

    scale = tk.Scale(
        track,
        **_scale_kwargs(var, from_, to),
        resolution=resolution,
        length=length,
    )
    scale.pack(side=tk.LEFT)

    if caption:
        tk.Label(
            track,
            text=_range_text(from_, to) if range_text is None else range_text,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            anchor="w",
        ).pack(side=tk.LEFT, padx=(6, 0))

    return scale


def slider_row(
    parent: tk.Misc,
    label: str,
    var: tk.Variable,
    from_: float,
    to: float,
    resolution: float,
    label_width: int = 28,
    length: int = 220,
    value_var: tk.Variable | None = None,
    range_text: str | None = None,
) -> tk.Scale:
    """Standard label + slider row, in the suite's value-above layout.

    The scale is built by :func:`slider_block`, so the current value sits above
    the track and the accepted range beside it on every tab that shares this
    builder.

    Args:
        parent: Container frame.
        label: Row label text (colon appended automatically).
        var: Numeric variable the slider writes and the value label reads.
        from_: Lowest selectable value.
        to: Highest selectable value.
        resolution: Step between selectable values.
        label_width: Character width reserved for the label.
        length: Track length in pixels.
        value_var: Variable printed above the track, when it differs from the
            one the scale writes.
        range_text: Range caption, when the scale's units differ from the
            units the user reads.

    Returns:
        The Scale, so a caller can enable or disable it with its row.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=1)

    tk.Label(
        row,
        text=f"{label}:",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=label_width,
        anchor="w",
    ).pack(side=tk.LEFT, anchor="n")

    return slider_block(
        row,
        var,
        from_,
        to,
        resolution,
        length=length,
        value_var=value_var,
        range_text=range_text,
    )


def ordered_pair_command(
    low_var: tk.Variable, high_var: tk.Variable
) -> Callable[..., None]:
    """Return the drag handler that keeps a two-ended range in order.

    The tool refuses a range whose minimum is not below its maximum, so the
    pair keeps itself ordered while the user drags: when the low thumb reaches
    the high one, the high variable follows instead of the pair inverting.

    Args:
        low_var: The low end's variable.
        high_var: The high end's variable, which follows the low one.

    Returns:
        A ``tk.Scale`` command suitable for both thumbs of the pair.
    """
    guard = [False]

    def _keep_ordered(*_args: object) -> None:
        """Carry the high end when the low end reaches it."""
        if guard[0]:
            return
        try:
            low = float(low_var.get())
            high = float(high_var.get())
        except (TypeError, ValueError, tk.TclError):
            return
        if low <= high:
            return
        guard[0] = True
        try:
            high_var.set(f"{low:g}")
        finally:
            guard[0] = False

    return _keep_ordered


def slider_pair_row(
    parent: tk.Misc,
    label: str,
    low_var: tk.Variable,
    high_var: tk.Variable,
    from_: float,
    to: float,
    resolution: float,
    label_width: int = 28,
    length: int = 110,
    low_to: float | None = None,
    high_from: float | None = None,
) -> tuple[tk.Scale, tk.Scale]:
    """Pack a two-ended numeric range as two sliders that cannot cross.

    Each thumb prints its own value above its track, the pair shares one range
    caption at the row's right, and dragging the low thumb up to the high one
    carries the high end along so the pair stays ordered.

    Args:
        parent: Container frame.
        label: Row label text (colon appended automatically).
        low_var: The low end's variable.
        high_var: The high end's variable.
        from_: Lowest selectable value on the low thumb.
        to: Highest selectable value on the high thumb.
        resolution: Step between selectable values.
        label_width: Character width reserved for the label.
        length: Track length of each slider in pixels.
        low_to: Highest value the low thumb may take, when the two ends have
            different limits (defaults to *to*).
        high_from: Lowest value the high thumb may take (defaults to *from_*).

    Returns:
        The ``(low, high)`` Scale pair.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=1)

    tk.Label(
        row,
        text=f"{label}:",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        width=label_width,
        anchor="w",
    ).pack(side=tk.LEFT, anchor="n")

    # Each thumb is a slider block of its own, so its value sits above its
    # track like every other slider; the pair prints one span at the row's
    # right instead of repeating it under both tracks.
    keep_ordered = ordered_pair_command(low_var, high_var)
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
    level_label(row, _range_text(from_, to), padx=(8, 0))
    return low, high


def _scale_kwargs(var: tk.Variable, from_: float, to: float) -> dict[str, Any]:
    """Return the Scale keywords shared by every row helper."""
    return {
        "from_": from_,
        "to": to,
        "orient": tk.HORIZONTAL,
        "variable": cast("tk.DoubleVar", var),
        "showvalue": False,
        "bg": styles.BG_WHITE,
        "fg": styles.FG_MAIN,
        "troughcolor": styles.BG_TROUGH,
        "highlightthickness": 0,
        "font": styles.FONT_CAPTION,
    }


def level_label(
    parent: tk.Misc,
    text: str,
    *,
    fg: str | None = None,
    padx: int | tuple[int, int] = 6,
) -> None:
    """Pack a caption level with a slider track, under the value line.

    A row whose tracks carry no caption of their own - the two-ended pair -
    still needs text (``"to"``, the shared span) level with the tracks rather
    than the value line, so this packs an empty line above it.

    Args:
        parent: The row the column packs into.
        text: The caption to print level with the track.
        fg: Text colour; the subdued caption colour when omitted.
        padx: Pack padding either side of the column.
    """
    column = tk.Frame(parent, bg=styles.BG_WHITE)
    column.pack(side=tk.LEFT, padx=padx)
    tk.Label(
        column,
        text=" ",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
    ).pack(anchor="w")
    tk.Label(
        column,
        text=text,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB if fg is None else fg,
        anchor="w",
    ).pack(anchor="w")


#: Attribute a choice slider carries its in-place updater under.
_CHOICE_UPDATER_ATTR = "_choice_slider_update"


def update_choice_slider(
    scale: tk.Scale,
    choices: Sequence[str],
    *,
    range_text: str = "",
) -> None:
    """Point an existing :func:`choice_slider_row` scale at new choices.

    The Scale keeps its widget identity: its ``to`` bound moves to the new
    list's last index, the caption is rewritten and the variable jumps to the
    first choice when its current value is not in the new list.  This is how a
    format-dependent quality row follows its format without destroying and
    rebuilding its widgets.

    Args:
        scale: The Scale :func:`choice_slider_row` returned.
        choices: The new labels, in display order; must not be empty.
        range_text: New span caption; empty derives one from the choices.

    Raises:
        ValueError: If *choices* is empty or *scale* was not built by
            :func:`choice_slider_row`.
    """
    updater = getattr(scale, _CHOICE_UPDATER_ATTR, None)
    if not callable(updater):
        raise ValueError(
            "update_choice_slider: scale was not built by choice_slider_row"
        )
    updater(choices, range_text)


def choice_slider_row(
    parent: tk.Misc,
    label: str,
    var: tk.StringVar,
    choices: Sequence[str],
    *,
    range_text: str = "",
    label_width: int = 28,
    length: int = 220,
) -> tk.Scale:
    """Pack a slider that snaps only to the values a drop-down offered.

    A numeric drop-down becomes a slider without changing what the setting can
    be: the scale moves over choice *indices*, and the variable keeps receiving
    one of the original label strings, so every reader of the variable is
    unchanged. The value is printed above the track and the span beside it.

    Args:
        parent: Container frame.
        label: Row label text (colon appended automatically).
        var: String variable that receives the chosen label.
        choices: The exact values the drop-down offered, in display order.
        range_text: Caption for the span, when the labels themselves do not
            name it (``"600 to 1200 px"``).
        label_width: Character width reserved for the label.
        length: Track length in pixels.

    Returns:
        The Scale.

    Raises:
        ValueError: If *choices* is empty.
    """
    if not choices:
        raise ValueError("choice_slider_row: choices must not be empty")
    choices_list = list(choices)

    def _match(value: str) -> int | None:
        """Return the index closest to *value*, or ``None`` if it is text."""
        text = value.strip()
        if text in choices_list:
            return choices_list.index(text)
        try:
            number = float(text)
        except (TypeError, ValueError):
            return None
        numeric: list[tuple[int, float]] = []
        for index, choice in enumerate(choices_list):
            try:
                numeric.append((index, abs(float(choice) - number)))
            except (TypeError, ValueError):
                continue
        if not numeric:
            return None
        return min(numeric, key=lambda pair: pair[1])[0]

    matched = _match(var.get())
    initial = 0 if matched is None else matched
    var.set(choices_list[initial])
    index_var = tk.IntVar(value=initial)

    def _from_var(*_trace: object) -> None:
        """Move the thumb when the variable changes from elsewhere."""
        index = _match(var.get())
        if index is not None and index != index_var.get():
            index_var.set(index)

    trace_id = var.trace_add("write", _from_var)

    def _on_move(raw_index: str) -> None:
        index = max(0, min(int(round(float(raw_index))), len(choices_list) - 1))
        if var.get() != choices_list[index]:
            var.set(choices_list[index])

    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=1)

    if label:
        tk.Label(
            row,
            text=f"{label}:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=label_width,
            anchor="w",
        ).pack(side=tk.LEFT, anchor="n")

    # The block prints the selected label above a track that moves over indices.
    scale = slider_block(
        row,
        index_var,
        0,
        len(choices_list) - 1,
        1,
        length=length,
        value_var=var,
        range_text=range_text or f"{choices_list[0]} to {choices_list[-1]}",
    )
    scale.configure(command=_on_move)

    range_label: tk.Label | None = None
    for child in scale.master.winfo_children():
        if isinstance(child, tk.Label):
            range_label = child
            break

    def _set_choices(new_choices: Sequence[str], new_range_text: str = "") -> None:
        """Retarget this slider at *new_choices* without new widgets."""
        if not new_choices:
            raise ValueError("choice_slider_row: choices must not be empty")
        choices_list[:] = list(new_choices)
        matched_index = _match(var.get())
        new_initial = 0 if matched_index is None else matched_index
        index_var.set(new_initial)
        var.set(choices_list[new_initial])
        scale.configure(to=len(choices_list) - 1)
        if range_label is not None:
            range_label.config(
                text=new_range_text or f"{choices_list[0]} to {choices_list[-1]}"
            )

    setattr(scale, _CHOICE_UPDATER_ATTR, _set_choices)

    def _drop_trace(_event: object = None) -> None:
        """Remove the write trace when the slider is rebuilt away."""
        try:
            var.trace_remove("write", trace_id)
        except tk.TclError:
            pass

    scale.bind("<Destroy>", _drop_trace, add="+")

    return scale


def discrete_slider_row(
    parent: tk.Frame,
    label: str,
    var: tk.StringVar,
    values: list[float],
    label_width: int = 28,
    value_format: str = "{:.1f}",
    length: int = 220,
) -> None:
    """Standard label + discrete-stop slider, value above and range right.

    Unlike slider_row(), which sweeps a continuous range at a fixed
    resolution, this snaps to an explicit list of allowed values that
    need not be evenly spaced (e.g. LUFS presets: -12, -14, -16, -18,
    -23). It formats the values and hands the row to
    :func:`choice_slider_row`, so a preset stop and a drop-down value share
    one index-based implementation. var is kept in sync with the formatted
    value string at the selected stop, so callers that already read var as a
    plain numeric string (e.g. float(var.get())) require no changes.

    Args:
        parent: Container frame.
        label: Row label text (colon appended automatically). Pass ""
            to omit the row label entirely, e.g. when the caller
            already renders its own heading above the row.
        var: StringVar holding the formatted value string (e.g.
            "-16.0"). Read once on build to select the initial stop —
            matched numerically against values, not by exact string,
            since Tcl's float-to-string conversion when var is set
            programmatically (e.g. from a CLI arg) is not guaranteed
            to match value_format's output. Updated on every drag.
        values: Non-empty list of allowed numeric values, in the order
            they should appear along the slider.
        label_width: Character width reserved for the label.
        value_format: Format spec applied to each value, both for
            display and for the string written back into var.
        length: Track length in pixels.

    Raises:
        AudioConfigurationError: If values is empty.
    """
    if not values:
        raise AudioConfigurationError("discrete_slider_row: values must not be empty")

    choice_slider_row(
        parent,
        label,
        var,
        [value_format.format(value) for value in values],
        range_text=_range_text(min(values), max(values)),
        label_width=label_width,
        length=length,
    )


def spec_parallel_row(
    parent: tk.Misc,
    parallel_spec: ParameterSpec,
    workers_spec: ParameterSpec,
    parallel_var: tk.BooleanVar,
    workers_var: tk.Variable,
    *,
    font: tuple[Any, ...],
    length: int = 220,
    pady: int | tuple[int, int] = (10, 0),
) -> tk.Scale:
    """Pack the shared Parallel Processing switch and Workers slider.

    Args:
        parent: Container widget.
        parallel_spec: Shared description of the parallel-processing switch.
        workers_spec: Shared description of the workers slider.
        parallel_var: BooleanVar the switch writes.
        workers_var: Numeric variable the workers slider writes.
        font: Font tuple for the switch and label.
        length: Track length of the workers slider in pixels.
        pady: Pack padding for the row.

    Returns:
        The workers Scale.
    """
    row = tk.Frame(parent, bg=styles.BG_WHITE)
    row.pack(fill="x", pady=pady)
    tk.Checkbutton(
        row,
        text=parallel_spec.label,
        variable=parallel_var,
        font=font,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        disabledforeground=styles.FG_SUB,
    ).pack(side=tk.LEFT)
    tk.Label(
        row,
        text=workers_spec.label,
        font=font,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        anchor="e",
    ).pack(side=tk.LEFT, padx=(12, 2), anchor="n")
    return slider_block(
        row,
        workers_var,
        float(workers_spec.minimum or 0),
        float(workers_spec.maximum or 0),
        1.0 if workers_spec.step is None else float(workers_spec.step),
        length=length,
    )


def trace_preferences(
    variables: Mapping[str, tk.Variable],
    savers: Mapping[str, Callable[[object], None]],
    *,
    owner: object | None = None,
    flag: str = "",
) -> None:
    """Save each shared parameter when the user changes it.

    Args:
        variables: Parameter key -> the variable bound to that surface's
            control.
        savers: Parameter key -> callable that persists that value.
        owner: Object that remembers whether the traces are already installed.
        flag: Attribute name marking that *owner* has been traced.
    """
    if owner is not None and flag:
        if getattr(owner, flag, False) is True:
            return
        setattr(owner, flag, True)
    for key, variable in variables.items():
        saver = savers[key]
        variable.trace_add(
            "write",
            lambda *_args, _v=variable, _s=saver: _s(_v.get()),
        )


def trace_object_preferences(
    target: object,
    variables: Mapping[str, str],
    savers: Mapping[str, Callable[[object], None]],
    *,
    flag: str,
) -> None:
    """Trace the variables named in *variables* on *target* through *savers*.

    Args:
        target: Window or card state that holds the Tk variables.
        variables: Parameter key -> attribute name on *target*.
        savers: Parameter key -> callable that persists that value.
        flag: Attribute name marking that *target* has been traced.
    """
    trace_preferences(
        {key: getattr(target, attr) for key, attr in variables.items()},
        savers,
        owner=target,
        flag=flag,
    )


def preference_tracer(
    variables: Mapping[str, str],
    savers: Mapping[str, Callable[[object], None]],
    *,
    flag: str,
) -> Callable[[object], None]:
    """Return a callable that traces *variables* on a window or card state.

    Args:
        variables: Parameter key -> attribute name on the target state.
        savers: Parameter key -> callable that persists that value.
        flag: Attribute name marking the target as traced.

    Returns:
        A callable that takes the window or card state and installs the
        idempotent preference traces.
    """

    def _install(target: object) -> None:
        trace_object_preferences(target, variables, savers, flag=flag)

    return _install
