"""
ui_common.py — Shared tab builders for Audio Suite tools.

Provides the standard Results, Processing, and Setup tab layouts used
across most tools, plus shared preset-management helpers. Tools with unique
requirements (ASX Extractor, ReplayGain, Album Art Sync) keep their own tab
implementations.

Changed in 4.1.0: ``cap_typed_workers`` takes ``write_back=False`` so a
run-start check can cap the run's count without writing a saved preference
(W3-5).
Changed in 4.1.0: ``BaseSetupFrame`` and ``add_recursive_row`` accept a
scope label override, so a live tool's scope switch takes its text from its
shared parameter spec (W3-6).

Changed in 3.4.0: re-exports ``update_choice_slider`` from ``ui_rows`` so the
Master Driver cards and tool setup panels share one in-place slider update.

Changed in 3.3.0: ``BaseSetupFrame`` packs the options every tab shares - the
*Include subfolders* switch and the preset row - above a tab's own settings,
so every Setup tab reads control strip, global options, local options, start
button.  It can also scroll its options (``scrollable_options``),
keeping the title, the run controls, the start button and the *Include
subfolders* switch visible however short the window is; the Restoration, Audio
Fingerprinter, Music Format Converter, Stem Separator and Duplicate Finder tabs
opt in.  ``ScrolledBody`` is that column, public so a tab that is not built on
the skeleton - the Audio Refinery's stage cards - can scroll the same way.

Changed in 3.2.0: ``AnalysisSetupFrame`` renders an optional *Include subfolders*
switch for a tool that takes the shared scan flag, and no switch at all for a
tool that does not (REC-2).

Usage in a tool's results_tab.py:
    from audio_suite_shared.ui_common import build_results_tab

    def build(parent, on_open_log, on_open_folder):
        return build_results_tab(
            parent, "BPM Analysis Complete!", on_open_log, on_open_folder)

Usage in a tool's processing_tab.py:
    from audio_suite_shared.ui_common import build_processing_tab

    def build(parent, slot_vars):
        return build_processing_tab(parent, slot_vars)

Changed in 1.4.0: adds ``cap_typed_workers``, the one place a typed Workers
count above the slot grid is capped and reported to the user (D66); an
unattended launch logs the clamp instead of showing a dialog (D70).

Changed in 1.4.1: the ``Returns:`` blocks of ``build_results_tab`` and
``build_processing_tab`` are literal blocks, so napoleon renders the widget
dictionaries instead of a broken definition list (backlog P2).

Changed in 2.0.0: ``path_row``'s parent annotation widens from ``tk.Frame`` to
``tk.Misc`` (type-only).  A ``LabelFrame`` is a valid master and every widget
``path_row`` builds accepts one, so the Stem Separator can put its output
picker inside a configuration group without an extra nesting frame.

Changed in 2.1.0: adds ``install_optional_dependency``, the one prompt-and-
progress flow a tool uses to install an optional extra (Demucs, RNNoise,
DPDFNet) at the moment a run first needs it.

Changed in 2.4.3: split into ``ui_tabs`` (Results/Processing tabs),
``ui_rows`` (row builders), ``ui_dialogs`` (``show_message``) and
``ui_presets`` (preset helpers); every moved name is re-exported here, so an
existing ``from audio_suite_shared.ui_common import ...`` is unchanged
(PLAN_2026-11-03_2.4.3_structure.md WP-9).

Changed in 3.5.1: ``GuideLink`` replaces explanatory captions with a link to
one guide section; ``BaseSetupFrame`` and ``AnalysisSetupFrame`` take the
tool's target key instead of repeating the old captions (Phase 1 of
PLAN_2026-12-16_ui_explanations_to_guides.md). The shared recursive link now
reads ``Guide: Include Subfolders``, and ``AnalysisSetupFrame`` accepts its
target key. Phase 4 adds target keys for the parallel row and the tool help
link so Key Detector and Mood Analyzer show section links instead of captions.
Follow-up adds the shared Quick Help section-index window used by SuiteApp and
CD Ripper. ``GuideLink`` uses ``styles.LINK`` so link text stays readable in
both themes.

Changed in 3.6.0: follows the explicit broadband engine picker and DPDFNet.
"""

import logging
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, cast

