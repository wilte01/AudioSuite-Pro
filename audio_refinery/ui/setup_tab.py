"""
ui/setup_tab.py
Setup tab for Audio Refinery.

Displays seven collapsible stage panels in fixed pipeline order:
  1. Pop & Click Remover
  2. Silence Trimmer / Fader
  3. Noise Reduction
  4. Parametric EQ
  5. Dynamics
  6. Audio Enhancer
  7. Plugins (a collapsible card whose body is the chain list)
  8. Audio Normaliser

Each panel has:
  - A checkbox to enable/disable the stage
  - An expand/collapse toggle revealing that stage's full settings
  - Settings identical to those in the standalone program

Output Gain in the Enhancer panel is hidden when the Normaliser is active.

Changed in 4.1.0: the embedded REFINE tab keeps the three stage-mode
selectors (W5-1).  The Pop & Click Remover, Silence Trimmer / Fader and Audio
Normaliser panels build the same display-only rows as the standalone Setup
tab, and state["stage_mode_vars"] keeps all three variables alive with one
owner so each selector shows its default.

Changed in 4.1.0: both the standalone Setup tab and the embedded REFINE tab
build the SELECT ALL checkbox at the front of the Run Controls strip through
``attach_select_all_control``, bound to a host-supplied variable when one is
given.  Clearing SELECT ALL also clears Best Audio and every stage Auto box,
so no Auto option stays ticked behind the cleared stages; ticking SELECT ALL
again enables the seven stages but leaves Best Audio off.  The standalone
window's Clear Logs option is live unless the Master Driver launched the
window, which keeps it display-only there.

Changed in 3.0.0: the Setup tab carries the plugin chain panel (F-M1), built as
a collapsible card like every other stage so the tab keeps its previous height
until the chain editor is opened.

Changed in 3.2.0: the tab carries the scan's *Include subfolders* switch on an
optional ``recursive_var``, so the standalone window's saved choice and the
Master Driver's per-run default are one variable (REC-3).  A host that passes
none gets a variable started at ``DEFAULT_RECURSIVE_SCAN``.

Changed in 1.1.0: added the Sprint 1 effect controls to the enhancer
panel and fixed the Custom-mode sliders so they write back to
config.enhance_params (D24).

Changed in 2.6.0 (U-04): the Declick, Trim and Normalise panels write their
controls back into the stage params the way the enhancer panel already did.
Before, each panel bound a throwaway Tk variable, so moving REFINE's Click
Sensitivity, Trim Threshold or Target LUFS slider changed a value nobody read
and the run used the stored setting. The Normalise panel also gained the
standalone Audio Normalizer's true-peak ceiling, LRA target and lossless MP3
strategy, which have no other surface once the standalone window is gone.
Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 2.4.1: the enhancer panel's preset combobox values are built
with ``preset_text(preset)`` - the shared model's single display
accessor - instead of ``preset.value``, so an enum-base change cannot
rewrite a label. The rendered strings are unchanged (WP-0).

Changed in 2.7.0: the Dynamics panel exposes the compressor and limiter the
stage runs (F-S2). Its eight controls write the frozen settings objects the
pipeline renders, a refused value stays out of the config and is reported in
the panel, and ``state["dynamics_entries"]`` lets a preset or CLI launch show
the pair it restored.

Changed in 3.3.0: the Dynamics panel's eight controls are sliders bounded by
the ranges ``CompressorSettings`` and ``LimiterSettings`` enforce, each showing
its current value above the track and its accepted range to the right, and the
Normaliser's true-peak target is a slider for the same reason.  The EQ band's
Hz, dB and Q are sliders too, the frequency one on a log track so the low end
stays usable; a high-pass or low-pass band disables the gain and Q sliders.

Changed in 2.7.0: the Parametric EQ panel is a band table plus a response
curve (F-S1). The curve is drawn by ``dsp_eq.response_curve``, which measures
the very filters the pipeline renders, so the shape on screen cannot disagree
with the sound; every table edit writes the rack back into ``config.eq_params``
and a preset load reaches the same refresh through ``state["eq_refresh"]``.

Changed in 2.8.0: the Noise Reduction panel gains an engine choice - the STFT
gate or the RNNoise model - with the neural blend and the 16-bit acceptance.
All three controls write through one update function, and
``state["noise_widgets"]`` lets a preset or a Driver launch show the engine it
restored.
Changed in 3.6.0: DPDFNet joins as a third engine; the blend applies to both
neural engines, the 16-bit opt-in shows only for RNNoise, and
``noise_widgets["broadband"]`` and ``noise_widgets["hum_enabled"]`` expose the
noise switches so a restored setting or CLI launch shows what the run uses.
Changed in 3.5.1: inline stage explanations become Guide links to the Audio
Refinery guide, and compound checkbox labels keep only the control words
(PLAN_2026-12-16, Phase 3).
Changed in 3.7.0: field order follows dependencies - the trim panel's Trim by
choice precedes the silence and range fields, the EQ Add / Update and Remove
buttons follow the sliders they use, and the normaliser's Target selector
precedes the target fields (D43).
"""

from __future__ import annotations

import itertools
import logging
import math
import threading
import tkinter as tk
from queue import SimpleQueue
from tkinter import ttk
from typing import Any, Callable, Literal, cast

import numpy as np

import audio_enhancer.ui.setup_tab as enhancer_ui
import audio_normalizer.ui.setup_tab as normalise_ui
import pop_click_remover.ui.setup_tab as declick_ui
import silence_trimmer.ui.setup_tab as trim_ui
from audio_refinery.core.models import (
    AUTO_STAGES,
    REFINERY_STAGES,
    StageConfig,
    normalise_auto_stages,
)
from audio_suite_shared import styles, ui_common
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.dsp_dynamics import (
    COMP_MAX_ATTACK_MS,
    COMP_MAX_MAKEUP_DB,
    COMP_MAX_RATIO,
    COMP_MAX_RELEASE_MS,
    COMP_MIN_ATTACK_MS,
    COMP_MIN_RELEASE_MS,
    LIMIT_MAX_CEILING_DBTP,
    LIMIT_MAX_LOOKAHEAD_MS,
    LIMIT_MAX_RELEASE_MS,
    LIMIT_MIN_CEILING_DBTP,
    LIMIT_MIN_RELEASE_MS,
    CompressorSettings,
    LimiterSettings,
)
from audio_suite_shared.dsp_eq import (
    EQ_BAND_KINDS,
    EQ_DEFAULT_Q,
    EQ_FIXED_Q_KINDS,
    EQ_MAX_FREQ_HZ,
    EQ_MAX_GAIN_DB,
    EQ_MAX_Q,
    EQ_MIN_FREQ_HZ,
    EQ_MIN_Q,
    MAX_EQ_BANDS,
    EqBand,
    EqSettings,
    parse_band,
    response_curve,
)
from audio_suite_shared.dsp_models import (
    PRESETS,
    EnhancementParams,
    PresetName,
    preset_text,
)
from audio_suite_shared.event_pump import pump_events
from audio_suite_shared.exceptions import AudioConfigValueError
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_dialogs import show_text_window
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from noise_reduction.core.models import (
    DPDFNET_ENGINE,
    RNNOISE_ENGINE,
    SPECTRAL_ENGINE,
    normalise_broadband_engine,
)

logger = logging.getLogger(__name__)

_MODE_VAR_IDS = itertools.count()

#: The caption a stage's Auto box shows while it is ticked.  It says why the
#: manual entries below are disabled, so nobody has to deduce it.
_AUTO_CAPTION = "Auto supplies these for this stage; untick Auto to edit"


#: The disabled-state options the Auto lock themes when a control left them on
#: Tk's symbolic defaults, and the module constant each one takes.  Tk paints
#: ``SystemDisabledText`` and ``SystemButtonFace`` from the operating system in
#: *both* themes, so a locked field measured 1.13:1 on the accent fill, 2.04:1
#: on the dark body and 3.22:1 wherever the OS grey met a themed surface.
_LOCKED_DISABLED_OPTIONS: dict[str, str] = {
    "disabledforeground": "FG_SUB",
    "disabledbackground": "BG_READONLY",
}


def _symbolic_disabled_options(widget: tk.Misc) -> dict[str, str]:
    """The disabled options *widget* declares on a symbolic Tk colour.

    Only those options are replaced while the control is locked.  A widget that
    named its own colour keeps it: the accent-filled buttons name
    ``FG_ON_ACCENT_LOCKED``, because the OS grey cannot clear 4.5:1 on a
    saturated fill.
    """
    keys = widget.keys()
    symbolic: dict[str, str] = {}
    for option in _LOCKED_DISABLED_OPTIONS:
        if option not in keys:
            continue
        value = str(widget.cget(option))
        if value.startswith("System"):
            symbolic[option] = value
    return symbolic


def _set_widget_tree_state(
    widget: tk.Misc,
    disabled: bool,
    saved: dict[tk.Misc, tuple[str, dict[str, str]]],
    keep: "tuple[tk.Misc, ...]" = (),
) -> None:
    """Enable or disable every control below *widget*, recursively.

    Values stay in the widgets while they are disabled, so unticking Auto
    restores exactly the manual settings the user typed (contract rule A4).
    The state each control had before Auto locked it is recorded in *saved* and
    put back on untick, so a control the panel had deliberately disabled (the
    exact-trim range fields, for example) does not come back live.

    A control in *keep* is not part of the lock, and neither is anything below
    it: the Noise Reduction card's Analyse action measures what the stage
    would decide, so the Auto box that decides for that stage must not grey
    the one control that reports its choice.

    A control that left a disabled option symbolic is painted with the theme's
    own while it is locked and gets the symbolic name back on untick; see
    :data:`_LOCKED_DISABLED_OPTIONS`.

    Frames have no ``state`` option; a widget that refuses the option is
    skipped rather than treated as an error.
    """
    for child in widget.winfo_children():
        if disabled and child in keep:
            continue
        # ``Tk``'s stubs type ``configure`` per concrete class, and a Frame has
        # no ``state`` option at all - the runtime answers with TclError, which
        # is exactly the distinction this loop needs.
        configure = getattr(child, "configure", None)
        if configure is not None:
            try:
                if disabled:
                    if child not in saved:
                        saved[child] = (
                            str(child.cget("state")),
                            _symbolic_disabled_options(child),
                        )
                    _state, symbolic = saved[child]
                    configure(state="disabled")
                    themed = {
                        option: getattr(styles, constant)
                        for option, constant in _LOCKED_DISABLED_OPTIONS.items()
                        if option in symbolic
                    }
                    if themed:
                        configure(**themed)
                else:
                    state, symbolic = saved.pop(child, ("normal", {}))
                    configure(state=state)
                    if symbolic:
                        configure(**symbolic)
            except tk.TclError:
                pass
        _set_widget_tree_state(child, disabled, saved, keep)


def _sync_stage_auto(entry: dict[str, Any], on: bool) -> None:
    """Show the caption and lock the manual entries for one Auto stage."""
    entry["caption"].configure(text=_AUTO_CAPTION if on else "")
    body = entry.get("body")
    if body is None:
        return
    saved: dict[tk.Misc, tuple[str, dict[str, str]]] = entry.setdefault("states", {})
    if on:
        _set_widget_tree_state(body, True, saved, entry.get("keep_enabled", ()))
    elif saved:
        # Restore only what Auto locked: a panel that was already correct at
        # build time must not have its disabled controls re-enabled.  A kept
        # control was never locked, so it has nothing to restore.
        _set_widget_tree_state(body, False, saved)


