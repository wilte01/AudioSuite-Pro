# Changed in 2.7.0: select-all reads the model's stage list.
# Changed in 3.2.0: the embedded tab's scope switch is the Driver's var (REC-3).
# Changed in 3.5.1: browse checks accept the reported album folder and other
# legal names (apostrophes, brackets, parentheses, commas, ampersands, accents).
# Changed in 4.1.0: locks the three stage-mode selectors in the REFINE tab (W5-1).
"""Tests for master_driver.ui.refinery_tab (REFINE tab single-strip layout).

The REFINE tab must show exactly one control bar: the shared
DriverControlsPanel.  The old duplicate injected bar (SELECT ALL + Mode +
Auto Start + Auto End + Clear Logs) is gone; only its SELECT ALL cheque
survives, merged into the front of the Run Controls strip.  The output
folder picker is retained.

Changed in 1.1.0: added ``TestEnhancerCustomEditor``, which locks the REFINE
tab's Audio Enhancer stage to the standalone tool's behaviour — selecting
Custom shows the summary row and opens the shared non-modal DSP editor window
instead of expanding all 19 controls inline (745 px) inside the stage panel.

Changed in 3.4.0: ``TestPreviewDecisions`` locks the embedded Best Audio preview
and noise analysis wiring, which shipped with both buttons disabled.

Changed in 2.9.0: ``parent`` is the test's own container on the shared root and
the fixture destroys it, so the tab, its state and the guard tests' widgets go
with it and the module no longer declares ``clean_shared_root``.
Changed in 4.1.0: ``TestStageModeSelectors`` locks the Pop & Click Remover,
Silence Trimmer / Fader and Audio Normaliser stage-mode selectors and their
defaults in the embedded REFINE tab (W5-1).
"""

from __future__ import annotations

import os
import time
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import ttk
from types import SimpleNamespace
from typing import Any

from audio_refinery.core.models import StageConfig
from audio_refinery.ui import setup_tab
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from master_driver.state.app_state import AppState
from master_driver.ui import refinery_tab
from master_driver.ui.refinery_tab import _inject_select_all


def _reported_album_folder() -> str:
    """The folder Terry picked, made absolute for the host platform."""
    if os.name == "nt":
        return (
            r"D:\Users\Public\Music\Ripped\Teddy Swims"
            r"\[2025] I've Tried Everything But Therapy (Complete Edition)"
        )
    return (
        "/Users/Public/Music/Ripped/Teddy Swims/"
        "[2025] I've Tried Everything But Therapy (Complete Edition)"
    )


def _build(
    parent: tk.Frame,
) -> tuple[tk.Frame, AppState, tuple[Any, Any, dict[str, Any]]]:
    """Build the REFINE tab into *parent*; returns (parent, state, result)."""
    state = AppState(master=parent)
    result = refinery_tab.build(
        parent,
        state,
        on_run=lambda: None,
        on_open_refinery=lambda: None,
    )
    return parent, state, result


def _descendant_texts(widget: tk.Widget) -> list[str]:
    """All descendant ``text`` option values, depth-first."""
    texts: list[str] = []
    for child in widget.winfo_children():
        try:
            texts.append(str(child.cget("text")))
        except tk.TclError:
            pass
        texts.extend(_descendant_texts(child))
    return texts


def _select_all_checkbuttons(widget: tk.Widget) -> list[tk.Checkbutton]:
    """Every descendant Checkbutton labelled ``SELECT ALL``."""
    found: list[tk.Checkbutton] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Checkbutton):
            try:
                if child.cget("text") == "SELECT ALL":
                    found.append(child)
            except tk.TclError:
                pass
        found.extend(_select_all_checkbuttons(child))
    return found


def _select_all_checkbox(widget: tk.Widget) -> tk.Checkbutton:
    """The single SELECT ALL Checkbutton, or raise if not exactly one."""
    found = _select_all_checkbuttons(widget)
    assert len(found) == 1, f"expected exactly 1 SELECT ALL, got {len(found)}"
    return found[0]