from . import styles
from .constants import cap_workers_to_slot_grid
from .guide_links import get_target, quick_help_targets
from .optional_deps import InstallOutcome, Requirement, ensure
from .ui_dialogs import show_message as show_message
from .ui_driver_controls import DriverControlsPanel
from .ui_presets import delete_preset_action as delete_preset_action
from .ui_presets import load_preset_names as load_preset_names
from .ui_presets import save_preset_dialog as save_preset_dialog
from .ui_rows import choice_slider_row as choice_slider_row
from .ui_rows import discrete_slider_row as discrete_slider_row
from .ui_rows import path_row as path_row
from .ui_rows import slider_pair_row as slider_pair_row
from .ui_rows import slider_row as slider_row
from .ui_rows import update_choice_slider as update_choice_slider
from .ui_tabs import _default_open_log as _default_open_log
from .ui_tabs import build_processing_tab as build_processing_tab
from .ui_tabs import build_results_tab as build_results_tab

_log = logging.getLogger(f"audio_suite.{__name__}")


class ScrolledBody(tk.Frame):
    """A vertical scrolling column for a Setup tab's own settings.

    The tab's title, run controls, preset row, start button and *Include
    subfolders* switch stay outside it, so they are visible however short the
    window is; only the tool's settings scroll.  The scrollbar hides itself
    while everything fits, so a tall display renders the tab exactly as a flat
    one.
    """

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, bg=styles.BG_WHITE)
        self.canvas = tk.Canvas(
            self, bg=styles.BG_WHITE, highlightthickness=0, borderwidth=0
        )
        self.scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self.canvas.yview
        )
        self.inner = tk.Frame(self.canvas, bg=styles.BG_WHITE)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side=tk.LEFT, fill="both", expand=True)
        self.inner.bind("<Configure>", self._sync_scrollregion)
        self.canvas.bind("<Configure>", self._fit_width)
        # The wheel goes to the widget under the pointer, so a binding on the
        # canvas alone would miss the labels inside it.  The window-level
        # handler scrolls only while the pointer is inside this column, which
        # leaves every other tab's wheel behaviour untouched.
        self.winfo_toplevel().bind("<MouseWheel>", self._on_wheel, add="+")

    def _sync_scrollregion(self, _event: object) -> None:
        """Keep the scrollable region as tall as the settings it holds."""
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self._update_scrollbar()

    def _fit_width(self, event: Any) -> None:
        """Match the inner frame to the canvas width so rows fill it."""
        self.canvas.itemconfigure(self._window, width=event.width)
        self._update_scrollbar()

    def _content_overflows(self) -> bool:
        """True while the settings are taller than the space they have."""
        region = self.canvas.bbox("all")
        return region is not None and region[3] > self.canvas.winfo_height()

    def _update_scrollbar(self) -> None:
        """Show the scrollbar only while there is something to scroll to."""
        needed = self._content_overflows()
        mapped = bool(self.scrollbar.winfo_ismapped())
        if needed and not mapped:
            self.scrollbar.pack(side=tk.RIGHT, fill="y")
        elif not needed and mapped:
            self.scrollbar.pack_forget()

    def _on_wheel(self, event: Any) -> None:
        """Scroll the settings when the wheel turns over this column."""
        if not self.winfo_ismapped() or not self._content_overflows():
            return
        widget: tk.Misc | None = self.winfo_containing(event.x_root, event.y_root)
        while widget is not None and widget is not self:
            widget = getattr(widget, "master", None)
        if widget is self:
            self.canvas.yview_scroll(int(-event.delta / 120), "units")