def _apply_auto_stages(
    config: StageConfig,
    registry: dict[str, Any],
    stages: "Any",
) -> None:
    """The one function every Best Audio selection route calls.

    A CLI flag, a Driver argv, a restored settings file, a loaded preset and
    the checkbox itself all end here, so the window and the config cannot
    describe different runs (the pre-fill rule).

    Args:
        config: The run's configuration, whose ``auto_stages`` is written.
        registry: The build's widget registry.
        stages: The selection to store; validated and ordered by the model.
    """
    config.auto_stages = normalise_auto_stages(stages)
    for attr, entry in registry.items():
        if attr.startswith("_"):
            continue
        on = attr in config.auto_stages
        entry["var"].set(on)
        _sync_stage_auto(entry, bool(on))
    bulk = registry.get("_bulk_var")
    if bulk is not None:
        bulk.set(tuple(config.auto_stages) == tuple(AUTO_STAGES))


def attach_select_all_control(
    controls_panel: DriverControlsPanel,
    config: StageConfig,
    stage_vars: dict[str, Any],
    parent: tk.Misc,
    select_var: "tk.BooleanVar | None" = None,
    on_clear_auto: "Callable[[], None] | None" = None,
) -> "tuple[tk.BooleanVar, tk.Checkbutton, Callable[[], None]]":
    """Add SELECT ALL to the front of the Run Controls strip.

    Changed in 4.1.0: the standalone Setup tab and the Master Driver's REFINE
    tab share this one builder, so both windows offer the same control in the
    same place and it drives the same seven stage flags (``REFINERY_STAGES``)
    and config fields.  The checkbox stays in step with the individual stage
    boxes: unticking any stage clears it, and ticking the last stage sets it.
    Clearing SELECT ALL also calls *on_clear_auto*, which clears Best Audio and
    every stage Auto box so no Auto selection stays active behind cleared
    stages; ticking SELECT ALL again leaves Best Audio off.

    Args:
        controls_panel: The shared run-control strip to extend.
        config: The run configuration the stage flags are written to.
        stage_vars: The per-stage BooleanVars keyed by config attribute.
        parent: Owner for a variable created here when the host passes none.
        select_var: Optional host-owned variable to bind the checkbox to; the
            Master Driver passes its ``refinery_select_all_var`` so its
            startup guard and the checkbox read the same value.
        on_clear_auto: Optional callback run when SELECT ALL is cleared, used
            to clear Best Audio through the panel's one apply function.

    Returns:
        ``(select_var, checkbox, toggle)`` so the host stores them on its own
        state instead of attaching refinery attributes to the shared strip.
    """
    if select_var is None:
        all_on = all(bool(getattr(config, field)) for field, _name in REFINERY_STAGES)
        select_var = tk.BooleanVar(
            parent,
            value=all_on,
            name=f"_refinery_select_all_{next(_MODE_VAR_IDS)}",
        )

    syncing = [False]

    def _sync_select_all(*_args: Any) -> None:
        if syncing[0]:
            return
        present = [
            stage_vars[field] for field, _name in REFINERY_STAGES if field in stage_vars
        ]
        if not present:
            # A bare strip with no stage boxes cannot derive a state; leave the
            # checkbox where the click put it instead of flipping it to True.
            return
        all_on = all(bool(var.get()) for var in present)
        if bool(select_var.get()) != all_on:
            select_var.set(all_on)

    def _toggle_all() -> None:
        target = bool(select_var.get())
        syncing[0] = True
        try:
            for field, _name in REFINERY_STAGES:
                var = stage_vars.get(field)
                if var is not None and bool(var.get()) != target:
                    var.set(target)
                setattr(config, field, target)
        finally:
            syncing[0] = False
        if not target and on_clear_auto is not None:
            on_clear_auto()
        _sync_select_all()

    for field, _name in REFINERY_STAGES:
        var = stage_vars.get(field)
        if var is not None:
            var.trace_add("write", _sync_select_all)

    strip = controls_panel.control_strip
    # Make room at the front of the strip so SELECT ALL leads, matching the
    # Master Driver's shared control-strip ordering.
    for child in strip.winfo_children():
        if not isinstance(child, tk.Widget):
            continue
        info = child.grid_info()
        if not info:
            continue
        try:
            child.grid_configure(column=int(info["column"]) + 1)
        except (tk.TclError, ValueError):
            continue

    panel_bg = controls_panel.cget("bg")
    select_all_cb = tk.Checkbutton(
        strip,
        text="SELECT ALL",
        variable=select_var,
        command=_toggle_all,
        font=styles.FONT_BODY_B,
        bg=panel_bg,
        fg=styles.FG_MAIN,
        activeforeground=styles.FG_MAIN,
        activebackground=panel_bg,
        selectcolor=panel_bg,
    )
    select_all_cb.grid(row=0, column=0, sticky="w", padx=(0, 20))
    return select_var, select_all_cb, _toggle_all


#: Progress a slow read-only measurement reports, on the worker thread.
_Progress = Callable[[int, int, str], None]
#: A measurement: given the progress sink, it returns the report text.
_SlowWork = Callable[[_Progress], str]


class SlowActionRunner:
    """Run one slow read-only measurement off the Tk thread and report it.

    Both of the Setup tab's read-only actions decode audio on the Tk thread's
    behalf - the Best Audio preview pays one FFmpeg pass per file, and the noise
    analysis one decode - so each froze the window with no sign of work and the
    button looked dead.  The measurement now runs on a daemon thread that only
    posts to a queue, and ``event_pump.pump_events`` renders each item on the Tk
    thread (AGENTS.md, GUI Callback Contract: a raw worker never calls
    ``root.after``).

    While it runs the panel shows one short line - which file, and how many.
    The finished report then either opens in its own scrollable window (the
    preview, whose report is one line per file) or stays on that line (the noise
    analysis, whose report is one line and belongs in its stage card).
    """

    def __init__(
        self,
        root: tk.Misc,
        status_var: tk.StringVar,
        button: tk.Button | None,
        *,
        window: bool = True,
        title: str = "Best Audio preview",
    ) -> None:
        self._root = root
        self._status = status_var
        self._button = button
        self._opens_window = window
        self._title = title
        self._events: SimpleQueue[tuple[str, Any]] = SimpleQueue()
        self._thread: threading.Thread | None = None
        self._window: tk.Toplevel | None = None
        self._previous_state = "normal"
        self._total = 0
        self._measured = 0

    @property
    def is_running(self) -> bool:
        """Whether a measurement is still in flight."""
        return self._thread is not None and self._thread.is_alive()

    def start(self, work: _SlowWork) -> None:
        """Measure with *work* off the Tk thread, then show what it found.

        Args:
            work: Called on the worker thread with the progress sink.  It
                returns the report text and must not touch a widget.
        """
        if self.is_running:
            return
        self._total = 0
        self._measured = 0
        self._status.set("Measuring the first files\u2026")
        if self._button is not None:
            # Remember the state the host gave it: a control the stage's Auto
            # lock disabled must stay disabled when the measurement ends.
            self._previous_state = str(self._button.cget("state"))
            self._button.configure(state="disabled")
        # A fresh queue per run: nothing from an earlier run can reach a widget.
        self._events = SimpleQueue()
        self._thread = threading.Thread(target=self._run, args=(work,), daemon=True)
        self._thread.start()
        self._poll()

    def _run(self, work: _SlowWork) -> None:
        """Worker thread: measure, queue the news, never draw it."""

        def _progress(index: int, total: int, name: str) -> None:
            self._events.put(("progress", (index, total, name)))

        try:
            report = work(_progress)
        # A measurement that fails is a report line, not a crash: the window
        # must still come back with something to read.
        except Exception as exc:  # noqa: BLE001 - shown in the panel, not raised
            logger.error("Read-only measurement failed: %s", exc, exc_info=True)
            report = f"The measurement could not run: {exc}"
        self._events.put(("report", report))

    def _poll(self) -> None:
        """Tk thread: render what the worker queued, then re-arm while it runs."""
        pump_events(
            self._root,
            self._events,
            self._dispatch,
            is_running=lambda: self.is_running,
            next_tick=self._poll,
            is_active=self._is_active,
        )

    def _is_active(self) -> bool:
        """Whether this panel's window still exists, so a closed window stops."""
        try:
            return bool(self._root.winfo_exists())
        except tk.TclError:  # pragma: no cover - destroyed mid-poll
            return False

    def _dispatch(self, item: tuple[str, Any]) -> None:
        """Render one queued item on the Tk thread."""
        kind, payload = item
        if kind == "progress":
            index, total, name = payload
            self._total = total
            self._measured = index
            self._status.set(f"Measuring {index} of {total}: {name}\u2026")
            return

        report = str(payload)
        if self._button is not None:
            state = cast(
                "Literal['normal', 'active', 'disabled']", self._previous_state
            )
            self._button.configure(state=state)
        if not self._opens_window:
            # The noise analysis reports inside its own stage card, where the
            # user set the stage up; a window would move it away from there.
            self._status.set(report)
            return
        if self._measured:
            self._status.set(
                f"Preview complete: {self._total} file(s) measured. "
                "The preview window shows the decisions."
            )
            self._show_report(report)
            return
        # Nothing was measured, so the text is the panel's own prompt and fits
        # on the status line.
        self._status.set(report)

    def _show_report(self, report: str) -> None:
        """Show *report* in a window, replacing the one a past preview opened."""
        if self._window is not None:
            try:
                self._window.destroy()
            except tk.TclError:  # pragma: no cover - the user closed it already
                pass
        self._window = show_text_window(self._root, self._title, report)