def _find_label(widget: tk.Widget, text: str) -> tk.Label | None:
    """The first descendant Label whose ``text`` equals *text*."""
    for child in widget.winfo_children():
        if isinstance(child, tk.Label):
            try:
                if child.cget("text") == text:
                    return child
            except tk.TclError:
                pass
        found = _find_label(child, text)
        if found is not None:
            return found
    return None


def _settle(parent: tk.Frame, done: Callable[[], bool], timeout: float = 10.0) -> bool:
    """Pump the Tk loop until *done* is true, or the timeout passes."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        parent.update()
        if done():
            return True
        time.sleep(0.02)
    return False


def _find_button(widget: tk.Widget, text: str) -> tk.Button | None:
    """The first descendant Button whose ``text`` equals *text*."""
    for child in widget.winfo_children():
        if isinstance(child, tk.Button):
            try:
                if str(child.cget("text")) == text:
                    return child
            except tk.TclError:
                pass
        found = _find_button(child, text)
        if found is not None:
            return found
    return None


class TestSingleControlStrip:
    """Exactly one control bar — SELECT ALL merged into the Run Controls strip."""

    def test_select_all_lives_inside_controls_panel(self, parent: tk.Frame) -> None:
        parent, _state, result = _build(parent)
        setup_state = result[2]
        panel = setup_state["controls_panel"]
        checkboxes = _select_all_checkbuttons(parent)
        assert len(checkboxes) == 1
        assert checkboxes[0].master is panel.control_strip

    def test_select_all_is_bound_to_the_driver_var(self, parent: tk.Frame) -> None:
        _parent, state, result = _build(parent)
        checkbox = _select_all_checkbox(result[2]["controls_panel"])
        assert str(checkbox.cget("variable")) == str(state.refinery_select_all_var)

    def test_mode_combo_shares_same_strip(self, parent: tk.Frame) -> None:
        _parent, _state, result = _build(parent)
        panel = result[2]["controls_panel"]
        assert panel.mode_combo.master is panel.control_strip
        assert panel.auto_start_btn.master is panel.control_strip
        assert panel.auto_end_btn.master is panel.control_strip

    def test_select_all_leads_the_strip(self, parent: tk.Frame) -> None:
        _parent, _state, result = _build(parent)
        panel = result[2]["controls_panel"]
        checkbox = _select_all_checkbox(panel)
        assert checkbox.grid_info()["column"] == 0
        # Existing controls shifted right to make room.
        mode_label = _find_label(panel, "Mode:")
        assert mode_label is not None
        assert mode_label.grid_info()["column"] == 1

    def test_no_duplicate_control_options(self, parent: tk.Frame) -> None:
        parent, _state, _result = _build(parent)
        texts = _descendant_texts(parent)
        assert texts.count("SELECT ALL") == 1
        assert texts.count("Mode:") == 1
        assert texts.count("Auto Start") == 1
        assert texts.count("Auto End") == 1
        assert texts.count("Clear Logs") == 1

    def test_output_folder_kept(self, parent: tk.Frame) -> None:
        parent, _state, _result = _build(parent)
        assert "Output folder (blank = in-place):" in _descendant_texts(parent)


class TestStageModeSelectors:
    """W5-1: the embedded REFINE tab shows the three stage-mode selectors."""

    def test_stage_mode_selectors_show_their_defaults(self, parent: tk.Frame) -> None:
        parent, _state, _result = _build(parent)
        texts = _descendant_texts(parent)
        assert texts.count("Execution Mode:") == 2
        assert texts.count("Select Mode:") == 1

        found: list[tuple[str, tuple[str, ...], str, str]] = []
        for widget in _descendants(parent):
            if not isinstance(widget, ttk.Combobox):
                continue
            values = tuple(str(value) for value in widget.cget("values"))
            if values not in (
                ("Dry Run", "Live Update"),
                ("Dry Run", "Normalize", "Lossless Normalize"),
            ):
                continue
            labels = [
                str(child.cget("text"))
                for child in widget.master.winfo_children()
                if isinstance(child, tk.Label)
            ]
            if not labels or labels[0] not in ("Execution Mode:", "Select Mode:"):
                continue
            found.append((labels[0], values, widget.get(), str(widget.cget("state"))))

        assert found == [
            (
                "Execution Mode:",
                ("Dry Run", "Live Update"),
                "Live Update",
                "disabled",
            ),
            (
                "Execution Mode:",
                ("Dry Run", "Live Update"),
                "Live Update",
                "disabled",
            ),
            (
                "Select Mode:",
                ("Dry Run", "Normalize", "Lossless Normalize"),
                "Normalize",
                "disabled",
            ),
        ]


def _descendants(widget: tk.Widget) -> list[tk.Widget]:
    """Every descendant widget, depth-first."""
    found: list[tk.Widget] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(_descendants(child))
    return found


class TestSelectAllBehaviour:
    """SELECT ALL toggles all five pipeline stage checkboxes.

    The toggle logic is driven via the stored ``refine_toggle_all`` callback
    rather than ``Checkbutton.invoke()`` so the tests are robust to the
    shared multi-root test environment (the checkbox widget and the Boolean
    vars can land on different Tcl interpreters; invoking the callback
    directly exercises the real command deterministically).
    """

    def test_selects_and_deselects_stages(self, parent: tk.Frame) -> None:
        _parent, state, result = _build(parent)
        setup_state = result[2]
        panel = setup_state["controls_panel"]
        stage_vars = setup_state["stage_vars"]
        toggle = panel.refine_toggle_all

        state.refinery_select_all_var.set(False)
        for var in stage_vars.values():
            var.set(False)
        toggle()  # reads var False -> all stages False
        assert not any(var.get() for var in stage_vars.values())

        state.refinery_select_all_var.set(True)
        toggle()  # reads var True -> all stages True
        assert all(var.get() for var in stage_vars.values())

    def test_write_guard_skips_unchanged_vars(self, parent: tk.Frame) -> None:
        """Regression/guard rail: a stage var is only written when its value
        actually differs, so a repeat click cannot spin an update loop."""
        _parent, state, result = _build(parent)
        setup_state = result[2]
        panel = setup_state["controls_panel"]
        stage_vars = setup_state["stage_vars"]
        toggle = panel.refine_toggle_all

        # In sync (var False, stages False): toggle target matches current
        # stage values -> zero writes.
        state.refinery_select_all_var.set(False)
        for var in stage_vars.values():
            var.set(False)

        counts: dict[str, int] = {name: 0 for name in stage_vars}

        def _count_writes(name: str) -> Callable[..., object]:
            def _inc(*_args: Any) -> None:
                counts[name] += 1

            return _inc

        for name, var in stage_vars.items():
            var.trace_add("write", _count_writes(name))

        toggle()
        assert counts == {name: 0 for name in stage_vars}
        assert not any(var.get() for var in stage_vars.values())

        # Out of sync (var True, stages False): one write per stage.
        state.refinery_select_all_var.set(True)
        toggle()
        assert counts == {name: 1 for name in stage_vars}
        assert all(var.get() for var in stage_vars.values())


class TestInjectionGuards:
    """_inject_select_all must be idempotent and safe for other tools."""

    def test_second_call_adds_no_duplicate(self, parent: tk.Frame) -> None:
        parent, state, result = _build(parent)
        _inject_select_all(result[2], state, result[1])
        assert len(_select_all_checkbuttons(parent)) == 1
        assert state.refinery_select_all_var.get() is False

    def test_missing_controls_panel_is_noop(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        state = AppState(master=parent)
        _inject_select_all({}, state, StageConfig())  # must not raise
        assert state.refinery_select_all_var.get() is False


class TestDefensiveStageDefaults:
    """REFINE stage cards must start unchecked, matching SELECT ALL.

    Regression: the stage checkboxes inherited their value from the
    persisted ``refinery_settings.json`` (all True), so they showed checked
    while SELECT ALL started unchecked. Startup now forces UI vars and the
    run source-of-truth (``config``) to the unchecked default in lockstep.
    """

    def test_all_stage_cards_unchecked_at_startup(self, parent: tk.Frame) -> None:
        _parent, _state, result = _build(parent)
        stage_vars = result[2]["stage_vars"]
        parent.update_idletasks()
        assert not any(var.get() for var in stage_vars.values())

    def test_config_matches_unchecked_ui(self, parent: tk.Frame) -> None:
        _parent, _state, result = _build(parent)
        config = result[1]
        stage_vars = result[2]["stage_vars"]
        for name, var in stage_vars.items():
            assert getattr(config, name) is False
            assert var.get() is False

    def test_select_all_can_turn_stages_on_with_config(self, parent: tk.Frame) -> None:
        _parent, state, result = _build(parent)
        stage_vars = result[2]["stage_vars"]
        config = result[1]
        panel = result[2]["controls_panel"]
        state.refinery_select_all_var.set(True)
        panel.refine_toggle_all()
        parent.update_idletasks()
        assert all(var.get() for var in stage_vars.values())
        assert all(getattr(config, name) for name in stage_vars)
        assert config.declick is True and config.normalise is True


def test_build_returns_launch_button_config_and_state(parent: tk.Frame) -> None:
    launch_btn, config, setup_state = _build(parent)[2]
    assert isinstance(launch_btn, tk.Button)
    assert str(launch_btn.cget("text")) == "LAUNCH REFINERY"
    assert hasattr(config, "declick")
    assert "controls_panel" in setup_state
    assert "stage_vars" in setup_state


class TestRefineModeCombo:
    """The REFINE tab's Mode combo must display and drive ``state.global_mode``.

    Regression: the embedded DriverControlsPanel previously created its own
    short-lived StringVar that was garbage-collected, leaving the box blank.
    The panel is now wired to the driver's persistent ``state.global_mode``,
    so the value always renders and stays in sync with the execution mode.
    """

    def test_mode_combo_displays_global_mode(self, parent: tk.Frame) -> None:
        parent, state, result = _build(parent)
        panel = result[2]["controls_panel"]
        parent.update_idletasks()
        assert panel.mode_combo.get() == "Dry Run"
        assert panel.mode_combo.cget("textvariable") == str(state.global_mode)

    def test_mode_combo_tracks_global_mode_changes(self, parent: tk.Frame) -> None:
        _parent, state, result = _build(parent)
        panel = result[2]["controls_panel"]
        state.global_mode.set("Live Update")
        parent.update_idletasks()
        assert panel.mode_combo.get() == "Live Update"


class TestDriverOwnedControlsEnabled:
    """Auto Start / Auto End / Clear Logs must be live and driver-bound.

    Regression: the embedded DriverControlsPanel is built for child tools
    and therefore starts with Auto Start and Clear Logs greyed out. Inside
    the REFINE tab the driver is the host, so these must be clickable and
    bound to the driver's state vars (exactly like the ENRICH tab strip),
    otherwise the toggles can never reach launch_refinery / arg_builder.
    """

    def test_auto_start_enabled_and_bound(self, parent: tk.Frame) -> None:
        _parent, state, result = _build(parent)
        panel = result[2]["controls_panel"]
        assert panel.auto_start_btn.cget("state") == "normal"
        assert str(panel.auto_start_btn.cget("variable")) == str(
            state.refinery_auto_start
        )

    def test_clear_logs_enabled_and_bound(self, parent: tk.Frame) -> None:
        _parent, state, result = _build(parent)
        panel = result[2]["controls_panel"]
        assert panel.clear_logs_btn.cget("state") == "normal"
        assert str(panel.clear_logs_btn.cget("variable")) == str(state.clear_logs_var)

    def test_auto_end_enabled_and_bound(self, parent: tk.Frame) -> None:
        _parent, state, result = _build(parent)
        panel = result[2]["controls_panel"]
        assert panel.auto_end_btn.cget("state") == "normal"
        assert str(panel.auto_end_btn.cget("variable")) == str(state.refinery_auto_end)

    def test_toggle_reaches_driver_state(self, parent: tk.Frame) -> None:
        _parent, state, result = _build(parent)
        panel = result[2]["controls_panel"]
        state.refinery_auto_start.set(False)
        panel.auto_start_btn.invoke()
        assert state.refinery_auto_start.get() is True
        state.clear_logs_var.set(False)
        panel.clear_logs_btn.invoke()
        assert state.clear_logs_var.get() is True

    def test_parallel_stays_inert(self, parent: tk.Frame) -> None:
        """The refinery runner path never exercises Parallel, so it stays
        greyed out rather than presenting a no-op control."""
        _parent, _state, result = _build(parent)
        panel = result[2]["controls_panel"]
        assert panel.parallel_btn.cget("state") == "disabled"

    def test_missing_controls_panel_is_noop(self, parent: tk.Frame) -> None:
        from master_driver.ui.refinery_tab import _activate_driver_run_controls

        state = AppState(master=parent)
        _activate_driver_run_controls({}, state)  # must not raise
        assert state.refinery_auto_start.get() is False


class TestRefineBrowseActions:
    """Browse callbacks feed the driver state vars through the security gate."""

    def _invoke_browse(self, panel: DriverControlsPanel) -> None:
        assert panel.browse_btn is not None
        panel.browse_btn.invoke()

    def test_browse_src_sets_valid_path(
        self,
        parent: tk.Frame,
        monkeypatch: Any,
        tmp_path: Path,
    ) -> None:
        _parent, state, result = _build(parent)
        panel = result[2]["controls_panel"]
        monkeypatch.setattr(
            refinery_tab.filedialog,
            "askdirectory",
            lambda **_kw: str(tmp_path),
        )
        self._invoke_browse(panel)
        assert state.refinery_source.get() == str(tmp_path)

    def test_browse_src_keeps_the_reported_album_folder(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        _parent, state, result = _build(parent)
        panel = result[2]["controls_panel"]
        folder = _reported_album_folder()
        monkeypatch.setattr(
            refinery_tab.filedialog,
            "askdirectory",
            lambda **_kw: folder,
        )
        self._invoke_browse(panel)
        assert state.refinery_source.get() == folder

    def test_browse_src_warns_on_invalid_path(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        _parent, state, result = _build(parent)
        panel = result[2]["controls_panel"]
        warned: list[str] = []
        monkeypatch.setattr(
            refinery_tab.filedialog,
            "askdirectory",
            lambda **_kw: r"C:\Music\..\Rock",  # directory traversal -> unsafe
        )
        monkeypatch.setattr(
            refinery_tab.messagebox,
            "showwarning",
            lambda title, _msg: warned.append(title),
        )
        self._invoke_browse(panel)
        assert warned == ["Invalid Path"]
        assert state.refinery_source.get() == ""

    def test_browse_output_sets_valid_path(
        self,
        parent: tk.Frame,
        monkeypatch: Any,
        tmp_path: Path,
    ) -> None:
        parent, state, result = _build(parent)
        # The injected output picker's button is the bare "Browse"; the
        # Run Controls panel's source picker is "Browse...".
        output_btn = _find_button(parent, "Browse")
        assert output_btn is not None
        assert _find_button(parent, "Browse...") is not None
        monkeypatch.setattr(
            refinery_tab.filedialog,
            "askdirectory",
            lambda **_kw: str(tmp_path),
        )
        output_btn.invoke()
        assert state.refinery_output.get() == str(tmp_path)

    def test_browse_output_keeps_the_reported_album_folder(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        parent, state, result = _build(parent)
        output_btn = _find_button(parent, "Browse")
        assert output_btn is not None
        folder = _reported_album_folder()
        monkeypatch.setattr(
            refinery_tab.filedialog,
            "askdirectory",
            lambda **_kw: folder,
        )
        output_btn.invoke()
        assert state.refinery_output.get() == folder


class TestResetProgress:
    """Reset Progress must gate on a source folder and confirmation."""

    def test_no_source_folder_shows_info(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        _parent, _state, result = _build(parent)
        infos: list[str] = []
        monkeypatch.setattr(
            refinery_tab.messagebox,
            "showinfo",
            lambda title, _msg: infos.append(title),
        )
        result[2]["reset_btn"].invoke()
        assert infos == ["Reset Progress"]

    def test_confirmed_reset_clears_completion_record(
        self,
        parent: tk.Frame,
        monkeypatch: Any,
        tmp_path: Path,
    ) -> None:
        _parent, state, result = _build(parent)
        state.refinery_source.set(str(tmp_path))
        calls: list[object] = []

        def _fake_registry(src: Path) -> "SimpleNamespace":
            calls.append(src)
            return SimpleNamespace(reset=lambda: calls.append("reset"))

        monkeypatch.setattr(
            "audio_refinery.core.registry.CompletionRegistry", _fake_registry
        )
        monkeypatch.setattr(
            refinery_tab.messagebox, "askyesno", lambda *_a, **_kw: True
        )
        result[2]["reset_btn"].invoke()
        assert calls == [tmp_path, "reset"]

    def test_declined_reset_never_touches_registry(
        self,
        parent: tk.Frame,
        monkeypatch: Any,
        tmp_path: Path,
    ) -> None:
        _parent, state, result = _build(parent)
        state.refinery_source.set(str(tmp_path))
        created: list[Path] = []

        def _fake_registry(src: Path) -> "SimpleNamespace":
            created.append(src)
            return SimpleNamespace(reset=lambda: None)

        monkeypatch.setattr(
            "audio_refinery.core.registry.CompletionRegistry", _fake_registry
        )
        monkeypatch.setattr(
            refinery_tab.messagebox, "askyesno", lambda *_a, **_kw: False
        )
        result[2]["reset_btn"].invoke()
        assert created == []
        assert state.refinery_source.get() == str(tmp_path)


class TestSelectAllGridGuard:
    """A non-gridded strip child must not block the SELECT ALL merge."""

    def test_packed_child_is_skipped(self, parent: tk.Frame) -> None:
        panel = DriverControlsPanel(
            tk.Frame(parent),
            source_var=tk.StringVar(parent),
            mode_var=tk.StringVar(parent, value="Dry Run"),
            auto_start_var=tk.BooleanVar(parent),
            auto_end_var=tk.BooleanVar(parent),
            clear_logs_var=tk.BooleanVar(parent),
            parallel_var=tk.BooleanVar(parent),
            on_browse=lambda: None,
        )
        hidden = tk.Label(panel.control_strip, text="hidden")
        hidden.grid(row=0, column=99)
        hidden.grid_remove()  # no longer grid-managed -> grid_info() empty
        state = AppState(master=parent)
        _inject_select_all({"controls_panel": panel}, state, StageConfig())
        assert getattr(panel, "refine_select_all_cb", None) is not None

    def test_toggle_without_stage_vars_does_not_snap_the_box_back_on(
        self, parent: tk.Frame
    ) -> None:
        panel = DriverControlsPanel(
            tk.Frame(parent),
            source_var=tk.StringVar(parent),
            mode_var=tk.StringVar(parent, value="Dry Run"),
            auto_start_var=tk.BooleanVar(parent),
            auto_end_var=tk.BooleanVar(parent),
            clear_logs_var=tk.BooleanVar(parent),
            parallel_var=tk.BooleanVar(parent),
            on_browse=lambda: None,
        )
        state = AppState(master=parent)
        _inject_select_all({"controls_panel": panel}, state, StageConfig())
        checkbox = _select_all_checkbox(panel)

        checkbox.invoke()
        assert state.refinery_select_all_var.get() is True

        checkbox.invoke()
        assert state.refinery_select_all_var.get() is False


class TestRunControlsGuardRails:
    """_activate_driver_run_controls must skip non-Checkbutton attributes."""

    def test_non_checkbutton_attrs_are_skipped(self, parent: tk.Frame) -> None:
        from master_driver.ui.refinery_tab import _activate_driver_run_controls

        panel = SimpleNamespace(
            auto_start_btn=tk.Label(parent),
            auto_end_btn=tk.Label(parent),
            clear_logs_btn=tk.Label(parent),
        )
        state = AppState(master=parent)
        _activate_driver_run_controls({"controls_panel": panel}, state)
        assert state.refinery_auto_start.get() is False


def _scales(widget: tk.Widget) -> list[tk.Scale]:
    """Every descendant Scale widget, depth-first."""
    found: list[tk.Scale] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Scale):
            found.append(child)
        found.extend(_scales(child))
    return found


class TestEnhancerCustomEditor:
    """The REFINE tab's Audio Enhancer stage uses the shared editor window.

    Regression: selecting Custom used to expand all 19 DSP controls inline
    (745 px), so the REFINE tab ran past the desktop height and the controls
    could not all be reached — the standalone tool had already moved them into
    a non-modal editor. Both entry points must now behave the same way.
    """

    def test_custom_adds_only_the_summary_row(self, parent: tk.Frame) -> None:
        parent, _state, result = _build(parent)
        setup_state = result[2]
        row = setup_state["dsp_row"]
        parent.update_idletasks()
        before = parent.winfo_reqheight()

        setup_state["preset_var"].set("Custom")
        parent.update_idletasks()

        assert row.winfo_manager() == "pack"
        assert parent.winfo_reqheight() - before < 150

    def test_custom_pick_opens_the_editor_window(self, parent: tk.Frame) -> None:
        _parent, _state, result = _build(parent)
        setup_state = result[2]
        combo = setup_state["enhance_preset_combo"]
        combo.set("Custom")
        combo.event_generate("<<ComboboxSelected>>")

        try:
            assert setup_state["dsp_panel"].is_open()
            assert setup_state["dsp_panel"].variable("compressor_ratio") is not None
        finally:
            setup_state["dsp_panel"].close()

    def test_builtin_pick_never_opens_the_editor(self, parent: tk.Frame) -> None:
        """Only Custom owns the editor — same rule as the standalone tool."""
        _parent, _state, result = _build(parent)
        setup_state = result[2]
        combo = setup_state["enhance_preset_combo"]
        panel = setup_state["dsp_panel"]
        assert not panel.is_open()

        try:
            combo.set("Aggressive")
            combo.event_generate("<<ComboboxSelected>>")
            assert not panel.is_open()
            assert setup_state["preset_var"].get() == "Aggressive"
        finally:
            panel.close()

    def test_stage_body_embeds_no_dsp_sliders(self, parent: tk.Frame) -> None:
        _parent, _state, result = _build(parent)
        setup_state = result[2]
        body = setup_state["dsp_row"].master
        assert _scales(body) == []
        assert _find_button(body, "Configure Custom DSP\u2026") is not None

    def test_editor_edits_reach_the_run_config(self, parent: tk.Frame) -> None:
        """The panel mirrors into the StageConfig the pipeline reads."""
        _parent, _state, result = _build(parent)
        setup_state = result[2]
        config = result[1]
        panel = setup_state["dsp_panel"]
        panel.open()
        try:
            var = panel.variable("compressor_ratio")
            assert var is not None
            var.set(7.0)
            assert config.enhance_params.compressor_ratio == 7.0
        finally:
            panel.close()


class TestSaveSettings:
    """save_settings delegates to the shared settings writer."""

    def test_delegates_config(self, monkeypatch: Any) -> None:
        config = StageConfig()
        saved: list[StageConfig] = []
        monkeypatch.setattr(
            refinery_tab, "_save_settings", lambda cfg: saved.append(cfg)
        )
        refinery_tab.save_settings(config)
        assert saved == [config]


def test_select_all_reads_the_model_stage_list(parent: tk.Frame) -> None:
    """F-S1 follow-up: select-all iterates the model's one stage list."""
    from audio_refinery.core.models import REFINERY_STAGES

    _parent, _state, result = _build(parent)
    stage_vars = result[2]["stage_vars"]

    assert set(stage_vars) == {name for _field, name in REFINERY_STAGES}
    assert not hasattr(refinery_tab, "_REFINERY_STAGES")