class GuideLink(tk.Button):
    """Flat one-line button that opens one guide section in the in-app reader.

    The button carries a stable target key from
    :data:`audio_suite_shared.guide_links.GUIDE_TARGETS`; it never builds a
    guide path or heading itself.  It has keyboard focus and opens on Return or
    Space, and it reads like a link rather than a second full-width button.
    """

    def __init__(
        self,
        parent: tk.Misc,
        target_key: str,
        *,
        text: str = "Guide",
        bg: str = styles.BG_WHITE,
        font: Any = None,
    ) -> None:
        """Build the link for *target_key*.

        Args:
            parent: Row or frame that owns the link.
            target_key: Stable key in ``GUIDE_TARGETS``.
            text: Button label; defaults to ``Guide``.
            bg: Background colour matching the row.
            font: Optional font override; defaults to the caption font.

        Raises:
            KeyError: If *target_key* is not registered.
        """
        get_target(target_key)
        self._target_key = target_key
        accent = styles.LINK
        super().__init__(
            parent,
            text=text,
            command=self._open_target,
            font=font or styles.FONT_CAPTION,
            bg=bg,
            fg=accent,
            activebackground=bg,
            activeforeground=accent,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=bg,
            highlightcolor=accent,
            padx=0,
            pady=0,
            cursor="hand2",
            takefocus=True,
        )
        self.bind("<Return>", lambda _event: self._open_target())

    @property
    def target_key(self) -> str:
        """Return the stable guide target key this link opens."""
        return self._target_key

    def _open_target(self) -> None:
        """Open the link's section in the shared reader."""
        from .guide_viewer import open_target

        open_target(self._target_key, parent=self.winfo_toplevel())


def open_quick_help(
    parent: tk.Misc,
    *,
    title: str,
    guide_file: str,
    open_help: Callable[[], None],
    open_glossary: Callable[[], None],
) -> tk.Toplevel:
    """Show a compact section index for *guide_file*.

    Args:
        parent: Tk parent window.
        title: Window title prefix.
        guide_file: Shipped guide filename.
        open_help: Callback to open the full guide.
        open_glossary: Callback to open the suite glossary.

    Returns:
        The opened Quick Help window.
    """
    window = tk.Toplevel(parent)
    window.title(f"{title} - Quick Help")
    window.geometry("620x400")
    window.configure(bg=styles.BG_WHITE)
    body = tk.Frame(window, bg=styles.BG_WHITE)
    body.pack(fill="both", expand=True, padx=12, pady=12)
    for label, target_key in quick_help_targets(guide_file):
        GuideLink(
            body,
            target_key,
            text=label,
            bg=styles.BG_WHITE,
            font=styles.FONT_BODY,
        ).pack(anchor="w", pady=2)
    buttons = tk.Frame(window, bg=styles.BG_WHITE)
    buttons.pack(fill="x", padx=12, pady=(0, 12))
    tk.Button(
        buttons,
        text="Full guide",
        command=open_help,
        font=styles.FONT_BODY,
    ).pack(side=tk.LEFT)
    tk.Button(
        buttons,
        text="Glossary",
        command=open_glossary,
        font=styles.FONT_BODY,
    ).pack(side=tk.LEFT, padx=(6, 0))
    tk.Button(
        buttons,
        text="Close",
        command=window.destroy,
        font=styles.FONT_BODY,
    ).pack(side=tk.RIGHT)
    return window