def build(
    parent: tk.Frame,
    source_path: tk.StringVar,
    output_path: "tk.StringVar | None",
    config: StageConfig,
    on_browse_src: Callable[..., Any],
    on_browse_out: Callable[..., Any],
    on_start: Callable[..., Any],
    on_reset: Callable[..., Any],
    embedded: bool = False,
    after_paths: "Callable[..., Any] | None" = None,
    after_stages: "Callable[..., Any] | None" = None,
    preset_names: "list[str] | None" = None,
    on_save_preset: "Callable[[str], None] | None" = None,
    on_delete_preset: "Callable[[str], None] | None" = None,
    on_preset_selected: "Callable[[str], None] | None" = None,
    auto_start_var: "tk.BooleanVar | None" = None,
    auto_end_var: "tk.BooleanVar | None" = None,
    clear_logs_var: "tk.BooleanVar | None" = None,
    parallel_var: "tk.BooleanVar | None" = None,
    driver_locked: bool = False,
    mode_var: "tk.StringVar | None" = None,
    recursive_var: "tk.BooleanVar | None" = None,
    select_all_var: "tk.BooleanVar | None" = None,
    on_analyse_noise: "Callable[[], None] | None" = None,
    on_preview_best_audio: "Callable[[], None] | None" = None,
) -> dict[str, Any]:
    """Populate the Setup tab.

    Args:
        parent: The tab Frame to populate.
        source_path: StringVar bound to the source directory entry.
        output_path: Optional StringVar for the output directory.
        config: Pipeline stage configuration.
        on_browse_src: Callback for the source Browse button.
        on_browse_out: Callback for the output Browse button.
        on_start: Callback for the Start button.
        on_reset: Callback for the Reset Progress button.
        on_analyse_noise: Callback for the Noise Reduction panel's read-only
            Analyse action; ``None`` leaves the button disabled.
        on_preview_best_audio: Callback for the Best Audio panel's read-only
            Preview action; ``None`` leaves the button disabled.
        embedded: When True, hide the title and subtitle labels.
        after_paths: Optional callback injected after path rows.
        after_stages: Optional callback injected after stage panels.
        preset_names: Optional list of saved preset names.
        on_save_preset: Optional callback to save a preset.
        on_delete_preset: Optional callback to delete a preset.
        on_preset_selected: Optional callback when a preset is selected.
        auto_start_var: Mirrors the driver's Auto Start (display only).
        auto_end_var: Mirrors the driver's Auto End.
        clear_logs_var: Mirrors the driver's Clear Logs (display only).
        parallel_var: Mirrors the driver's Parallel option (display only).
        driver_locked: True after a Master Driver launch — locks the
            Run Controls panel to the inherited values.
        mode_var: Optional StringVar bound to the panel's Mode combo. If
            omitted a default ``"Dry Run"`` var is created and kept alive
            for the panel's lifetime. Callers (Master Driver, standalone
            app) should pass their persistent run-mode var so the value
            always displays and reflects the real execution mode.
        recursive_var: Optional BooleanVar bound to the *Include subfolders*
            switch. Omitted, the tab builds its own, started at
            ``DEFAULT_RECURSIVE_SCAN``. Hosts pass theirs so the standalone
            window's saved choice and the Master Driver's per-run default are
            the one value this checkbox and the run both read.
        select_all_var: Optional BooleanVar bound to the *SELECT ALL* checkbox
            at the front of the Run Controls strip. Omitted, the tab builds
            its own with the saved stages' value; the Master Driver passes its
            ``refinery_select_all_var``.

    Returns:
        Dict with keys: start_btn, reset_btn, controls_panel, state_dict.
    """
    # Changed in 3.0.0: the plugin panel is a collapsible card like every other
    # stage, so it adds one header row when closed and the tab keeps the height
    # it had before F-M1 (order-of-work #3 follow-up).
    frame = tk.Frame(parent, padx=24, pady=16, bg=styles.BG_WHITE)
    frame.pack(expand=True, fill="both")

    if not embedded:
        tk.Label(
            frame,
            text="Audio Refinery",
            font=styles.FONT_TITLE,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
        ).pack(pady=(0, 4))

        GuideLink(
            frame,
            "audio_refinery.overview.stage_order",
            text="Guide: Stage order",
            bg=styles.BG_WHITE,
        ).pack(pady=(0, 12))

    _state: dict[str, Any] = {"frame": frame}

    # ── Presets ───────────────────────────────────────────────────────────────
    if on_save_preset is not None:
        preset_row = tk.Frame(frame, bg=styles.BG_WHITE)
        preset_row.pack(fill="x", pady=(0, 8))
        tk.Label(
            preset_row,
            text="Presets:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(0, 5))

        def _refresh_preset_list(names: list[str]) -> None:
            _state["preset_combo"]["values"] = names

        _state["refresh_preset_list"] = _refresh_preset_list

        _state["preset_combo"] = ttk.Combobox(
            preset_row,
            state="readonly",
            font=styles.FONT_BODY,
            width=28,
        )
        _state["preset_combo"]["values"] = preset_names or []
        _state["preset_combo"].pack(side=tk.LEFT, padx=(0, 5))

        def _on_preset_select(_event: object = None) -> None:
            name = _state["preset_combo"].get()
            if name and on_preset_selected:
                on_preset_selected(name)

        _state["preset_combo"].bind("<<ComboboxSelected>>", _on_preset_select)

        tk.Button(
            preset_row,
            text="Save",
            command=lambda: _save_preset_dialog(_state["preset_combo"], on_save_preset),
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BODY,
            padx=8,
        ).pack(side=tk.LEFT, padx=(0, 3))

        tk.Button(
            preset_row,
            text="Delete",
            command=lambda: _delete_preset_action(
                _state["preset_combo"], on_delete_preset
            ),
            bg="#cc5555",
            fg="white",
            font=styles.FONT_BODY,
            padx=8,
        ).pack(side=tk.LEFT)

    # ── Run Controls panel (mirrors the Master Driver control strip) ──────
    if mode_var is None:
        # Keep the default mode var alive for the panel's lifetime — a bare
        # inline StringVar would otherwise be garbage-collected, destroying
        # its Tcl variable and leaving the Mode combobox blank.  The name is
        # pinned so a shared Tk root (used by tests) cannot recycle the
        # variable's Tcl name underneath the panel.
        mode_var = tk.StringVar(
            parent, value="Dry Run", name=f"_refinery_mode_{next(_MODE_VAR_IDS)}"
        )
        _state["mode_var"] = mode_var
    controls_panel = DriverControlsPanel(
        frame,
        source_var=source_path,
        mode_var=mode_var,
        auto_start_var=auto_start_var or tk.BooleanVar(value=False),
        auto_end_var=auto_end_var or tk.BooleanVar(value=False),
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse_src,
    )
    controls_panel.pack(fill="x", pady=(0, 15))
    controls_panel.set_driven(driver_locked)
    # Changed in 4.1.0: Clear Logs is a real standalone action (it removes the
    # previous run's report before this run starts), so the option is live in
    # the standalone window and the embedded REFINE tab.  A window launched by
    # the Master Driver stays locked: that run's cleanup belongs to the driver.
    if not driver_locked:
        controls_panel.clear_logs_btn.config(state="normal")

    _state["controls_panel"] = controls_panel

    # ── Scan scope (3.2.0) ────────────────────────────────────────────────────
    # Changed in 3.3.0: one switch for the scan, bound to the host's variable so
    # the standalone window (its saved choice) and the Master Driver (its own
    # per-run default) share one checkbox.  It is a run-wide option, so it packs
    # directly under the control strip, above the path rows and stage cards.
    if recursive_var is None:
        recursive_var = tk.BooleanVar(
            parent,
            value=DEFAULT_RECURSIVE_SCAN,
            name=f"_refinery_scope_{next(_MODE_VAR_IDS)}",
        )
        _state["recursive_var"] = recursive_var
    _state["recursive"] = recursive_var
    scope_row = tk.Frame(frame, bg=styles.BG_WHITE)
    scope_row.pack(fill="x", pady=(8, 0))
    tk.Checkbutton(
        scope_row,
        text="Include subfolders",
        variable=recursive_var,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        anchor="w",
    ).pack(side=tk.LEFT)
    GuideLink(
        scope_row,
        "audio_refinery.setup.subfolders",
        text="Guide: Include Subfolders",
        bg=styles.BG_WHITE,
    ).pack(side=tk.LEFT, padx=(12, 0))

    # Output path (only add if provided)
    if output_path is not None:
        ui_common.path_row(
            frame, "Output folder (blank = in-place):", output_path, on_browse_out
        )

    # ── Optional injected widgets ──────────────────────────────────────────────
    if after_paths is not None:
        after_paths(frame)

    # ── Best Audio (2.9.0) ────────────────────────────────────────────────────
    # One stored representation: this checkbox and every --auto-stage flag
    # resolve to ``config.auto_stages``, and its state is computed from that
    # list on every change, never held separately (D-02).
    auto_registry: dict[str, Any] = {"_bulk_var": tk.BooleanVar(value=False)}
    _state["auto_registry"] = auto_registry
    bulk_var = auto_registry["_bulk_var"]

    auto_row = tk.Frame(frame, bg=styles.BG_WHITE)
    auto_row.pack(fill="x", pady=(8, 0))

    def _on_bulk_toggle() -> None:
        _apply_auto_stages(config, auto_registry, AUTO_STAGES if bulk_var.get() else ())

    tk.Checkbutton(
        auto_row,
        text="Best Audio - measure each file and let the ticked stages choose",
        variable=bulk_var,
        command=_on_bulk_toggle,
        font=styles.FONT_BODY,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        activebackground=styles.BG_WHITE,
        activeforeground=styles.FG_MAIN,
        selectcolor=styles.BG_WHITE,
        anchor="w",
    ).pack(side=tk.LEFT)

    GuideLink(
        auto_row,
        "audio_refinery.best_audio",
        text="Guide: Best Audio",
        bg=styles.BG_WHITE,
    ).pack(side=tk.LEFT, padx=(12, 0))

    # Changed in 2.9.0: a read-only preview, the shape the Noise panel's
    # Analyse action already established.  It measures and reports; it starts
    # no run and writes nothing.
    preview_btn = tk.Button(
        auto_row,
        text="Preview decisions",
        command=on_preview_best_audio or (lambda: None),
        bg=styles.BG_LIGHT,
        fg=styles.FG_MAIN,
        activebackground=styles.BG_LIGHT,
        activeforeground=styles.FG_MAIN,
        # Disabled when the host passes no action, so its disabled text needs a
        # themed colour like every other state (the Analyse button's rule).
        disabledforeground=styles.FG_SUB,
        font=styles.FONT_CAPTION,
        padx=8,
        relief="flat",
    )
    preview_btn.pack(side=tk.RIGHT)
    if on_preview_best_audio is None:
        preview_btn.configure(state="disabled")

    # Changed in 3.4.0: the report slot is the variable its label shows, the
    # shape the Noise panel's Analyse action already uses.  It was a Label, so
    # every host that wrote the report with ``.set()`` raised AttributeError and
    # the preview showed nothing anywhere.
    auto_result_var = tk.StringVar(
        parent, value="", name=f"_refinery_auto_result_{next(_MODE_VAR_IDS)}"
    )
    tk.Label(
        frame,
        textvariable=auto_result_var,
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
        anchor="w",
        justify="left",
        wraplength=760,
    ).pack(fill="x", pady=(2, 0))
    _state["auto_result"] = auto_result_var

    # Changed in 3.4.0: the slow measurement runs off the Tk thread and its
    # report opens in a window of its own, so this status line stays one line
    # and the stage cards are not squeezed under a wall of text.  A host starts
    # it from its own action through ``_state["preview_runner"]``.
    _state["preview_runner"] = SlowActionRunner(
        frame.winfo_toplevel(), auto_result_var, preview_btn
    )

    _state["apply_auto_stages"] = lambda stages: _apply_auto_stages(
        config, auto_registry, stages
    )

    # ── Stage panels ──────────────────────────────────────────────────────────
    # Changed in 3.3.0: the eight stage cards scroll.  At the shipped 850x950
    # window they asked for 476 px below 396 px of title, paths, controls and
    # scope rows, so the BEGIN REFINERY button was packed but never mapped.
    # The launch row is reserved first and the cards sit in a column of their
    # own, so a shorter window shrinks the cards rather than hiding the button.
    btn_frame = tk.Frame(frame, bg=styles.BG_WHITE)
    btn_frame.pack(side=tk.BOTTOM, fill="x", pady=(12, 0))

    stages_scroller = ui_common.ScrolledBody(frame)
    stages_scroller.pack(fill="both", expand=True, pady=(10, 0))
    stages_scroller.canvas.configure(height=300)
    _state["stages_scroller"] = stages_scroller
    stages_frame = stages_scroller.inner

    # Keep a reference to the enhancer output_gain row so we can show/hide it

    # Store BooleanVar references for SELECT ALL functionality
    stage_vars: dict[str, Any] = {}
    stage_mode_vars: dict[str, tk.StringVar] = {}
    _state["stage_mode_vars"] = stage_mode_vars

    _build_declick_panel(
        stages_frame,
        config,
        stage_mode_vars,
        stage_vars,
        auto_registry=auto_registry,
    )
    _state["trim_widgets"] = _build_trim_panel(
        stages_frame,
        config,
        stage_mode_vars,
        stage_vars,
        auto_registry=auto_registry,
    )
    _state["noise_widgets"] = _build_noise_reduction_panel(
        stages_frame,
        config,
        embedded,
        stage_vars,
        on_analyse_noise,
        auto_registry=auto_registry,
    )
    # Changed in 3.4.0: the noise analysis runs off the Tk thread too, and its
    # one-line report stays in the stage card that asked for it.
    noise_widgets = _state["noise_widgets"]
    _state["noise_runner"] = SlowActionRunner(
        frame.winfo_toplevel(),
        noise_widgets["analyse_result"],
        noise_widgets["analyse"],
        window=False,
    )
    _build_eq_panel(
        stages_frame, config, _state, stage_vars, auto_registry=auto_registry
    )
    _build_dynamics_panel(
        stages_frame, config, _state, stage_vars, auto_registry=auto_registry
    )
    _build_enhance_panel(
        stages_frame, config, _state, stage_vars, auto_registry=auto_registry
    )
    # Changed in 3.0.0: the plugin chain card (F-M1), after Audio Enhancer -
    # that is where the pipeline renders the chain (the tone stages run first).
    # It is not a ``_stage_panel``: the chain is a list, not a boolean toggle,
    # so its card owns its own enable/disable story (``config.plugins``
    # emptiness) and shows it in the header summary.
    from .plugins_panel import build as _build_plugins_panel

    _state["plugins_panel"] = _build_plugins_panel(stages_frame, config)
    _build_normalise_panel(
        stages_frame,
        config,
        _state,
        stage_mode_vars,
        stage_vars,
        auto_registry=auto_registry,
    )

    # Store stage_vars in the main state for access by Master Driver
    _state["stage_vars"] = stage_vars
    _select_all_var, _select_all_cb, _select_all_toggle = attach_select_all_control(
        controls_panel,
        config,
        stage_vars,
        parent,
        select_all_var,
        on_clear_auto=lambda: _apply_auto_stages(config, auto_registry, ()),
    )
    _state["select_all_var"] = _select_all_var
    _state["select_all_cb"] = _select_all_cb
    _state["select_all_toggle"] = _select_all_toggle

    # A settings file or a preset may already carry a selection, and the panels
    # built their boxes from it; this normalises the widgets to the one list.
    _apply_auto_stages(config, auto_registry, config.auto_stages)

    # Wire up the Output Gain visibility toggle after both panels exist
    def _update_output_gain_visibility(*_args: Any) -> None:
        panel = _state.get("dsp_panel")
        if panel is None:
            return
        # The pipeline already zeroes output gain when the Normaliser runs; the
        # row is hidden so the UI does not offer a control that has no effect.
        panel.set_field_visible("output_gain_db", not config.normalise)

    # Trigger on normalise checkbox change
    _state["normalise_toggle_cb"] = _update_output_gain_visibility
    _update_output_gain_visibility()

    # Call after_stages callback if provided
    if after_stages is not None:
        after_stages(frame)

    # ── Bottom buttons ────────────────────────────────────────────────────────
    # Changed in 3.3.0: the frame itself is packed above, before the expanding
    # stage column, so the button keeps its height however short the window is.
    reset_btn = tk.Button(
        btn_frame,
        text="Reset Progress",
        bg=styles.BG_LIGHT,
        fg=styles.FG_MAIN,
        font=styles.FONT_BUTTON,
        command=on_reset,
    )
    reset_btn.pack(side=tk.LEFT)

    start_btn = tk.Button(
        btn_frame,
        text="BEGIN REFINERY",
        bg=styles.get_main(),
        fg="white",
        font=styles.FONT_BUTTON,
        height=2,
        command=on_start,
    )
    start_btn.pack(side=tk.RIGHT, fill="x", expand=True, padx=(8, 0))

    return {
        "start_btn": start_btn,
        "reset_btn": reset_btn,
        "controls_panel": controls_panel,
        **_state,
    }


# ── Preset helpers ───────────────────────────────────────────────────────────


def _save_preset_dialog(
    combo: ttk.Combobox,
    on_save: "Callable[[str], None]",
) -> None:
    dialog = tk.Toplevel()
    dialog.title("Save Preset")
    dialog.geometry("350x150+400+300")
    dialog.transient()
    dialog.grab_set()
    tk.Label(dialog, text="Preset Name:", font=styles.FONT_BODY).pack(pady=(15, 5))
    name_var = tk.StringVar()
    entry = tk.Entry(dialog, textvariable=name_var, font=styles.FONT_BODY, width=40)
    entry.pack(padx=20, pady=5)
    entry.focus_set()

    def _do_save() -> None:
        name = name_var.get().strip()
        if name:
            on_save(name)
            combo.set(name)
        dialog.destroy()

    entry.bind("<Return>", lambda e: _do_save())
    tk.Button(
        dialog,
        text="Save",
        command=_do_save,
        bg=styles.get_main(),
        fg="white",
        font=styles.FONT_BUTTON,
    ).pack(pady=10)


def _delete_preset_action(
    combo: ttk.Combobox,
    on_delete: "Callable[[str], None] | None",
) -> None:
    name = combo.get()
    if name and on_delete is not None:
        from tkinter import messagebox

        if messagebox.askyesno("Delete Preset", f'Delete preset "{name}"?'):
            on_delete(name)
            combo.set("")


# ── Stage panel builders ──────────────────────────────────────────────────────

#: The two normalisation strategies, labelled for the panel.  Keys are the
#: values ``NormaliseParams.mode`` stores; the labels are what a user picks.
_NORMALISE_MODE_LABELS: dict[str, str] = {
    "normalise": "Normalise (FFmpeg loudnorm)",
    "lossless": "Lossless (MP3 global gain)",
}
_NORMALISE_MODE_VALUES: dict[str, str] = {
    label: mode for mode, label in _NORMALISE_MODE_LABELS.items()
}

#: The two normalisation targets, labelled for the panel (F-E2).  Keys are the
#: values ``NormaliseParams.target_mode`` stores; the labels are what a user
#: picks.  ``mode`` above is a different question - how the gain is applied.
_NORMALISE_TARGET_LABELS: dict[str, str] = {
    "lufs": "Playlist loudness (LUFS)",
    "peak": "Peak (dBTP)",
}
_NORMALISE_TARGET_VALUES: dict[str, str] = {
    label: mode for mode, label in _NORMALISE_TARGET_LABELS.items()
}


def _build_declick_panel(
    parent: tk.Frame,
    config: StageConfig,
    stage_mode_vars: dict[str, tk.StringVar],
    stage_vars: dict[str, Any] | None = None,
    auto_registry: dict[str, Any] | None = None,
) -> None:
    """Build the Pop & Click Remover panel and keep its mode variable."""
    p = config.declick_params
    run_mode = tk.StringVar(
        parent,
        value="Live Update",
        name=f"_refinery_declick_mode_{next(_MODE_VAR_IDS)}",
    )
    stage_mode_vars["declick"] = run_mode

    # The panel's widgets own these variables, so they are traced back into the
    # stage params — a copied value would leave the slider controlling nothing.
    sensitivity_var = tk.DoubleVar(value=p.sensitivity)
    width_var = tk.IntVar(value=p.max_width_ms)

    def _write_back(*_trace: Any) -> None:
        p.sensitivity = round(float(sensitivity_var.get()), 2)
        p.max_width_ms = int(width_var.get())

    sensitivity_var.trace_add("write", _write_back)
    width_var.trace_add("write", _write_back)

    _stage_panel(
        parent,
        "Pop & Click Remover",
        config,
        "declick",
        [],
        lambda body: declick_ui.build_config_panel(
            body,
            run_mode,
            sensitivity_var,
            width_var,
        ),
        stage_vars=stage_vars,
        auto_registry=auto_registry,
    )


def _optional_int(text: str) -> int | None:
    """Parse a millisecond entry; an empty or partial field reads as unset."""
    stripped = text.strip()
    if not stripped:
        return None
    try:
        return int(stripped)
    except ValueError:
        return None


def _build_trim_panel(
    parent: tk.Frame,
    config: StageConfig,
    stage_mode_vars: dict[str, tk.StringVar],
    stage_vars: dict[str, Any] | None = None,
    auto_registry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the Trim panel, returning the variables a caller can re-sync.

    The panel offers the stage's two modes: trimming detected silence (the
    behaviour it always had) or keeping an exact millisecond range (F-E3).
    """
    p = config.trim_params
    run_mode = tk.StringVar(
        parent,
        value="Live Update",
        name=f"_refinery_trim_mode_{next(_MODE_VAR_IDS)}",
    )
    stage_mode_vars["trim"] = run_mode

    threshold_var = tk.IntVar(value=p.threshold)
    fade_var = tk.BooleanVar(value=p.apply_fade)
    fade_in_var = tk.IntVar(value=p.fade_in_ms)
    fade_out_var = tk.IntVar(value=p.fade_out_ms)

    def _write_back(*_trace: Any) -> None:
        p.threshold = int(threshold_var.get())
        p.apply_fade = bool(fade_var.get())
        p.fade_in_ms = int(fade_in_var.get())
        p.fade_out_ms = int(fade_out_var.get())

    for _var in (threshold_var, fade_var, fade_in_var, fade_out_var):
        _var.trace_add("write", _write_back)

    # Changed in 2.5.0: exact time-range trim (F-E3).  The mode and range fields
    # write back to the same stage params the run reads, and a driver launch
    # re-syncs these variables through this same trace (`_sync_trim_panel`).
    mode_var = tk.StringVar(value=p.mode)
    start_var = tk.StringVar(value="" if p.start_ms is None else str(p.start_ms))
    end_var = tk.StringVar(value="" if p.end_ms is None else str(p.end_ms))
    duration_var = tk.StringVar(
        value="" if p.duration_ms is None else str(p.duration_ms)
    )
    copy_var = tk.BooleanVar(value=p.copy_mode)

    def _write_range(*_trace: Any) -> None:
        p.mode = mode_var.get()
        p.start_ms = _optional_int(start_var.get())
        p.end_ms = _optional_int(end_var.get())
        p.duration_ms = _optional_int(duration_var.get())
        p.copy_mode = bool(copy_var.get())

    range_vars: tuple[tk.Variable, ...] = (
        mode_var,
        start_var,
        end_var,
        duration_var,
        copy_var,
    )
    for _range_var in range_vars:
        _range_var.trace_add("write", _write_range)

    def _extra(body: tk.Frame) -> None:
        # Changed in 3.7.0: Trim by comes first because it decides which fields
        # below apply (D43).
        tk.Label(
            body,
            text="Trim by:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            anchor="w",
        ).pack(anchor="w", pady=(4, 0))
        mode_row = tk.Frame(body, bg=styles.BG_WHITE)
        mode_row.pack(fill="x")
        for value, label in (("silence", "Silence"), ("exact", "Exact range")):
            tk.Radiobutton(
                mode_row,
                text=label,
                variable=mode_var,
                value=value,
                font=styles.FONT_CAPTION,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
                selectcolor=styles.BG_WHITE,
                anchor="w",
            ).pack(side=tk.LEFT, padx=5)

        # The shared silence controls follow the choice that selects them, then
        # the Refinery's own exact-range fields, so one panel holds one stage's
        # whole surface.
        trim_ui.build_config_panel(
            body,
            run_mode,
            threshold_var,
            fade_var,
            fade_in_var,
            fade_out_var,
        )

        for label, var in (
            ("Start (ms):", start_var),
            ("End (ms):", end_var),
            ("Duration (ms):", duration_var),
        ):
            row = tk.Frame(body, bg=styles.BG_WHITE)
            row.pack(fill="x", pady=2)
            tk.Label(
                row,
                text=label,
                font=styles.FONT_CAPTION,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                width=14,
                anchor="w",
            ).pack(side=tk.LEFT, padx=5)
            ttk.Entry(row, textvariable=var, width=12, font=styles.FONT_CAPTION).pack(
                side=tk.LEFT
            )

        copy_row = tk.Frame(body, bg=styles.BG_WHITE)
        copy_row.pack(fill="x", pady=(4, 0))
        tk.Checkbutton(
            copy_row,
            text="Stream copy",
            variable=copy_var,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            anchor="w",
        ).pack(side=tk.LEFT, padx=5)
        GuideLink(
            copy_row,
            "audio_refinery.trim.stream_copy",
            text="Guide: Stream copy",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))

    _stage_panel(
        parent,
        "Silence Trimmer / Fader",
        config,
        "trim",
        [],
        _extra,
        stage_vars=stage_vars,
        auto_registry=auto_registry,
    )

    return {
        "mode": mode_var,
        "start": start_var,
        "end": end_var,
        "duration": duration_var,
        "copy": copy_var,
    }


def _build_noise_reduction_panel(
    parent: tk.Frame,
    config: StageConfig,
    embedded: bool = False,
    stage_vars: dict[str, Any] | None = None,
    on_analyse: "Callable[[], None] | None" = None,
    auto_registry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the Noise Reduction stage panel and return its engine controls.

    Two independent halves: hum removal (always the same notch cascade) and a
    broadband half whose engine the user picks.  The spectral engine needs the
    profile region and gate threshold; a neural engine needs an amount, and only
    RNNoise refuses a source wider than its 16-bit output.  Only the selected engine's
    controls are shown, and both controls write through one update function, so
    a value the panel shows is a value the run uses.
    """
    p = config.noise_reduction_params
    widgets: dict[str, Any] = {}
    # Changed in 3.4.0: the Analyse action is a measurement, not a manual entry,
    # so the stage's Auto lock leaves it live.  Ticking Auto for this stage is
    # exactly when a user wants to see the noise the run would decide on, and
    # greying the button made that impossible.
    keep_unlocked: list[tk.Misc] = []

    def _extra(body: tk.Frame) -> None:
        # Changed in 2.8.0: a read-only measurement of the loaded folder's first
        # file, taken with the batch's own detectors, so the panel can be set up
        # against numbers instead of guesses.  It starts no run and writes
        # nothing - the report is the whole output.
        analyse_row = tk.Frame(body, bg=styles.BG_WHITE)
        analyse_row.pack(fill="x", pady=(0, 4))
        analyse_button = tk.Button(
            analyse_row,
            text="Analyse noise",
            font=styles.FONT_BODY,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_LIGHT,
            activeforeground=styles.FG_MAIN,
            # A host may pass no action, and then the button is disabled, so
            # its disabled text needs a themed colour like every other state.
            disabledforeground=styles.FG_SUB,
            relief="flat",
        )
        analyse_button.pack(side=tk.LEFT)
        keep_unlocked.append(analyse_button)
        if on_analyse is None:
            analyse_button.config(state="disabled")
        else:
            analyse_button.config(command=on_analyse)
        analyse_var = tk.StringVar(value="")
        tk.Label(
            body,
            textvariable=analyse_var,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            wraplength=520,
            justify="left",
        ).pack(anchor="w", pady=(0, 4))

        # Hum removal sub-section
        hum_var = tk.BooleanVar(value=p.reduce_hum)

        def _set_hum() -> None:
            p.reduce_hum = bool(hum_var.get())

        tk.Checkbutton(
            body,
            text="Enable Hum Removal",
            variable=hum_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            command=_set_hum,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w")

        freq_frame = tk.Frame(body, bg=styles.BG_WHITE)
        freq_frame.pack(fill="x", pady=3)
        tk.Label(
            freq_frame,
            text="Frequency:",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=12,
            anchor="w",
        ).pack(side=tk.LEFT)
        # Changed in 2.8.0: Auto is the default mode - the file says whether it
        # carries 50 or 60 Hz and which partials are real - and 50/60 stay as the
        # manual override that notches the fixed cascade.
        hum_mode_var = tk.StringVar(
            value="auto" if p.hum_auto else str(p.hum_frequency)
        )

        def _set_hum_mode(*_: object) -> None:
            value = str(hum_mode_var.get())
            p.hum_auto = value == "auto"
            if not p.hum_auto:
                p.hum_frequency = int(value)

        hum_mode_var.trace_add("write", _set_hum_mode)

        for value, label in (
            ("auto", "Auto (detect)"),
            ("50", "50 Hz"),
            ("60", "60 Hz"),
        ):
            tk.Radiobutton(
                freq_frame,
                text=label,
                variable=hum_mode_var,
                value=value,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                selectcolor=styles.BG_WHITE,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
            ).pack(side=tk.LEFT, padx=5)

        harmonics_var = tk.IntVar(value=p.hum_harmonics)
        ui_common.slider_row(body, "Harmonics (1-20)", harmonics_var, 1, 20, 1)
        harmonics_var.trace_add(
            "write", lambda *_: setattr(p, "hum_harmonics", harmonics_var.get())
        )

        quality_var = tk.DoubleVar(value=p.hum_quality)
        ui_common.slider_row(body, "Q Factor (1-100)", quality_var, 1.0, 100.0, 1.0)
        quality_var.trace_add(
            "write", lambda *_: setattr(p, "hum_quality", quality_var.get())
        )

        # Broadband noise sub-section
        tk.Label(body, text="", bg=styles.BG_WHITE).pack(pady=2)
        bb_var = tk.BooleanVar(value=p.reduce_broadband)

        def _set_broadband() -> None:
            p.reduce_broadband = bool(bb_var.get())

        bb_var.trace_add("write", lambda *_: _set_broadband())
        tk.Checkbutton(
            body,
            text="Enable Broadband Noise Reduction",
            variable=bb_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            command=_set_broadband,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w")

        engine_var = tk.StringVar(value=normalise_broadband_engine(p.broadband_engine))
        amount_var = tk.IntVar(value=max(int(round(p.neural_amount * 100)), 1))

        engine_row = tk.Frame(body, bg=styles.BG_WHITE)
        engine_row.pack(fill="x", pady=3)
        tk.Label(
            engine_row,
            text="Engine:",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=12,
            anchor="w",
        ).pack(side=tk.LEFT)

        spectral_frame = tk.Frame(body, bg=styles.BG_WHITE)
        neural_frame = tk.Frame(body, bg=styles.BG_WHITE)
        allow_row = tk.Frame(neural_frame, bg=styles.BG_WHITE)
        dpdfnet_note = tk.Frame(neural_frame, bg=styles.BG_WHITE)

        def _apply_engine() -> None:
            """Write the engine controls into the params and show that engine.

            An edit and a programmatic pre-fill (a preset, a restored settings
            file, a Driver launch) both arrive here: the variables are the
            panel's state, so nothing writes the params behind their back.
            An unknown engine stays on the params so the run refuses it by name
            instead of this panel silently choosing the spectral gate.
            """
            engine = normalise_broadband_engine(str(engine_var.get()))
            p.broadband_engine = engine
            p.neural_amount = max(int(amount_var.get()), 1) / 100.0
            is_rnnoise = engine == RNNOISE_ENGINE
            is_dpdfnet = engine == DPDFNET_ENGINE
            if is_rnnoise or is_dpdfnet:
                spectral_frame.pack_forget()
                neural_frame.pack(fill="x", pady=(2, 0))
                if is_rnnoise:
                    dpdfnet_note.pack_forget()
                    allow_row.pack(anchor="w", pady=(2, 0))
                else:
                    allow_row.pack_forget()
                    dpdfnet_note.pack(anchor="w", pady=(2, 0))
            else:
                neural_frame.pack_forget()
                allow_row.pack_forget()
                dpdfnet_note.pack_forget()
                if engine == SPECTRAL_ENGINE:
                    spectral_frame.pack(fill="x", pady=(2, 0))

        for value, label in (
            (SPECTRAL_ENGINE, "Spectral gate (profile)"),
            (RNNOISE_ENGINE, "RNNoise (speech)"),
            (DPDFNET_ENGINE, "DPDFNet (speech)"),
        ):
            tk.Radiobutton(
                engine_row,
                text=label,
                variable=engine_var,
                value=value,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                selectcolor=styles.BG_WHITE,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
                command=_apply_engine,
            ).pack(side=tk.LEFT, padx=5)

        # Changed in 2.8.0: the profile window is measured from the file, and the
        # region below is the override - the first 500 ms was an intro far more
        # often than it was noise.
        profile_var = tk.BooleanVar(value=p.profile_auto)

        tk.Checkbutton(
            spectral_frame,
            text="Auto profile (quietest, flattest stretch)",
            variable=profile_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(anchor="w", pady=(2, 0))
        profile_var.trace_add(
            "write", lambda *_: setattr(p, "profile_auto", bool(profile_var.get()))
        )
        GuideLink(
            spectral_frame,
            "audio_refinery.noise.profile",
            text="Guide: Auto profile",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        start_var = tk.IntVar(value=p.noise_start_ms)
        ui_common.slider_row(
            spectral_frame, "Noise Start (ms)", start_var, 0, 5000, 100
        )
        start_var.trace_add(
            "write", lambda *_: setattr(p, "noise_start_ms", start_var.get())
        )

        end_var = tk.IntVar(value=p.noise_end_ms)
        ui_common.slider_row(spectral_frame, "Noise End (ms)", end_var, 100, 10000, 100)
        end_var.trace_add("write", lambda *_: setattr(p, "noise_end_ms", end_var.get()))

        gate_var = tk.DoubleVar(value=p.gate_threshold_db)
        ui_common.slider_row(
            spectral_frame, "Gate Threshold (dB)", gate_var, 0.0, 20.0, 0.5
        )
        gate_var.trace_add(
            "write", lambda *_: setattr(p, "gate_threshold_db", gate_var.get())
        )

        ui_common.slider_row(neural_frame, "Neural Amount (%)", amount_var, 1, 100, 1)
        # Changed in 2.8.0: the 16-bit rule is the default refusal; this is the
        # explicit opt-in that lets a wider source be narrowed, and the run line
        # then states the depth the written file carries.  Changed in 3.6.0: it
        # is shown only for RNNoise, the engine whose output is 16-bit.
        allow_wide_var = tk.BooleanVar(value=p.allow_16bit_output)
        tk.Checkbutton(
            allow_row,
            text="Allow 16-bit output",
            variable=allow_wide_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)
        allow_wide_var.trace_add(
            "write",
            lambda *_: setattr(p, "allow_16bit_output", bool(allow_wide_var.get())),
        )
        GuideLink(
            allow_row,
            "audio_refinery.noise.neural",
            text="Guide: RNNoise engine",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))
        GuideLink(
            dpdfnet_note,
            "audio_refinery.noise.dpdfnet",
            text="Guide: DPDFNet engine",
            bg=styles.BG_WHITE,
        ).pack(anchor="w")

        for var in (engine_var, amount_var):
            var.trace_add("write", lambda *_: _apply_engine())

        _apply_engine()
        widgets.update(
            engine=engine_var,
            amount=amount_var,
            broadband=bb_var,
            hum_enabled=hum_var,
            hum=hum_mode_var,
            profile=profile_var,
            analyse=analyse_button,
            analyse_result=analyse_var,
            spectral_frame=spectral_frame,
            neural_frame=neural_frame,
            allow_wide=allow_wide_var,
            allow_row=allow_row,
            dpdfnet_note=dpdfnet_note,
        )

    _stage_panel(
        parent,
        "Noise Reduction",
        config,
        "reduce_noise",
        [],
        _extra,
        stage_vars=stage_vars,
        auto_registry=auto_registry,
        keep_enabled=keep_unlocked,
    )
    return widgets


def _build_enhance_panel(
    parent: tk.Frame,
    config: StageConfig,
    state: dict[str, Any],
    stage_vars: dict[str, Any] | None = None,
    auto_registry: dict[str, Any] | None = None,
) -> None:
    p = config.enhance_params
    preset_var = tk.StringVar(value=p.preset)

    def _extra(body: tk.Frame) -> None:
        # Preset selector
        row = tk.Frame(body, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=3)
        tk.Label(
            row,
            text="Preset:",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
        ).pack(side=tk.LEFT)
        combo = ttk.Combobox(
            row,
            textvariable=preset_var,
            values=[preset_text(preset) for preset in PresetName],
            font=styles.FONT_BODY,
            state="readonly",
            width=12,
        )
        combo.pack(side=tk.LEFT, padx=(6, 0))

        def _mirror(values: dict[str, Any]) -> None:
            """Write the editor's values into the run config.

            Done here rather than per-widget because the controls live in the
            shared editor: the panel reports every change (widget or preset)
            with a full value set, which is exactly what ``StageConfig``
            needs — the pipeline runs on it, not on the widget variables.
            """
            for name, value in values.items():
                if hasattr(p, name):
                    setattr(p, name, value)

        # The same compact row + non-modal editor the standalone Audio
        # Enhancer shows. The stage body previously embedded all 19 controls
        # inline (745 px), which pushed the REFINE tab past the desktop height
        # as soon as Custom was selected — the defect this replaces.
        panel = enhancer_ui.CustomDspPanel(
            body, cast(EnhancementParams, p), preset_var, on_change=_mirror
        )
        state["dsp_panel"] = panel
        state["preset_var"] = preset_var
        state["enhance_preset_combo"] = combo
        state["dsp_row"] = panel.build_row(body)
        panel.sync_preset()
        panel.set_field_visible("output_gain_db", not config.normalise)

        def _on_preset_change(*_args: Any) -> None:
            selected = preset_var.get()
            p.preset = selected
            if selected == PresetName.CUSTOM.value:
                panel.sync_preset()
                return
            built_in = PRESETS.get(PresetName(selected)) if selected else None
            # A named preset supplies the base 13 fields; Sprint 1 effect
            # toggles are left as the user set them (D13).
            panel.apply_values(
                {} if built_in is None else enhancer_ui.preset_values(built_in)
            )

        preset_var.trace_add("write", _on_preset_change)
        # Only a real click opens the editor: a preset restored from settings
        # at build time must not pop a window.
        combo.bind(
            "<<ComboboxSelected>>",
            lambda _event: (
                panel.open() if preset_var.get() == PresetName.CUSTOM.value else None
            ),
        )
        _on_preset_change()

    _stage_panel(
        parent,
        "Audio Enhancer",
        config,
        "enhance",
        [],
        _extra,
        stage_vars=stage_vars,
        auto_registry=auto_registry,
    )


# ── Parametric EQ panel (F-S1) ───────────────────────────────────────────────


class _EqEditor:
    """Band table, entry row and response curve for one EQ rack.

    The editor owns the rack as a list of bands and writes it back to
    ``config.eq_params`` - the object the pipeline renders - after every edit.
    The curve comes from :func:`audio_suite_shared.dsp_eq.response_curve`, which
    measures the very filters the render applies, so a widget cannot show a
    shape the audio does not have.
    """

    def __init__(self, config: StageConfig, state: dict[str, Any]) -> None:
        self.config = config
        self.state = state
        self.rows: list[EqBand] = list(config.eq_params.bands)
        self.bypass_var = tk.BooleanVar(value=config.eq_params.bypass)
        self.kind_var = tk.StringVar(value="peaking")
        self.freq_var = tk.StringVar(value="1000")
        self.gain_var = tk.StringVar(value="0")
        self.q_var = tk.StringVar(value=f"{EQ_DEFAULT_Q:g}")
        self.status_var = tk.StringVar(value="")
        self.tree: ttk.Treeview | None = None
        # Frequency is a log axis on the curve, so its slider moves in log10
        # Hz and prints the resolved Hz above the track; gain and Q slide in
        # their own units and print the variable they write.
        self._freq_slider_var = tk.DoubleVar(
            value=math.log10(float(self.freq_var.get()))
        )
        self._freq_guard = [False]
        self.gain_scale: tk.Scale | None = None
        self.q_scale: tk.Scale | None = None
        self._figure: Any = None
        self._axes: Any = None
        self._canvas: Any = None

    # ── construction ──────────────────────────────────────────────────────

    def build(self, body: tk.Frame) -> None:
        """Build every control into *body* and show the current rack."""
        self._build_controls(body)
        self._build_table(body)
        self._build_curve(body)
        self.state["eq_refresh"] = self.refresh
        self.state["eq_tree"] = self.tree
        self.state["eq_entries"] = {
            "kind": self.kind_var,
            "freq": self.freq_var,
            "gain": self.gain_var,
            "q": self.q_var,
        }
        self.state["eq_add"] = self.add_band
        self.state["eq_remove"] = self.remove_band
        self.refresh()

    def _build_controls(self, body: tk.Frame) -> None:
        bypass_row = tk.Frame(body, bg=styles.BG_WHITE)
        bypass_row.pack(fill="x", pady=(2, 4))
        tk.Checkbutton(
            bypass_row,
            text="Bypass",
            variable=self.bypass_var,
            command=self.on_bypass,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            font=styles.FONT_CAPTION,
            anchor="w",
        ).pack(side=tk.LEFT, padx=5)
        GuideLink(
            bypass_row,
            "audio_refinery.eq.bypass",
            text="Guide: Bypass",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))

        entry_row = tk.Frame(body, bg=styles.BG_WHITE)
        entry_row.pack(fill="x", pady=(2, 0))
        kind_combo = ttk.Combobox(
            entry_row,
            textvariable=self.kind_var,
            values=list(EQ_BAND_KINDS),
            state="readonly",
            width=10,
            font=styles.FONT_CAPTION,
        )
        kind_combo.pack(side=tk.LEFT, padx=(5, 4))
        kind_combo.bind("<<ComboboxSelected>>", self.on_kind_change)

        # The band's three numbers are sliders bounded by the ranges EqBand
        # enforces, so a band cannot be typed outside them; frequency uses a
        # log axis because a linear 20-20000 Hz track would spend most of its
        # travel above 2 kHz.
        ui_common.slider_row(
            body,
            "Frequency (Hz)",
            self._freq_slider_var,
            math.log10(EQ_MIN_FREQ_HZ),
            math.log10(EQ_MAX_FREQ_HZ),
            0.001,
            label_width=18,
            value_var=self.freq_var,
            range_text=f"{EQ_MIN_FREQ_HZ:g} to {EQ_MAX_FREQ_HZ:g} Hz",
        )
        self.gain_scale = ui_common.slider_row(
            body,
            "Gain (dB)",
            self.gain_var,
            -EQ_MAX_GAIN_DB,
            EQ_MAX_GAIN_DB,
            0.5,
            label_width=18,
        )
        self.q_scale = ui_common.slider_row(
            body,
            "Q",
            self.q_var,
            EQ_MIN_Q,
            EQ_MAX_Q,
            0.01,
            label_width=18,
        )
        # Changed in 3.7.0: the buttons that consume the kind and the three
        # values sit below them, where the user reaches them last (D43).
        button_row = tk.Frame(body, bg=styles.BG_WHITE)
        button_row.pack(fill="x", pady=(4, 0))
        tk.Button(
            button_row,
            text="Add / Update",
            command=self.add_band,
            bg=styles.get_main(),
            fg="white",
            disabledforeground=styles.FG_ON_ACCENT_LOCKED,
            font=styles.FONT_CAPTION,
            padx=8,
        ).pack(side=tk.LEFT, padx=(5, 3))
        tk.Button(
            button_row,
            text="Remove",
            command=self.remove_band,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            font=styles.FONT_CAPTION,
            padx=8,
        ).pack(side=tk.LEFT)

        self._freq_slider_var.trace_add("write", self._on_freq_slider)
        self.freq_var.trace_add("write", self._on_freq_text)

        tk.Label(
            body,
            textvariable=self.status_var,
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            anchor="w",
            justify="left",
        ).pack(fill="x", padx=5, pady=(2, 0))

    def _on_freq_slider(self, *_trace: Any) -> None:
        """Write the log-slider position back as a Hz value."""
        if self._freq_guard[0]:
            return
        hz = 10.0 ** self._freq_slider_var.get()
        text = f"{hz:.0f}" if hz >= 100.0 else f"{hz:.1f}"
        self._freq_guard[0] = True
        try:
            self.freq_var.set(text)
        finally:
            self._freq_guard[0] = False

    def _on_freq_text(self, *_trace: Any) -> None:
        """Move the log slider when the Hz value changes from elsewhere.

        A value outside the band range is left to ``EqBand`` to refuse; the
        thumb stays where it was rather than leaving its own span.
        """
        if self._freq_guard[0]:
            return
        try:
            hz = float(self.freq_var.get())
        except (TypeError, ValueError):
            return
        if not EQ_MIN_FREQ_HZ <= hz <= EQ_MAX_FREQ_HZ:
            return
        position = math.log10(hz)
        if abs(self._freq_slider_var.get() - position) < 1e-9:
            return
        self._freq_guard[0] = True
        try:
            self._freq_slider_var.set(position)
        finally:
            self._freq_guard[0] = False

    def _build_table(self, body: tk.Frame) -> None:
        self.tree = ttk.Treeview(
            body,
            columns=("band", "kind", "freq", "gain", "q"),
            show="headings",
            height=5,
        )
        for column, heading, width in (
            ("band", "#", 34),
            ("kind", "Kind", 92),
            ("freq", "Freq (Hz)", 80),
            ("gain", "Gain (dB)", 78),
            ("q", "Q", 50),
        ):
            self.tree.heading(column, text=heading)
            self.tree.column(column, width=width, anchor="center", stretch=False)
        self.tree.pack(fill="x", pady=(4, 2))
        self.tree.bind("<<TreeviewSelect>>", self.load_selected)

    def _build_curve(self, body: tk.Frame) -> None:
        frame = tk.Frame(body, bg=styles.BG_WHITE)
        frame.pack(fill="x", pady=(4, 0))
        try:
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            from matplotlib.figure import Figure
        except ImportError:  # pragma: no cover - matplotlib is a dependency
            tk.Label(
                frame,
                text="matplotlib is not installed, so the response curve is "
                "unavailable.",
                font=styles.FONT_CAPTION,
                fg=styles.FG_SUB,
                bg=styles.BG_WHITE,
                anchor="w",
            ).pack(fill="x", padx=5)
            return
        self._figure = Figure(figsize=(5.4, 1.9), dpi=100)
        self._axes = self._figure.add_subplot(111)
        self._canvas = FigureCanvasTkAgg(self._figure, master=frame)
        self._canvas.get_tk_widget().pack(fill="x")

    # ── the rack ──────────────────────────────────────────────────────────

    def refresh(self) -> None:
        """Show ``config.eq_params`` again - the preset loader's entry point."""
        self.rows = list(self.config.eq_params.bands)
        self.bypass_var.set(self.config.eq_params.bypass)
        self._render_rows()
        self._draw_curve()

    def load_selected(self, _event: Any = None) -> None:
        """Load the selected row into the entry widgets for editing."""
        selected = self.tree.selection() if self.tree is not None else ()
        if not selected:
            return
        band = self.rows[int(selected[0]) - 1]
        self.kind_var.set(band.kind)
        self.freq_var.set(f"{band.freq_hz:g}")
        self.gain_var.set(f"{band.gain_db:g}")
        self.q_var.set(f"{band.q:g}")
        self._apply_fixed_kind_state()

    def on_kind_change(self, _event: Any = None) -> None:
        """Keep the entries honest for a kind that carries no gain or Q."""
        self._apply_fixed_kind_state()

    def _apply_fixed_kind_state(self) -> None:
        fixed = self.kind_var.get() in EQ_FIXED_Q_KINDS
        if fixed:
            self.gain_var.set("0")
            self.q_var.set(f"{EQ_DEFAULT_Q:g}")
        scale_state: Literal["normal", "disabled"] = "disabled" if fixed else "normal"
        for scale in (self.gain_scale, self.q_scale):
            if scale is not None:
                scale.configure(state=scale_state)

    def add_band(self) -> None:
        """Append the typed band, or replace the selected one."""
        band = self._band_from_entries()
        if band is None:
            return
        selected = self.tree.selection() if self.tree is not None else ()
        if selected:
            self.rows[int(selected[0]) - 1] = band
        elif len(self.rows) >= MAX_EQ_BANDS:
            self.status_var.set(f"A rack holds at most {MAX_EQ_BANDS} bands.")
            return
        else:
            self.rows.append(band)
        self.status_var.set("")
        self._commit()

    def remove_band(self) -> None:
        """Remove the selected band."""
        selected = self.tree.selection() if self.tree is not None else ()
        if not selected:
            self.status_var.set("Select a band to remove.")
            return
        del self.rows[int(selected[0]) - 1]
        self.status_var.set("")
        self._commit()

    def on_bypass(self) -> None:
        """Write the bypass flag through, keeping the bands."""
        self.config.eq_params = EqSettings(
            bands=tuple(self.rows), bypass=self.bypass_var.get()
        )
        self._draw_curve()

    def _band_from_entries(self) -> EqBand | None:
        text = ",".join(
            [
                self.kind_var.get(),
                self.freq_var.get(),
                self.gain_var.get(),
                self.q_var.get(),
            ]
        )
        try:
            return parse_band(text)
        except AudioConfigValueError as exc:
            self.status_var.set(exc.message)
            return None

    def _commit(self) -> None:
        self.config.eq_params = EqSettings(
            bands=tuple(self.rows), bypass=self.bypass_var.get()
        )
        self._render_rows()
        self._draw_curve()

    def _render_rows(self) -> None:
        if self.tree is None:
            return
        self.tree.delete(*self.tree.get_children())
        for index, band in enumerate(self.rows, start=1):
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    index,
                    band.kind,
                    f"{band.freq_hz:g}",
                    f"{band.gain_db:g}",
                    f"{band.q:g}",
                ),
            )

    def _draw_curve(self) -> None:
        settings = EqSettings(bands=tuple(self.rows), bypass=self.bypass_var.get())
        freqs = np.geomspace(20.0, 20_000.0, 240)
        curve = response_curve(settings, freqs)
        self.state["eq_curve"] = (freqs, curve)
        if self._axes is None or self._canvas is None:
            return
        self._axes.clear()
        self._axes.semilogx(freqs, curve, color=styles.get_main(), linewidth=1.2)
        self._axes.axhline(0.0, color=styles.FG_SUB, linewidth=0.6)
        self._axes.set_xlim(20.0, 20_000.0)
        self._axes.set_ylim(-24.0, 24.0)
        self._axes.set_yticks([-24, -12, 0, 12, 24])
        self._axes.set_xlabel("Hz", fontsize=7)
        self._axes.set_ylabel("dB", fontsize=7)
        self._axes.tick_params(labelsize=6)
        self._axes.grid(True, which="major", alpha=0.25, linewidth=0.4)
        self._figure.tight_layout()
        self._canvas.draw_idle()


def _build_eq_panel(
    parent: tk.Frame,
    config: StageConfig,
    state: dict[str, Any],
    stage_vars: dict[str, Any] | None = None,
    auto_registry: dict[str, Any] | None = None,
) -> None:
    """Build the parametric EQ stage panel (F-S1)."""
    editor = _EqEditor(config, state)
    state["eq_editor"] = editor
    _stage_panel(
        parent,
        "Parametric EQ",
        config,
        "eq",
        [],
        editor.build,
        stage_vars=stage_vars,
        auto_registry=auto_registry,
    )


def _build_dynamics_panel(
    parent: tk.Frame,
    config: StageConfig,
    state: dict[str, Any],
    stage_vars: dict[str, Any] | None = None,
    auto_registry: dict[str, Any] | None = None,
) -> None:
    """Build the Dynamics stage panel (F-S2)."""
    comp = config.compressor_params
    limit = config.limiter_params
    # StringVars rather than DoubleVars: an entry mid-edit ("-1.") is a
    # legitimate keystroke, and a DoubleVar would raise while the user types.
    entries: dict[str, tk.StringVar] = {
        "threshold_db": tk.StringVar(value=f"{comp.threshold_db:g}"),
        "ratio": tk.StringVar(value=f"{comp.ratio:g}"),
        "attack_ms": tk.StringVar(value=f"{comp.attack_ms:g}"),
        "release_ms": tk.StringVar(value=f"{comp.release_ms:g}"),
        "makeup_db": tk.StringVar(value=f"{comp.makeup_db:g}"),
        "ceiling_dbtp": tk.StringVar(value=f"{limit.ceiling_dbtp:g}"),
        "lookahead_ms": tk.StringVar(value=f"{limit.lookahead_ms:g}"),
        "limiter_release_ms": tk.StringVar(value=f"{limit.release_ms:g}"),
    }
    # The sliders need a numeric variable, while the entries stay StringVars
    # so a preset's text and the panel's refused-value report still work. Each
    # pair is kept in step in both directions.
    slider_vars: dict[str, tk.DoubleVar] = {}

    def _slider_to_entry(
        text_var: tk.StringVar, slider_var: tk.DoubleVar
    ) -> Callable[..., None]:
        """Return a trace that prints the slider's value as the entry's text."""

        def _sync(*_trace: Any) -> None:
            text = f"{slider_var.get():g}"
            if text_var.get() != text:
                text_var.set(text)

        return _sync

    def _entry_to_slider(
        text_var: tk.StringVar, slider_var: tk.DoubleVar
    ) -> Callable[..., None]:
        """Return a trace that moves the thumb when the entry's text changes."""

        def _sync(*_trace: Any) -> None:
            try:
                value = float(text_var.get())
            except (TypeError, ValueError):
                return
            if slider_var.get() != value:
                slider_var.set(value)

        return _sync

    for name, text_var in entries.items():
        try:
            initial = float(text_var.get())
        except (TypeError, ValueError):
            initial = 0.0
        slider_var = tk.DoubleVar(value=initial)
        slider_vars[name] = slider_var
        slider_var.trace_add("write", _slider_to_entry(text_var, slider_var))
        text_var.trace_add("write", _entry_to_slider(text_var, slider_var))

    status_var = tk.StringVar(value="")
    state["dynamics_entries"] = entries
    state["dynamics_sliders"] = slider_vars
    state["dynamics_status"] = status_var

    def _write_back(*_trace: Any) -> None:
        try:
            values = {name: float(var.get()) for name, var in entries.items()}
        except ValueError:
            status_var.set("Enter a number in every dynamics control.")
            return
        try:
            config.compressor_params = CompressorSettings(
                threshold_db=values["threshold_db"],
                ratio=values["ratio"],
                attack_ms=values["attack_ms"],
                release_ms=values["release_ms"],
                makeup_db=values["makeup_db"],
            )
            config.limiter_params = LimiterSettings(
                ceiling_dbtp=values["ceiling_dbtp"],
                lookahead_ms=values["lookahead_ms"],
                release_ms=values["limiter_release_ms"],
            )
        except AudioConfigValueError as exc:
            status_var.set(exc.message)
            return
        status_var.set("")

    for var in entries.values():
        var.trace_add("write", _write_back)

    def _extra(body: tk.Frame) -> None:
        def _heading(text: str) -> None:
            tk.Label(
                body,
                text=text,
                font=styles.FONT_CAPTION,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                anchor="w",
            ).pack(fill="x", pady=(6, 0))

        def _row(
            field: str,
            label: str,
            from_: float,
            to: float,
            resolution: float,
        ) -> None:
            # The shared row prints the value above the track and the accepted
            # range to the right; the bounds are the ones ``CompressorSettings``
            # and ``LimiterSettings`` enforce, so the thumb cannot leave them.
            ui_common.slider_row(
                body,
                label,
                slider_vars[field],
                from_,
                to,
                resolution,
                label_width=26,
            )

        _heading("Compressor")
        _row("threshold_db", "Threshold (dBFS)", -60.0, 0.0, 0.5)
        _row("ratio", "Ratio", 1.0, COMP_MAX_RATIO, 0.5)
        _row(
            "attack_ms",
            "Attack (ms)",
            COMP_MIN_ATTACK_MS,
            COMP_MAX_ATTACK_MS,
            0.1,
        )
        _row(
            "release_ms",
            "Release (ms)",
            COMP_MIN_RELEASE_MS,
            COMP_MAX_RELEASE_MS,
            1.0,
        )
        _row(
            "makeup_db",
            "Makeup gain (dB)",
            -COMP_MAX_MAKEUP_DB,
            COMP_MAX_MAKEUP_DB,
            0.5,
        )
        _heading("Limiter")
        _row(
            "ceiling_dbtp",
            "True-peak ceiling (dBTP)",
            LIMIT_MIN_CEILING_DBTP,
            LIMIT_MAX_CEILING_DBTP,
            0.1,
        )
        _row("lookahead_ms", "Lookahead (ms)", 0.0, LIMIT_MAX_LOOKAHEAD_MS, 0.5)
        _row(
            "limiter_release_ms",
            "Release (ms)",
            LIMIT_MIN_RELEASE_MS,
            LIMIT_MAX_RELEASE_MS,
            1.0,
        )
        GuideLink(
            body,
            "audio_refinery.dynamics",
            text="Guide: Dynamics",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", padx=5, pady=(6, 0))
        tk.Label(
            body,
            textvariable=status_var,
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            wraplength=520,
            justify="left",
        ).pack(anchor="w", padx=5)

    _stage_panel(
        parent,
        "Dynamics",
        config,
        "dynamics",
        [],
        _extra,
        stage_vars=stage_vars,
        auto_registry=auto_registry,
    )


def _build_normalise_panel(
    parent: tk.Frame,
    config: StageConfig,
    state: dict[str, Any],
    stage_mode_vars: dict[str, tk.StringVar],
    stage_vars: dict[str, Any] | None = None,
    auto_registry: dict[str, Any] | None = None,
) -> None:
    p = config.normalise_params
    # Changed in 4.1.0: keep the stage-mode selector and its variable alive in
    # the embedded REFINE tab too, matching the standalone Setup tab (W5-1).
    run_mode = tk.StringVar(
        parent,
        value="Normalize",
        name=f"_refinery_normalise_mode_{next(_MODE_VAR_IDS)}",
    )
    stage_mode_vars["normalise"] = run_mode

    # Traced back into the stage params (U-04): the target, tolerance, ceiling,
    # LRA and strategy all reach the pipeline from here.
    target_var = tk.DoubleVar(value=p.target_lufs)
    tolerance_var = tk.DoubleVar(value=p.tolerance)
    peak_var = tk.DoubleVar(value=p.true_peak)
    lra_var = tk.DoubleVar(value=p.lra)
    mode_var = tk.StringVar(value=_NORMALISE_MODE_LABELS.get(p.mode, ""))
    target_mode_var = tk.StringVar(
        value=_NORMALISE_TARGET_LABELS.get(p.target_mode, "")
    )
    target_peak_var = tk.DoubleVar(value=p.target_peak_dbtp)
    # Declared here rather than in ``_extra`` because the target selector and
    # the album checkbox exclude each other (F-E2) and each has to clear the
    # other through the other's own write-back.
    album_var = tk.BooleanVar(value=p.album_mode)

    def _write_album(*_trace: Any) -> None:
        p.album_mode = bool(album_var.get())
        if p.album_mode and p.target_mode == "peak":
            target_mode_var.set(_NORMALISE_TARGET_LABELS["lufs"])

    album_var.trace_add("write", _write_album)

    def _write_back(*_trace: Any) -> None:
        p.target_lufs = float(target_var.get())
        p.tolerance = float(tolerance_var.get())
        p.true_peak = float(peak_var.get())
        p.lra = float(lra_var.get())
        mode = _NORMALISE_MODE_VALUES.get(mode_var.get())
        if mode is not None:
            p.mode = mode
        target_mode = _NORMALISE_TARGET_VALUES.get(target_mode_var.get())
        if target_mode is not None:
            p.target_mode = target_mode
        p.target_peak_dbtp = float(target_peak_var.get())
        if p.target_mode == "peak":
            album_var.set(False)

    for _var in (
        target_var,
        tolerance_var,
        peak_var,
        lra_var,
        mode_var,
        target_mode_var,
        target_peak_var,
    ):
        _var.trace_add("write", _write_back)

    def _on_check_change(enabled: bool) -> None:
        config.normalise = enabled
        cb = state.get("normalise_toggle_cb")
        if cb:
            cb()

    def _extra(body: tk.Frame) -> None:
        # Changed in 2.6.0: the normalise target (F-E2).  Playlist loudness is
        # the LUFS target the panel already had; Peak targets the true peak with
        # one static gain, so the file's dynamics are left alone.
        # Changed in 3.7.0: the Target selector comes first because it decides
        # which target fields below apply (D43).
        target_row = tk.Frame(body, bg=styles.BG_WHITE)
        target_row.pack(fill="x", pady=(2, 0))
        tk.Label(
            target_row,
            text="Target:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            width=28,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            target_row,
            textvariable=target_mode_var,
            values=list(_NORMALISE_TARGET_LABELS.values()),
            state="readonly",
            font=styles.FONT_CAPTION,
            width=30,
        ).pack(side=tk.LEFT, padx=6)
        GuideLink(
            body,
            "audio_refinery.normalise.target_mode",
            text="Guide: Target mode",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", padx=5)
        normalise_ui.build_config_panel(
            body,
            run_mode,
            target_var,
            tolerance_var,
            true_peak=peak_var,
            lra=lra_var,
        )
        peak_target_row = tk.Frame(body, bg=styles.BG_WHITE)
        peak_target_row.pack(fill="x", pady=(2, 0))
        ui_common.slider_row(
            peak_target_row,
            "True peak target (dBTP)",
            target_peak_var,
            LIMIT_MIN_CEILING_DBTP,
            LIMIT_MAX_CEILING_DBTP,
            0.1,
            label_width=28,
        )

        strategy_row = tk.Frame(body, bg=styles.BG_WHITE)
        strategy_row.pack(fill="x", pady=(4, 0))
        tk.Label(
            strategy_row,
            text="Strategy:",
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            width=28,
            anchor="w",
        ).pack(side=tk.LEFT)
        ttk.Combobox(
            strategy_row,
            textvariable=mode_var,
            values=list(_NORMALISE_MODE_LABELS.values()),
            state="readonly",
            font=styles.FONT_CAPTION,
            width=30,
        ).pack(side=tk.LEFT, padx=6)
        GuideLink(
            body,
            "audio_refinery.normalise.strategy",
            text="Guide: Strategy",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", padx=5)

        # Changed in 2.5.0: album mode (F-E1).  The checkbox writes the flag
        # back to the stage params the run reads; the plan itself is measured
        # when the run starts, so a Dry Run is the pass that reports the gain.
        # Changed in 2.6.0: its variable and trace now live at the top of the
        # panel, because peak mode and album mode exclude each other (F-E2).
        album_row = tk.Frame(body, bg=styles.BG_WHITE)
        album_row.pack(fill="x", pady=(6, 0))
        tk.Checkbutton(
            album_row,
            text="Album loudness",
            variable=album_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            font=styles.FONT_CAPTION,
            anchor="w",
        ).pack(side=tk.LEFT, padx=5)
        GuideLink(
            album_row,
            "audio_refinery.normalise.album",
            text="Guide: Album loudness",
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(8, 0))

    _stage_panel(
        parent,
        "Audio Normaliser",
        config,
        "normalise",
        [],
        _extra,
        on_check_change=_on_check_change,
        stage_vars=stage_vars,
        auto_registry=auto_registry,
    )


# ── Generic stage panel ───────────────────────────────────────────────────────


def _stage_panel(
    parent: tk.Frame,
    title: str,
    config: StageConfig,
    attr: str,  # 'declick' | 'trim' | 'eq' | 'dynamics' | 'enhance' | 'normalise'
    slider_rows: list[Any],
    extra_builder: Callable[..., Any] | None,
    on_check_change: Callable[..., Any] | None = None,
    stage_vars: dict[str, Any]
    | None = None,  # Store BooleanVar references for SELECT ALL
    auto_registry: dict[str, Any] | None = None,
    *,
    keep_enabled: "list[tk.Misc] | None" = None,
) -> None:
    """Build a collapsible labelled panel for one pipeline stage.

    Changed in 3.4.0: *keep_enabled* names controls the Auto lock leaves alone
    (the Noise Reduction card's Analyse action, which reports the choice Auto
    is making).  It is read when the entry locks, so the list is filled by the
    extra builder before the lock runs.
    """
    outer = tk.Frame(
        parent,
        bg=styles.BG_LIGHT,
        highlightbackground=styles.FG_SUB,
        highlightthickness=1,
    )
    outer.pack(fill="x", pady=4, padx=2)

    # Header row: checkbox + title + expand toggle
    header = tk.Frame(outer, bg=styles.BG_LIGHT)
    header.pack(fill="x", padx=8, pady=4)

    enabled_var = tk.BooleanVar(value=getattr(config, attr))

    # Store reference for SELECT ALL functionality
    if stage_vars is not None:
        stage_vars[attr] = enabled_var

    def _on_check() -> None:
        setattr(config, attr, enabled_var.get())
        if on_check_change:
            on_check_change(enabled_var.get())

    tk.Checkbutton(
        header,
        variable=enabled_var,
        command=_on_check,
        bg=styles.BG_LIGHT,
        fg=styles.FG_MAIN,
        activebackground=styles.BG_LIGHT,
        activeforeground=styles.FG_MAIN,
        selectcolor=styles.BG_LIGHT,
        disabledforeground=styles.FG_SUB,
    ).pack(side=tk.LEFT)

    tk.Label(
        header,
        text=title,
        font=styles.FONT_BODY,
        bg=styles.BG_LIGHT,
        fg=styles.FG_MAIN,
    ).pack(side=tk.LEFT, expand=True, fill="x")

    # Changed in 2.9.0: an Auto box in the header of each stage Best Audio may
    # decide for.  ``normalise`` has none - its numbers are delivery choices,
    # not measurements.  The box writes the one stored list through the single
    # apply function, exactly as the bulk control does.
    auto_entry: dict[str, Any] | None = None
    if attr in AUTO_STAGES and auto_registry is not None:
        registry = auto_registry
        auto_var = tk.BooleanVar(value=attr in config.auto_stages)

        def _on_auto_toggle() -> None:
            stages = [
                stage
                for stage in AUTO_STAGES
                if (stage == attr and auto_var.get())
                or (stage != attr and stage in config.auto_stages)
            ]
            _apply_auto_stages(config, registry, stages)

        tk.Checkbutton(
            header,
            text="Auto",
            variable=auto_var,
            command=_on_auto_toggle,
            font=styles.FONT_CAPTION,
            bg=styles.BG_LIGHT,
            fg=styles.FG_MAIN,
            activebackground=styles.BG_LIGHT,
            activeforeground=styles.FG_MAIN,
            selectcolor=styles.BG_LIGHT,
        ).pack(side=tk.RIGHT, padx=(0, 6))

        auto_entry = {
            "var": auto_var,
            "caption": tk.Label(
                outer,
                text="",
                font=styles.FONT_CAPTION,
                bg=styles.BG_LIGHT,
                fg=styles.FG_SUB,
                anchor="w",
            ),
            "body": None,
        }
        auto_entry["caption"].pack(fill="x", padx=8, pady=(0, 2))
        registry[attr] = auto_entry

    expand_var = tk.StringVar(value="▶  Settings")
    expanded = [False]

    body = tk.Frame(outer, bg=styles.BG_WHITE, padx=12, pady=8)

    # Build body contents
    for label, var, from_, to_, res in slider_rows:
        ui_common.slider_row(body, label, var, from_, to_, res)

    if extra_builder:
        extra_builder(body)

    if auto_entry is not None:
        auto_entry["body"] = body
        auto_entry["keep_enabled"] = tuple(keep_enabled or ())
        _sync_stage_auto(auto_entry, attr in config.auto_stages)

    def _toggle() -> None:
        if expanded[0]:
            body.pack_forget()
            expand_var.set("▶  Settings")
        else:
            body.pack(fill="x", padx=4, pady=(0, 4))
            expand_var.set("▼  Settings")
        expanded[0] = not expanded[0]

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


# ── Bottom buttons ────────────────────────────────────────────────────────