def test_the_scope_switch_is_the_drivers_own_variable(parent: tk.Frame) -> None:
    """The embedded Setup tab binds the Driver's var, not a private copy (REC-3)."""
    _parent, state, result = _build(parent)

    assert result[2]["recursive"] is state.refinery_recursive


class TestPreviewDecisions:
    """The embedded read-only actions must be live and report through the panel.

    Regression: ``build()`` never passed ``on_preview_best_audio`` or
    ``on_analyse_noise``, and ``setup_tab`` disables a button whose host gives it
    no action, so both embedded buttons shipped greyed out while the Master
    Driver guide said the preview reports what Best Audio would decide.
    """

    def test_the_preview_button_is_live(self, parent: tk.Frame) -> None:
        parent, _state, _result = _build(parent)
        button = _find_button(parent, "Preview decisions")
        assert button is not None
        assert button.cget("state") == "normal"

    def test_the_noise_analysis_is_live_while_auto_decides(
        self, parent: tk.Frame
    ) -> None:
        """Changed in 3.4.0: Auto greys the noise card, not its Analyse button.

        Ticking the noise stage's Auto box is when a user wants to see the
        noise the run would decide on, so the report must stay reachable.
        """
        parent, _state, result = _build(parent)
        result[2]["apply_auto_stages"](["reduce_noise"])
        parent.update_idletasks()

        button = _find_button(parent, "Analyse noise")
        assert button is not None
        assert button.cget("state") == "normal"

    def test_the_panel_owns_a_preview_runner(self, parent: tk.Frame) -> None:
        _parent, _state, result = _build(parent)
        assert isinstance(result[2]["preview_runner"], setup_tab.SlowActionRunner)
        assert isinstance(result[2]["noise_runner"], setup_tab.SlowActionRunner)

    def test_the_preview_measures_the_drivers_folder(
        self, parent: tk.Frame, monkeypatch: Any, tmp_path: Path
    ) -> None:
        from pydub import AudioSegment

        album = tmp_path / "Album"
        album.mkdir()
        AudioSegment.silent(duration=1000).export(
            str(album / "01 - Track.wav"), format="wav"
        )
        parent, state, result = _build(parent)
        config = result[1]
        config.trim = True
        config.auto_stages = ("trim",)
        state.refinery_source.set(str(tmp_path))
        # The preview reads what the run would read (REC-3).
        state.refinery_recursive.set(True)
        reports: list[str] = []

        def _start(work: Callable[..., str]) -> None:
            reports.append(work(lambda *_args: None))

        monkeypatch.setattr(result[2]["preview_runner"], "start", _start)
        button = _find_button(parent, "Preview decisions")
        assert button is not None
        button.invoke()

        assert reports and "01 - Track.wav (measured " in reports[0]

    def test_analyse_noise_is_live_and_reports(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        # A saved Best Audio selection locks a stage's controls while its Auto
        # box is ticked, so the panel is built from a fresh config here: the
        # test is about the wiring, not the developer's settings file (D-25).
        monkeypatch.setattr(refinery_tab, "_load_settings", StageConfig)
        parent, state, result = _build(parent)
        button = _find_button(parent, "Analyse noise")
        assert button is not None
        assert button.cget("state") == "normal"
        reports: list[str] = []

        def _start(work: Callable[..., str]) -> None:
            reports.append(work(lambda *_args: None))

        monkeypatch.setattr(result[2]["noise_runner"], "start", _start)
        state.refinery_source.set("")
        button.invoke()

        assert reports == ["Choose a source folder first."]

    def test_the_analysis_lands_in_the_stage_card(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        """The report reaches the noise card itself, through the real runner."""
        monkeypatch.setattr(refinery_tab, "_load_settings", StageConfig)
        parent, state, result = _build(parent)
        state.refinery_source.set("")

        button = _find_button(parent, "Analyse noise")
        assert button is not None
        button.invoke()

        report = result[2]["noise_widgets"]["analyse_result"]
        assert _settle(parent, lambda: bool(report.get()))
        assert report.get() == "Choose a source folder first."