class BaseSetupFrame(tk.Frame):
    """Shared skeleton for tool Setup tabs.

    Renders the standard order — title, run-controls panel, the options every
    tab shares (the scope switch, then the preset row), tool-specific options,
    and start button — then packs itself to fill the parent. Subclasses
    implement ``_build_options()`` to emit tool-specific widgets and may
    override ``_layout()`` to reorder the additive stages.
    """

    def __init__(
        self,
        parent: tk.Frame,
        *,
        title: str,
        start_text: str,
        on_start: Callable[[], None],
        folder_path: tk.StringVar,
        run_mode: tk.StringVar,
        auto_start_var: tk.BooleanVar,
        auto_end_var: tk.BooleanVar,
        clear_logs_var: tk.BooleanVar | None = None,
        parallel_var: tk.BooleanVar | None = None,
        on_browse: Callable[[], None] | None = None,
        driver_locked: bool = False,
        preset_names: list[str] | None = None,
        preset_loader: Callable[[], list[str]] | None = None,
        on_save_preset: Callable[[str], None] | None = None,
        on_delete_preset: Callable[[str], None] | None = None,
        on_preset_selected: Callable[[str], None] | None = None,
        preset_row_always: bool = False,
        recursive_var: tk.BooleanVar | None = None,
        recursive_caption: str | None = None,
        recursive_label: str | None = None,
        recursive_target: str = "",
        browse_text: str = "Browse...",
        modes: tuple[str, ...] | None = None,
        include_controls_panel: bool = True,
        padx: int = 30,
        pady: int = 30,
        title_font: Any = styles.FONT_TITLE,
        title_pady: tuple[int, int] = (0, 20),
        start_side: str | None = "bottom",
        scrollable_options: bool = False,
    ) -> None:
        """Populate the shared Setup-tab skeleton.

        Args:
            parent:    The parent frame the tab is placed into.
            title:     Tool title label text.
            start_text: Text for the start button, e.g. "BEGIN BPM ANALYSIS".
            on_start:  Callback for the start button.
            folder_path: StringVar bound to the source directory entry.
            run_mode:  StringVar holding the run mode for the mode combobox.
            auto_start_var: BooleanVar mirroring the driver's Auto Start.
            auto_end_var: BooleanVar mirroring the driver's Auto End.
            clear_logs_var: Optional BooleanVar mirroring Clear Logs.
            parallel_var: Optional BooleanVar mirroring Parallel.
            on_browse: Optional callback for the Browse button.
            driver_locked: When True the run-controls panel is read-only.
            preset_names: List of preset names seeded into the preset combo.
            preset_loader: Callable returning preset names for refreshes
                where no explicit names are passed.
            on_save_preset: Callback invoked when a preset is saved; also
                gates whether the preset row is rendered at all.
            on_delete_preset: Callback invoked to delete a preset.
            on_preset_selected: Callback when a preset is picked.
            preset_row_always: Render the preset row even when on_save_preset
                is None (replaygain_analyzer renders it unconditionally).
            recursive_var: The run's *Include subfolders* variable; the switch
                renders above the tool's own settings when supplied, and no
                switch renders when None.
            recursive_caption: Optional literal caption beside the scope switch;
                None renders the shared Guide link when ``recursive_target`` is
                given, or the switch alone when it is not.
            recursive_label: Optional label override for the scope switch;
                None keeps the shared *Include subfolders* wording.
            recursive_target: Guide target key for the scope switch's shared
                explanation; the tool supplies its own key.
            browse_text: Text for the Browse button.
            modes: Custom mode labels for the run-controls panel; None keeps
                the panel's default ("Dry Run", "Live Update").
            include_controls_panel: False for tools without a controls panel.
            padx: Horizontal padding of the tab frame.
            pady: Vertical padding of the tab frame.
            title_font: Font for the title label.
            title_pady: Vertical padding applied to the title label.
            start_side: Pack side for the start button; "bottom" by default.
                Pass None to omit the side so the button packs after the
                preceding widgets (used by asx_extractor).
            scrollable_options: True to put the tool's settings in a scrolling
                column, so a tab taller than the window still reaches every
                setting.  The title, run controls, preset row, start button
                and *Include subfolders* switch stay fixed outside it.
        """
        super().__init__(parent, padx=padx, pady=pady, bg=styles.BG_WHITE)

        self._title = title
        self._start_text = start_text
        self._on_start = on_start
        self._folder_path = folder_path
        self._run_mode = run_mode
        self._auto_start_var = auto_start_var
        self._auto_end_var = auto_end_var
        self._clear_logs_var = clear_logs_var
        self._parallel_var = parallel_var
        self._on_browse = on_browse
        self._driver_locked = driver_locked
        self._preset_names = preset_names
        self._preset_loader = preset_loader
        self._on_save_preset = on_save_preset
        self._on_delete_preset = on_delete_preset
        self._on_preset_selected = on_preset_selected
        self._preset_row_always = preset_row_always
        self._recursive_var = recursive_var
        self._recursive_caption = recursive_caption
        self._recursive_label = recursive_label
        self._recursive_target = recursive_target
        self._browse_text = browse_text
        self._modes = modes
        self._include_controls_panel = include_controls_panel
        self._title_font = title_font
        self._title_pady = title_pady
        self._start_side = start_side
        self._scrollable_options = scrollable_options
        #: The frame a tool's own settings pack into: this tab unless the
        #: settings scroll, in which case the column's inner frame.
        self.options_target: tk.Misc = self
        #: The scrolling column, when the tab has one; the tests reach its
        #: canvas through here.
        self.scrolled_body: ScrolledBody | None = None

        # Public handles — populated by the additive build stages below.
        self.start_btn: tk.Button | None = None
        self.controls_panel: DriverControlsPanel | None = None
        self.preset_combo: ttk.Combobox | None = None

        self.pack(expand=True, fill="both")
        self._layout()

    # ── Template method ───────────────────────────────────────────────────

    def _layout(self) -> None:
        """Standard skeleton ordering. Override to reorder additive methods."""
        self._add_title()
        if self._include_controls_panel:
            self._add_controls_panel()
        self._add_global_options()
        self._add_options_and_start()

    def _add_global_options(self) -> None:
        """Pack the options every tab shares above the tool's own settings.

        The scan scope and the preset row are run-wide: a preset carries the
        scope, and the tool's settings sit below both, so every Setup tab reads
        the same way down the page.
        """
        if self._recursive_var is not None:
            self.add_recursive_row(
                self._recursive_var,
                self._recursive_caption,
                self._recursive_target,
                label=self._recursive_label,
            )
        self._add_preset_row()

    def _add_options_and_start(self) -> None:
        """Fill the space left under the fixed rows: options, then the button."""
        if not self._scrollable_options:
            self._build_options()
            self._add_start_button()
            return
        # Pack allocates in order, so the start strip is reserved before the
        # expanding column; otherwise the column would claim its space and push
        # the button off the tab.
        self._add_start_button()
        body = ScrolledBody(self)
        body.pack(fill="both", expand=True)
        self.scrolled_body = body
        self.options_target = body.inner
        self._build_options()

    def _build_options(self) -> None:
        """Per-tool hook; subclasses emit their tool-specific widgets here."""

    # ── Additive build stages ─────────────────────────────────────────────

    def _add_title(self) -> None:
        tk.Label(
            self,
            text=self._title,
            font=self._title_font,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(pady=self._title_pady)

    def _add_controls_panel(self) -> None:
        modes_kwargs: dict[str, Any] = {}
        if self._modes is not None:
            modes_kwargs["modes"] = self._modes
        panel = DriverControlsPanel(
            self,
            source_var=self._folder_path,
            mode_var=self._run_mode,
            auto_start_var=self._auto_start_var,
            auto_end_var=self._auto_end_var,
            clear_logs_var=self._clear_logs_var,
            parallel_var=self._parallel_var,
            on_browse=self._on_browse,
            browse_text=self._browse_text,
            **modes_kwargs,
        )
        panel.pack(fill="x", pady=(0, 15))
        panel.set_driven(self._driver_locked)
        self.controls_panel = panel

    def _add_preset_row(self) -> None:
        # The preset row renders only when the tool wires a save handler
        # (unless preset_row_always forces it, see replaygain_analyzer).
        on_save = self._on_save_preset
        if on_save is None and not self._preset_row_always:
            self.preset_combo = None
            return

        preset_frame = tk.Frame(self, bg=styles.BG_WHITE)
        preset_frame.pack(fill="x", pady=(0, 15))
        tk.Label(
            preset_frame,
            text="Presets:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(0, 5))

        # Parented to preset_frame so it packs inline with the label and
        # Save/Delete buttons; a combo parented to self packs at the frame's
        # left edge and detaches from the Presets row.
        combo = ttk.Combobox(
            preset_frame,
            state="readonly",
            font=styles.FONT_BODY,
            width=28,
        )
        combo["values"] = self._preset_names or []
        combo.pack(side=tk.LEFT, padx=(0, 5))
        self.preset_combo = combo

        on_selected = self._on_preset_selected

        def _on_preset_combo_select(_event: object) -> None:
            name = combo.get()
            if name and on_selected is not None:
                on_selected(name)

        combo.bind("<<ComboboxSelected>>", _on_preset_combo_select)

        on_delete = self._on_delete_preset
        tk.Button(
            preset_frame,
            text="Save",
            command=lambda: save_preset_dialog(combo, on_save),
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BODY,
            padx=8,
        ).pack(side=tk.LEFT, padx=(0, 3))
        tk.Button(
            preset_frame,
            text="Delete",
            command=lambda: delete_preset_action(combo, on_delete),
            bg="#cc5555",
            fg="white",
            font=styles.FONT_BODY,
            padx=8,
        ).pack(side=tk.LEFT)

    def _add_start_button(self) -> None:
        self.start_btn = tk.Button(
            self,
            text=self._start_text,
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            height=2,
            command=self._on_start,
        )
        pack_options: dict[str, Any] = {"fill": "x", "pady": 10}
        if self._start_side is not None:
            pack_options["side"] = self._start_side
        self.start_btn.pack(**pack_options)

    # ── Shared option helpers ─────────────────────────────────────────────

    def add_config_group(self, text: str) -> tk.LabelFrame:
        """Create a standard " Configuration " LabelFrame packed into the tab.

        Args:
            text: Panel title; rendered as " {text} ".

        Returns:
            The populated LabelFrame.
        """
        group = tk.LabelFrame(
            self.options_target,
            text=f" {text} ",
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            padx=15,
            pady=15,
        )
        group.pack(fill="x", pady=20)
        return group

    def add_parallel_row(
        self,
        parallel_mode: tk.BooleanVar,
        max_workers: tk.IntVar,
        caption: str = "",
        target: str = "",
    ) -> None:
        """Add the standard Parallel Processing / Workers row.

        Args:
            parallel_mode: BooleanVar toggling parallel worker usage.
            max_workers:   IntVar holding the worker count.
            caption:       Explanatory caption shown to the right.
            target:        Guide target key shown as a Guide link when
                *caption* is empty.
        """
        par_frame = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        par_frame.pack(fill="x", pady=(10, 0))
        tk.Checkbutton(
            par_frame,
            text="Parallel Processing",
            variable=parallel_mode,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)
        tk.Label(
            par_frame,
            text="Workers:",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=(12, 2))
        tk.Entry(
            par_frame,
            textvariable=max_workers,
            width=4,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)
        if caption:
            tk.Label(
                par_frame,
                text=caption,
                font=styles.FONT_CAPTION,
                bg=styles.BG_WHITE,
                fg=styles.FG_SUB,
            ).pack(side=tk.LEFT, padx=10)
        elif target:
            GuideLink(
                par_frame,
                target,
                text="Guide: Parallel Processing",
                bg=styles.BG_WHITE,
            ).pack(side=tk.LEFT, padx=10)

    def add_recursive_row(
        self,
        recursive_var: tk.BooleanVar,
        caption: str | None = None,
        target: str = "",
        *,
        label: str | None = None,
    ) -> None:
        """Add the standard *Include subfolders* switch.

        Args:
            recursive_var: BooleanVar holding the run's scan scope.
            caption:       Optional literal caption shown to the right.
            target:        Guide target key shown as a Guide link when
                *caption* is None; neither renders the switch alone.
            label:         Optional switch text; None keeps the shared
                *Include subfolders* wording.
        """
        # The scan scope is a run-level choice, so it stays outside the
        # scrolling settings column and is always visible (3.3.0).
        row = tk.Frame(self, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=(10, 0))
        scope_text = "Include subfolders" if label is None else label
        tk.Checkbutton(
            row,
            text=scope_text,
            variable=recursive_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activeforeground=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            selectcolor=styles.BG_WHITE,
        ).pack(side=tk.LEFT)
        if caption is not None:
            tk.Label(
                row,
                text=caption,
                font=styles.FONT_CAPTION,
                bg=styles.BG_WHITE,
                fg=styles.FG_SUB,
            ).pack(side=tk.LEFT, padx=10)
        elif target:
            GuideLink(
                row,
                target,
                text="Guide: Include Subfolders",
                bg=styles.BG_WHITE,
            ).pack(side=tk.LEFT, padx=10)

    # ── Public API ─────────────────────────────────────────────────────────

    def refresh_preset_list(self, names: list[str] | None = None) -> None:
        """Reload the preset combobox from names, the loader, or the ctor.

        Args:
            names: Explicit replacement list; when None the preset_loader
                is tried first and the constructor preset_names last. A
                current selection missing from the new values is cleared.
        """
        combo = self.preset_combo
        if combo is None:
            return
        if names is not None:
            values = names
        elif self._preset_loader is not None:
            values = self._preset_loader()
        else:
            values = self._preset_names or []
        combo["values"] = values
        if combo.get() not in values:
            combo.set("")

    def get_widgets(self) -> dict[str, Any]:
        """Return the common widget handles built for this tab.

        Keys for widgets that were not built are omitted (start_btn,
        controls_panel, preset_combo, refresh_preset_list).

        Returns:
            Mapping of widget key to the built widget or callable.
        """
        widgets: dict[str, Any] = {}
        if self.start_btn is not None:
            widgets["start_btn"] = self.start_btn
        if self.controls_panel is not None:
            widgets["controls_panel"] = self.controls_panel
        if self.preset_combo is not None:
            widgets["preset_combo"] = self.preset_combo
            widgets["refresh_preset_list"] = self.refresh_preset_list
        return widgets


class AnalysisSetupFrame(BaseSetupFrame):
    """Setup tab for the analyse-and-tag tools.

    Builds the shared *Include subfolders* switch above the tab's settings, the
    shared analysis-duration widget block, the optional Parallel Processing /
    Workers row with a Guide link, and an optional help Guide link. Only the
    labels, ranges, defaults and targets differ per tool — the geometry lives
    here once
    (iteration-7 B3: third shared-seam customer after noise/pop and
    key/mood file processors).

    Subclasses stay data-thin; tool-specific extras that don't fit the
    shared shape may still extend ``_build_options()``.
    """

    def __init__(
        self,
        parent: tk.Frame,
        *,
        analysis_duration: tk.IntVar,
        recursive_var: tk.BooleanVar | None = None,
        parallel_mode: tk.BooleanVar | None = None,
        max_workers: tk.IntVar | None = None,
        parallel_target: str = "",
        duration_target: str = "",
        recursive_target: str = "",
        help_target: str = "",
        help_target_text: str = "Guide",
        **kwargs: Any,
    ) -> None:
        """Populate the analysis Setup tab.

        Args:
            analysis_duration: IntVar bound to the duration Entry.
            recursive_var: BooleanVar bound to the *Include subfolders*
                switch; the switch is rendered only when this is supplied, so
                a tool that cannot scan sub-folders never shows one.
            parallel_mode: BooleanVar toggling parallel processing; the
                parallel row is rendered only when both this and
                ``max_workers`` are supplied.
            max_workers: IntVar holding the worker count.
            parallel_target: Guide target key for the parallel row; renders a
                Guide link when given.
            duration_target: Guide target key for the shared analysis-duration
                explanation; empty renders no link beside the entry.
            recursive_target: Guide target key for the shared *Include
                subfolders* explanation; empty renders the switch alone.
            help_target: Guide target key for a section link below the settings.
            help_target_text: Label for the help section link.
            **kwargs: Forwarded to :class:`BaseSetupFrame`.
        """
        self._analysis_duration = analysis_duration
        self._parallel_mode = parallel_mode
        self._max_workers = max_workers
        self._parallel_target = parallel_target
        self._duration_target = duration_target
        self._help_target = help_target
        self._help_target_text = help_target_text
        super().__init__(
            parent,
            recursive_var=recursive_var,
            recursive_caption=None,
            recursive_target=recursive_target,
            **kwargs,
        )

    def _add_analysis_duration(self) -> None:
        """The standard Analysis Duration label / entry / Guide link block."""
        tk.Label(
            self,
            text="Analysis Duration (seconds):",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(15, 0))
        tk.Entry(
            self,
            textvariable=self._analysis_duration,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
            width=10,
        ).pack(anchor="w", pady=5)
        if self._duration_target:
            GuideLink(self, self._duration_target, bg=styles.BG_WHITE).pack(anchor="w")

    def _build_options(self) -> None:
        """Duration block, optional parallel row, help block."""
        self._add_analysis_duration()

        if self._parallel_mode is not None and self._max_workers is not None:
            self.add_parallel_row(
                self._parallel_mode,
                self._max_workers,
                target=self._parallel_target,
            )

        if self._help_target:
            GuideLink(
                self,
                self._help_target,
                text=self._help_target_text,
                bg=styles.BG_WHITE,
            ).pack(anchor="w", pady=(20, 2))


def cap_typed_workers(
    max_workers: tk.IntVar,
    slot_vars: object,
    *,
    unattended: bool = False,
    write_back: bool = True,
) -> int:
    """Clamp a user-typed worker count to the slot grid and say so.

    The Workers entry is free text, so it can hold a value above the fixed
    number of slot displays.  The processor would then hand a slot index past
    the grid to the progress write and report every one of those files as an
    unexplained per-file error (see :func:`cap_workers_to_slot_grid`).

    Call this on the main thread before the run starts: it caps the value,
    reports the clamp once, and writes the capped count back into
    *max_workers* so the persisted setting and the next run agree with what
    actually ran.

    A modal dialog is right for a person clicking Start, but it blocks an
    unattended run forever: the Master Driver and ``--start`` launches have
    nobody to dismiss it.  With *unattended* set the same message goes to the
    log as a warning instead, and the capped value still wins.

    Args:
        max_workers: The typed worker-count variable.
        slot_vars: The slot display list (``_safe_slot_vars`` at run time).
        unattended: Suppress the modal warning and log it instead.  Set by
            callers for driver and auto-start launches.
        write_back: Write the capped count into *max_workers* so the
            persisted setting shows what ran.  Pass ``False`` when a run-start
            check must not change a saved preference.

    Returns:
        The worker count the run will use — never above ``len(slot_vars)``.
    """
    requested = max_workers.get()
    capped = cap_workers_to_slot_grid(requested, slot_vars)
    if capped == requested:
        return requested

    message = (
        f"This run has {capped} worker slots, so it will use {capped} "
        f"workers instead of {requested}."
    )
    if unattended:
        _log.warning("Workers limited: %s", message)
    else:
        messagebox.showwarning("Workers Limited", message)
    if write_back:
        max_workers.set(capped)
    return capped


def install_optional_dependency(
    parent: tk.Misc,
    requirement: Requirement,
    *,
    on_ready: Callable[[], None],
) -> None:
    """Install a tool's optional dependency on first use, then continue.

    The ML tools run on Demucs, RNNoise or DPDFNet, which live in the ``ml``
    extra.
    Making the user install that is a dead end for a non-technical audience —
    and it silently does nothing when the tool was started by a different
    interpreter than the one the packages were installed into.  So the tool
    installs what it needs, once, at the moment a run first needs it, and
    verifies the result by importing it in a fresh process before continuing.

    Everything here runs on the Tk thread except :func:`optional_deps.ensure`,
    which is a multi-minute download: it runs on a daemon worker and the
    outcome is marshalled back with ``after``.  A declined prompt simply leaves
    the run unstarted; a failed install reports why, so the dialog never says
    "not installed" without saying what went wrong.

    Args:
        parent: The window the prompt and progress dialog are transient to.
        requirement: The dependency to provide.
        on_ready: Called on the Tk thread once the dependency is importable.
    """
    answer = messagebox.askyesno(
        f"Install {requirement.label}?",
        f"{requirement.label} is needed for this run and is not installed yet.\n\n"
        f"It will be downloaded once (about {requirement.download_mb} MB) and "
        "then used straight away. Later runs start immediately.",
        parent=parent,
    )
    if not answer:
        _log.info("User declined the %s install", requirement.label)
        return

    window = tk.Toplevel(parent)
    window.title(f"Installing {requirement.label}")
    window.configure(bg=styles.BG_WHITE)
    window.resizable(False, False)
    # ``transient`` is typed for a window master while the prompt accepts any
    # widget; every caller passes the tool's own Tk root.
    window.transient(cast(Any, parent))
    tk.Label(
        window,
        text=f"Installing {requirement.label}",
        font=styles.FONT_TITLE,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
    ).pack(padx=30, pady=(22, 6))
    tk.Label(
        window,
        text="This can take several minutes. Leave this window open.",
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
    ).pack(padx=30)
    progress = ttk.Progressbar(window, mode="indeterminate", length=360)
    progress.pack(padx=30, pady=(16, 24))
    progress.start(12)
    window.grab_set()

    def _finish(outcome: InstallOutcome) -> None:
        if window.winfo_exists():
            progress.stop()
            window.grab_release()
            window.destroy()
        if outcome.ok:
            _log.info("%s", outcome.message)
            on_ready()
            return
        _log.error("Install failed: %s\n%s", outcome.message, outcome.detail)
        detail = f"\n\n{outcome.detail}" if outcome.detail else ""
        messagebox.showerror(
            f"{requirement.label} Could Not Be Installed",
            outcome.message + detail,
            parent=parent,
        )

    def _install() -> None:
        try:
            outcome = ensure(requirement)
        # Changed in 2.4.1: BLE001 triage (WP-7 of
        # PLAN_2026-11-03_2.4.1_stop_the_drift.md, D-31).
        # BLE001 boundary: becomes the outcome dialog
        except Exception as exc:  # noqa: BLE001  # pragma: no cover
            outcome = InstallOutcome(
                False, f"{requirement.label} could not be installed: {exc}"
            )
        parent.after(0, _finish, outcome)

    threading.Thread(
        target=_install,
        name=f"install-{requirement.module}",
        daemon=True,
    ).start()
