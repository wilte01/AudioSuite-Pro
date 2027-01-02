# Changed in 3.0.0: the tab's scrolling area and pinned launch row are locked
# (F-M1 order #3 follow-up).
# Changed in 2.7.0: the EQ panel's table, curve and write-back are locked (F-S1).
"""Tests for audio_refinery.ui.setup_tab.
Changed in 1.1.0: added EnhancementParams field-parity tests and a
slider-to-config sync regression test (D24).

Changed in 2.3.1: carries this window's change for its module (see
CHANGELOG.md and TECHNICAL_CHANGELOG.md).

Changed in 2.8.0: the Noise Reduction panel's engine choice is locked - a
restored neural setup shows neural with only its own controls packed, and an
edit writes the params back through the same update function.
Changed in 2.9.0: the Best Audio row is locked - the bulk box, the per-stage
Auto boxes and the read-only preview, all of which leave the stage toggles
and the presets as the user left them.

Changed in 2.9.0: the tab is built into the shared ``parent`` fixture and the
editor dialogs it opens are children of that tab, so the fixture destroys them
with it and the module no longer declares ``clean_shared_root``.

Changed in 3.3.0: locks the scrolling stage column - the eight cards sit in it,
the launch row is reserved before it so BEGIN REFINERY keeps its height, and
the tab fits the 850x950 window it opens at.  The Dynamics and EQ cards are
locked to sliders for every bounded number, with no typed field left behind.
Changed in 3.5.1: Phase 3 moves the stage explanations into the guide and
locks the Guide links and short control labels.

Changed in 3.6.0: locks the engine picker, DPDFNet and the broadband switch.
Changed in 3.7.0: locks the dependency order of the Trim, EQ and Normalise
panels through visible pack/grid layout order (D43).
Changed in 4.1.0: locks the three stage-mode selectors and their defaults on
both the standalone and embedded Setup tab (W5-1).
Changed in 4.1.0: locks the standalone Setup tab's SELECT ALL checkbox at the
front of the Run Controls strip and its live Clear Logs option.
"""

from __future__ import annotations

import gc
import itertools
import time
import tkinter as tk
from tkinter import ttk
from typing import Any
from unittest.mock import MagicMock

import pytest

from audio_suite_shared import ui_common
from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from tests.layout_order import layout_widgets

_MODE_VAR_IDS = itertools.count()


def _mode_var(parent: tk.Misc, value: str) -> tk.StringVar:
    """Create a mode variable with a stable, unique Tcl name, bound to the
    supplied parent's interpreter (not ``tk._default_root``)."""
    return tk.StringVar(
        parent, value=value, name=f"_test_mode_cbo_{next(_MODE_VAR_IDS)}"
    )


def _make_app() -> object:
    """Build a minimal AudioRefineryApp-like stub for testing."""
    app = object.__new__(type("Stub", (), {}))
    app.root = MagicMock(spec=tk.Tk)
    app.source_path = tk.StringVar()
    app.output_path = tk.StringVar()
    app.auto_start_var = tk.BooleanVar(value=False)
    app.auto_end_var = tk.BooleanVar(value=False)
    app.clear_logs_var = tk.BooleanVar(value=False)
    app.parallel_var = tk.BooleanVar(value=False)
    return app


class TestStagePanelSync:
    """Declick, Trim and Normalise controls write back into the stage params.

    Regression (U-04): until 2.6.0 each of those three panels bound a
    throwaway Tk variable, so moving REFINE's Click Sensitivity, Trim
    Threshold or Target LUFS slider changed a value the pipeline never read and
    the run used the stored setting. The panels' variables are captured here
    through the shared builders they hand their widgets, then set, and the
    config the pipeline reads is asserted.
    """

    def _build(self, parent: tk.Frame, config: Any) -> dict[str, Any]:
        from audio_refinery.ui import setup_tab

        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

    def _capture(self, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
        """Record the variables each embedded panel binds its widgets to."""
        import audio_normalizer.ui.setup_tab as normalise_ui
        import pop_click_remover.ui.setup_tab as declick_ui
        import silence_trimmer.ui.setup_tab as trim_ui

        captured: dict[str, Any] = {}

        original_declick = declick_ui.build_config_panel
        original_trim = trim_ui.build_config_panel
        original_normalise = normalise_ui.build_config_panel

        def capture_declick(
            parent: tk.Misc,
            run_mode: tk.StringVar | None,
            sensitivity: tk.DoubleVar,
            max_width: tk.IntVar,
        ) -> None:
            captured["sensitivity"] = sensitivity
            captured["max_width"] = max_width
            return original_declick(parent, run_mode, sensitivity, max_width)

        def capture_trim(
            parent: tk.Misc,
            run_mode: tk.StringVar | None,
            threshold: tk.IntVar,
            fade: tk.BooleanVar,
            fade_in: tk.IntVar,
            fade_out: tk.IntVar,
        ) -> None:
            captured["threshold"] = threshold
            captured["fade"] = fade
            captured["fade_in"] = fade_in
            captured["fade_out"] = fade_out
            return original_trim(parent, run_mode, threshold, fade, fade_in, fade_out)

        def capture_normalise(
            parent: tk.Misc,
            run_mode: tk.StringVar | None,
            target_lufs: tk.DoubleVar,
            tolerance: tk.DoubleVar,
            true_peak: tk.DoubleVar | None = None,
            lra: tk.DoubleVar | None = None,
        ) -> None:
            captured["target_lufs"] = target_lufs
            captured["tolerance"] = tolerance
            captured["true_peak"] = true_peak
            captured["lra"] = lra
            return original_normalise(
                parent,
                run_mode,
                target_lufs,
                tolerance,
                true_peak=true_peak,
                lra=lra,
            )

        monkeypatch.setattr(declick_ui, "build_config_panel", capture_declick)
        monkeypatch.setattr(trim_ui, "build_config_panel", capture_trim)
        monkeypatch.setattr(normalise_ui, "build_config_panel", capture_normalise)
        return captured

    def test_declick_sliders_write_back(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        captured = self._capture(monkeypatch)
        self._build(parent, config)

        captured["sensitivity"].set(0.05)
        captured["max_width"].set(7)

        assert config.declick_params.sensitivity == 0.05
        assert config.declick_params.max_width_ms == 7

    def test_trim_controls_write_back(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        captured = self._capture(monkeypatch)
        self._build(parent, config)

        captured["threshold"].set(-35)
        captured["fade"].set(True)
        captured["fade_in"].set(250)
        captured["fade_out"].set(750)

        assert config.trim_params.threshold == -35
        assert config.trim_params.apply_fade is True
        assert config.trim_params.fade_in_ms == 250
        assert config.trim_params.fade_out_ms == 750

    def test_normalise_controls_write_back(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        captured = self._capture(monkeypatch)
        self._build(parent, config)

        captured["target_lufs"].set(-18.0)
        captured["tolerance"].set(1.2)
        captured["true_peak"].set(-3.0)
        captured["lra"].set(7.0)

        assert config.normalise_params.target_lufs == -18.0
        assert config.normalise_params.tolerance == 1.2
        assert config.normalise_params.true_peak == -3.0
        assert config.normalise_params.lra == 7.0

    def test_normalise_strategy_choice_writes_back(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab

        config = StageConfig()
        self._capture(monkeypatch)
        # Build into this test's own frame so the session-scoped root's other
        # widgets (other tests' mode combos) cannot match the search.
        setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

        combos: list[ttk.Combobox] = [
            widget
            for widget in _walk(parent, ttk.Combobox)
            if isinstance(widget, ttk.Combobox)
            and "Lossless (MP3 global gain)" in tuple(widget.cget("values"))
        ]
        assert len(combos) == 1

        combos[0].set("Lossless (MP3 global gain)")

        assert config.normalise_params.mode == "lossless"


class TestStageModeSelectors:
    """W5-1: the three stage-mode selectors keep their defaults in both modes."""

    @pytest.mark.parametrize("embedded", [False, True])
    def test_stage_mode_selectors_keep_their_defaults_after_collection(
        self, parent: tk.Frame, embedded: bool
    ) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab

        setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=tk.StringVar(),
            config=StageConfig(),
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
            embedded=embedded,
        )
        gc.collect()

        found: list[tuple[str, tuple[str, ...], str, str]] = []
        for widget in _walk(parent, ttk.Combobox):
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


class TestSetupTabBuild:
    """Tests for setup_tab.build() return value and panel embedding."""

    def test_returns_dict(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        assert isinstance(result, dict)

    def test_dict_has_start_btn(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        assert "start_btn" in result
        assert isinstance(result["start_btn"], tk.Button)

    def test_dict_has_reset_btn(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        assert "reset_btn" in result
        assert isinstance(result["reset_btn"], tk.Button)

    def test_dict_has_controls_panel(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        assert "controls_panel" in result
        assert isinstance(result["controls_panel"], DriverControlsPanel)

    def test_panel_source_label(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        panel: DriverControlsPanel = result["controls_panel"]
        texts = [
            child.cget("text")
            for child in panel.winfo_children()
            if isinstance(child, tk.Label)
        ]
        assert "Source Music Directory:" in texts

    def test_panel_mode_label(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        panel: DriverControlsPanel = result["controls_panel"]

        def _descendant_texts(w: tk.Widget) -> list[str]:
            texts: list[str] = []
            for child in w.winfo_children():
                try:
                    texts.append(str(child.cget("text")))
                except Exception:
                    # cget("text") is invalid on some widget types (e.g.
                    # ttk.Progressbar) — skip widgets without a text option.
                    pass
                texts.extend(_descendant_texts(child))
            return texts

        assert "Mode:" in _descendant_texts(panel)

    def test_panel_checkbox_labels(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        panel: DriverControlsPanel = result["controls_panel"]

        def _descendant_texts(w: tk.Widget) -> list[str]:
            texts: list[str] = []
            for child in w.winfo_children():
                try:
                    texts.append(str(child.cget("text")))
                except Exception:
                    # cget("text") is invalid on some widget types (e.g.
                    # ttk.Progressbar) — skip widgets without a text option.
                    pass
                texts.extend(_descendant_texts(child))
            return texts

        all_texts = _descendant_texts(panel)
        assert "Auto Start" in all_texts
        assert "Auto End" in all_texts
        assert "Clear Logs" in all_texts
        assert "Parallel" in all_texts

    def test_driver_locked_disables_widgets(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
            driver_locked=True,
        )
        panel: DriverControlsPanel = result["controls_panel"]
        assert str(panel.source_entry.cget("state")) == "disabled"
        assert str(panel.mode_combo.cget("state")) == "disabled"
        assert str(panel.auto_start_btn.cget("state")) == "disabled"
        assert str(panel.clear_logs_btn.cget("state")) == "disabled"

    def test_standalone_keeps_source_editable(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
            driver_locked=False,
        )
        panel: DriverControlsPanel = result["controls_panel"]
        assert str(panel.source_entry.cget("state")) == "normal"
        assert str(panel.mode_combo.cget("state")) == "readonly"

    def test_source_var_bound(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        src_var = tk.StringVar(value="/test/music")
        config = StageConfig()
        result = build(
            parent=parent,
            source_path=src_var,
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        panel: DriverControlsPanel = result["controls_panel"]
        parent.update_idletasks()
        assert src_var.get() == "/test/music"
        assert panel.source_entry.cget("textvariable") == str(src_var)

    def test_output_path_row_present(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        out_var = tk.StringVar(value="/output")
        build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=out_var,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        assert out_var.get() == "/output"

    def test_mode_combo_displays_default_when_no_var_passed(
        self, parent: tk.Frame
    ) -> None:
        """Regression: the Mode combo must not render blank.

        A bare inline StringVar passed to the combobox is garbage-collected
        (its Tcl variable is destroyed), which leaves the box empty. The
        panel must keep the default mode var alive so "Dry Run" displays.
        """
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        panel: DriverControlsPanel = result["controls_panel"]
        gc.collect()
        parent.update_idletasks()
        assert panel.mode_combo.get() == "Dry Run"

    def test_mode_combo_uses_passed_mode_var(self, parent: tk.Frame) -> None:
        """The Mode combo binds the caller's var and reflects its value."""
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        mode_var = _mode_var(parent, "Live Update")
        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
            mode_var=mode_var,
        )
        panel: DriverControlsPanel = result["controls_panel"]
        gc.collect()
        parent.update_idletasks()
        assert panel.mode_combo.get() == "Live Update"
        assert panel.mode_combo.cget("textvariable") == str(mode_var)

    def test_mode_combo_tracks_mode_var_changes(self, parent: tk.Frame) -> None:
        """Changing the bound var updates the displayed Mode value."""
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        mode_var = _mode_var(parent, "Dry Run")
        config = StageConfig()
        result = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
            mode_var=mode_var,
        )
        panel: DriverControlsPanel = result["controls_panel"]
        mode_var.set("Live Update")
        parent.update_idletasks()
        assert panel.mode_combo.get() == "Live Update"


class TestPluginsCardStaysCompact:
    """The plugin card made the tab taller than a screen when it always showed."""

    def test_the_card_adds_one_header_row_until_settings_is_opened(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui.setup_tab import build

        widgets = build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=StageConfig(),
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        card = widgets["plugins_panel"]
        # Collapsed: the body exists but is not packed, so the tab's height is
        # the one it had before the plugin stage existed.
        assert card["body"].winfo_manager() == ""
        assert not isinstance(widgets["frame"].master, tk.Canvas)
        card["toggle"]()
        parent.update_idletasks()
        assert card["body"].winfo_manager() == "pack"
        card["toggle"]()
        parent.update_idletasks()
        assert card["body"].winfo_manager() == ""


class TestEnhanceParamsFieldParity:
    """D12: the enhancer/refinery/params classes must not drift.

    ``_build_enhance_panel`` casts the refinery's ``EnhanceParams`` to the
    enhancer's ``EnhancementParams`` (``setup_tab.py``) before handing it to
    ``build_dsp_sliders``. A field present on one class but not another is a
    runtime ``AttributeError`` that mypy cannot see through the ``cast``, so
    this guard pins the three field sets in lockstep.
    """

    _EFFECT_FIELDS = frozenset(
        {"reverse", "karaoke", "karaoke_strength", "phaser", "flanger", "chorus"}
    )

    def test_dsp_models_and_enhancer_fields_identical(self) -> None:
        from audio_enhancer.core.models import EnhancementParams as EnhancerParams
        from audio_suite_shared.dsp_models import EnhancementParams as SharedParams

        assert set(SharedParams.__dataclass_fields__) == set(
            EnhancerParams.__dataclass_fields__
        )

    def test_refinery_is_superset_plus_preset(self) -> None:
        from audio_enhancer.core.models import EnhancementParams as EnhancerParams
        from audio_refinery.core.models import EnhanceParams

        refinery = set(EnhanceParams.__dataclass_fields__)
        enhancer = set(EnhancerParams.__dataclass_fields__)
        assert refinery - enhancer == {"preset"}
        assert enhancer - refinery == set()

    def test_effect_fields_present_on_all_three(self) -> None:
        from audio_enhancer.core.models import EnhancementParams as EnhancerParams
        from audio_refinery.core.models import EnhanceParams
        from audio_suite_shared.dsp_models import EnhancementParams as SharedParams

        for cls in (SharedParams, EnhancerParams, EnhanceParams):
            assert self._EFFECT_FIELDS <= set(cls.__dataclass_fields__), cls.__name__

    def test_effect_defaults_off_and_consistent(self) -> None:
        from audio_enhancer.core.models import EnhancementParams as EnhancerParams
        from audio_refinery.core.models import EnhanceParams
        from audio_suite_shared.dsp_models import EnhancementParams as SharedParams

        builders = (SharedParams, EnhancerParams, EnhanceParams)
        for field in self._EFFECT_FIELDS:
            values = {getattr(cls(), field) for cls in builders}
            assert len(values) == 1, f"{field} defaults differ across classes"
            only = next(iter(values))
            if field == "karaoke_strength":
                assert only == 1.0
            else:
                assert only is False


def _walk(widget: tk.Misc, kind: type) -> list[tk.Misc]:
    """Every descendant of *widget* that is an instance of *kind*."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found.extend(_walk(child, kind))
    return found


class TestEnhancePanelSync:
    """The enhance stage's editor must write back to the run config.

    D24's regression (sliders writing to a discarded dict) now runs through the
    shared ``CustomDspPanel``: the panel reports every change — widget or
    preset — and the stage mirrors the full value set into
    ``config.enhance_params``, which is what the pipeline reads. Before that it
    synced one variable at a time from the inline sliders.
    """

    def _build(self, parent: tk.Frame, config: object) -> dict:
        from audio_refinery.ui import setup_tab

        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

    def _open_panel(self, state: dict) -> object:
        panel = state["dsp_panel"]
        panel.open()
        return panel

    def test_slider_edit_writes_back_to_config(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        state = self._build(parent, config)
        panel = self._open_panel(state)

        var = panel.variable("compressor_ratio")
        assert var is not None
        var.set(9.0)

        assert config.enhance_params.compressor_ratio == 9.0

    def test_effect_toggle_writes_back_to_config(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        state = self._build(parent, config)
        panel = self._open_panel(state)

        for field in ("reverse", "karaoke", "phaser", "flanger", "chorus"):
            var = panel.variable(field)
            assert var is not None
            var.set(True)
        strength = panel.variable("karaoke_strength")
        assert strength is not None
        strength.set(0.4)

        assert config.enhance_params.reverse is True
        assert config.enhance_params.karaoke_strength == 0.4
        assert config.enhance_params.chorus is True

    def test_preset_switch_does_not_reset_the_effects(self, parent: tk.Frame) -> None:
        """D13: a named preset supplies the 13 base fields only."""
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        state = self._build(parent, config)
        panel = self._open_panel(state)
        reverse = panel.variable("reverse")
        assert reverse is not None
        reverse.set(True)

        state["preset_var"].set("Mild")

        assert config.enhance_params.reverse is True
        assert config.enhance_params.preset == "Mild"

    def test_stage_body_holds_no_inline_controls(self, parent: tk.Frame) -> None:
        """The 19 controls must live in the editor, not in the stage body."""
        from audio_refinery.core.models import StageConfig

        state = self._build(parent, StageConfig())
        body = state["dsp_row"].master
        assert _walk(body, tk.Scale) == []
        assert _walk(body, tk.Checkbutton) == []
        assert state["dsp_panel"].variable("compressor_ratio") is None

    def test_custom_pick_opens_the_shared_editor(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        state = self._build(parent, StageConfig())
        combo = state["enhance_preset_combo"]
        combo.set("Custom")
        combo.event_generate("<<ComboboxSelected>>")

        assert state["dsp_panel"].is_open()

    def test_custom_mode_adds_only_the_summary_row(self, parent: tk.Frame) -> None:
        """Regression for the REFINE tab overflow: Custom must stay compact."""
        from audio_refinery.core.models import StageConfig

        state = self._build(parent, StageConfig())
        body = state["dsp_row"].master
        parent.update_idletasks()
        before = body.winfo_reqheight()

        state["preset_var"].set("Custom")
        parent.update_idletasks()

        # The row appears (summary + button, well under 150 px); the old inline
        # panel added 745 px here and pushed the tab past the desktop height.
        assert state["dsp_row"].winfo_manager() == "pack"
        assert body.winfo_reqheight() - before < 150

    def test_output_gain_row_hidden_while_normaliser_is_enabled(
        self, parent: tk.Frame
    ) -> None:
        """The Normaliser owns the final level, so the row is hidden."""
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.normalise = True
        state = self._build(parent, config)
        panel = self._open_panel(state)
        dialog = panel.open()

        def output_gain_row() -> tk.Misc | None:
            for label in _walk(dialog, tk.Label):
                if str(label.cget("text")).startswith("Output Gain"):
                    return label.master
            return None

        row = output_gain_row()
        assert row is not None
        assert row.winfo_manager() == ""

        config.normalise = False
        state["normalise_toggle_cb"]()
        assert row.winfo_manager() == "pack"


class TestEqPanel:
    """The EQ table and curve are two views of the rack the run renders (F-S1)."""

    def _build(self, parent: tk.Frame, config: Any) -> dict[str, Any]:
        from audio_refinery.ui import setup_tab

        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

    def test_the_stage_and_its_refresh_are_registered(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        state = self._build(parent, StageConfig())

        assert "eq" in state["stage_vars"]
        assert callable(state["eq_refresh"])
        assert state["eq_tree"].get_children() == ()

    def test_a_loaded_rack_reaches_the_table_and_the_measured_curve(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_suite_shared.dsp_eq import EqBand, EqSettings, response_curve

        config = StageConfig(
            eq=True,
            eq_params=EqSettings(bands=(EqBand("peaking", 1000.0, 6.0, 1.0),)),
        )

        state = self._build(parent, config)
        state["eq_refresh"]()

        assert len(state["eq_tree"].get_children()) == 1
        freqs, curve = state["eq_curve"]
        expected = response_curve(config.eq_params, freqs)
        assert max(abs(a - b) for a, b in zip(curve, expected)) < 1e-9
        nearest = min(range(len(freqs)), key=lambda i: abs(freqs[i] - 1000.0))
        assert curve[nearest] == pytest.approx(6.0, abs=0.5)

    def test_adding_a_band_writes_the_run_config(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_suite_shared.dsp_eq import EqBand

        config = StageConfig(eq=True)
        state = self._build(parent, config)
        entries = state["eq_entries"]
        entries["kind"].set("highshelf")
        entries["freq"].set("8000")
        entries["gain"].set("-3.5")
        entries["q"].set("0.8")

        state["eq_add"]()

        assert config.eq_params.bands == (EqBand("highshelf", 8000.0, -3.5, 0.8),)
        assert len(state["eq_tree"].get_children()) == 1

    def test_the_band_numbers_are_sliders_not_typed_fields(
        self, parent: tk.Frame
    ) -> None:
        """Hz, dB and Q slide; none of them is typed into a band row."""
        from audio_refinery.core.models import StageConfig

        config = StageConfig(eq=True)
        state = self._build(parent, config)
        widgets = layout_widgets(parent)
        typed = {
            str(widget.cget("textvariable"))
            for widget in widgets
            if isinstance(widget, tk.Entry)
        }
        scales = [widget for widget in widgets if isinstance(widget, tk.Scale)]

        assert len(scales) >= 3, "the band row built fewer than three sliders"
        for key in ("freq", "gain", "q"):
            assert str(state["eq_entries"][key]) not in typed, (
                f"{key} still has a typed entry"
            )

    def test_an_invalid_band_is_refused_without_touching_the_rack(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig(eq=True)
        state = self._build(parent, config)
        state["eq_entries"]["freq"].set("90000")

        state["eq_add"]()

        assert config.eq_params.bands == ()
        assert state["eq_tree"].get_children() == ()


def _walk_labels(widget: Any) -> list[tk.Label]:
    """Return every Label under *widget*, depth first."""
    found: list[tk.Label] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Label):
            found.append(child)
        found.extend(_walk_labels(child))
    return found


class TestDynamicsPanel:
    """The eight controls write the settings object the stage renders (F-S2)."""

    def _build(self, parent: tk.Frame, config: Any) -> dict[str, Any]:
        from audio_refinery.ui import setup_tab

        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

    def test_the_eight_controls_are_sliders_not_typed_fields(
        self, parent: tk.Frame
    ) -> None:
        """Every bounded number in the panel is a slider, with no typed entry."""
        from audio_refinery.core.models import StageConfig

        config = StageConfig(dynamics=True)
        state = self._build(parent, config)
        widgets = layout_widgets(parent)
        bound = {
            str(widget.cget("variable"))
            for widget in widgets
            if isinstance(widget, tk.Scale)
        }
        typed = {
            str(widget.cget("textvariable"))
            for widget in widgets
            if isinstance(widget, tk.Entry)
        }

        for name, slider_var in state["dynamics_sliders"].items():
            assert str(slider_var) in bound, f"{name} is not bound to a slider"
            assert str(state["dynamics_entries"][name]) not in typed, (
                f"{name} still has a typed entry"
            )

    def test_the_stage_joins_select_all_with_all_eight_controls(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        state = self._build(parent, config)
        entries = state["dynamics_entries"]

        assert state["stage_vars"]["dynamics"] is not None
        assert set(entries) == {
            "threshold_db",
            "ratio",
            "attack_ms",
            "release_ms",
            "makeup_db",
            "ceiling_dbtp",
            "lookahead_ms",
            "limiter_release_ms",
        }
        assert (
            entries["threshold_db"].get()
            == f"{config.compressor_params.threshold_db:g}"
        )
        assert (
            entries["ceiling_dbtp"].get() == f"{config.limiter_params.ceiling_dbtp:g}"
        )

    def test_the_pipeline_order_is_a_guide_link(self, parent: tk.Frame) -> None:
        """The stage-order subtitle becomes a Guide link to the guide."""
        from audio_refinery.core.models import StageConfig

        self._build(parent, StageConfig())
        links = _walk(parent, GuideLink)
        assert any(
            link.target_key == "audio_refinery.overview.stage_order" for link in links
        )
        labels = [str(label.cget("text")) for label in _walk_labels(parent)]
        assert not any(text.startswith("Single-pass pipeline") for text in labels)

    def test_an_edit_writes_the_pair_the_pipeline_renders(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig(dynamics=True)
        state = self._build(parent, config)
        entries = state["dynamics_entries"]
        entries["threshold_db"].set("-24")
        entries["ratio"].set("6")
        entries["attack_ms"].set("5")
        entries["release_ms"].set("200")
        entries["makeup_db"].set("3")
        entries["ceiling_dbtp"].set("-2")
        entries["lookahead_ms"].set("10")
        entries["limiter_release_ms"].set("300")

        assert config.compressor_params.threshold_db == -24.0
        assert config.compressor_params.ratio == 6.0
        assert config.compressor_params.attack_ms == 5.0
        assert config.compressor_params.release_ms == 200.0
        assert config.compressor_params.makeup_db == 3.0
        assert config.limiter_params.ceiling_dbtp == -2.0
        assert config.limiter_params.lookahead_ms == 10.0
        assert config.limiter_params.release_ms == 300.0
        assert state["dynamics_status"].get() == ""

    def test_a_refused_value_is_reported_and_left_out_of_the_run(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig(dynamics=True)
        state = self._build(parent, config)
        before = config.limiter_params

        state["dynamics_entries"]["ceiling_dbtp"].set("5")

        assert config.limiter_params == before
        assert "outside" in state["dynamics_status"].get()

    def test_a_non_number_is_refused_without_touching_the_pair(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig(dynamics=True)
        state = self._build(parent, config)
        before = config.compressor_params

        state["dynamics_entries"]["ratio"].set("4x")

        assert config.compressor_params == before
        assert "number" in state["dynamics_status"].get()


class TestPhase3GuideLinks:
    """The Setup tab links each moved stage explanation to its guide section."""

    def _build(self, parent: tk.Frame, config: Any) -> dict[str, Any]:
        from audio_refinery.ui import setup_tab

        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

    def test_every_stage_explanation_has_its_guide_link(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        self._build(parent, StageConfig())
        keys = {link.target_key for link in _walk(parent, GuideLink)}
        expected = {
            "audio_refinery.overview.stage_order",
            "audio_refinery.setup.subfolders",
            "audio_refinery.best_audio",
            "audio_refinery.trim.stream_copy",
            "audio_refinery.noise.profile",
            "audio_refinery.noise.neural",
            "audio_refinery.noise.dpdfnet",
            "audio_refinery.eq.bypass",
            "audio_refinery.dynamics",
            "audio_refinery.normalise.target_mode",
            "audio_refinery.normalise.strategy",
            "audio_refinery.normalise.album",
            "audio_refinery.normalise.tolerance",
            "audio_refinery.plugins.worker",
        }
        assert expected <= keys, f"missing guide links: {sorted(expected - keys)}"

    def test_compound_control_labels_keep_only_the_control_words(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        self._build(parent, StageConfig())
        texts = {
            str(widget.cget("text"))
            for widget in _walk(parent, tk.Checkbutton)
            if widget.cget("text")
        }
        assert {
            "Stream copy",
            "Allow 16-bit output",
            "Bypass",
            "Album loudness",
        } <= texts
        assert not any("frame-accurate" in text for text in texts)
        assert not any("one gain for the whole folder" in text for text in texts)


class TestNoiseEnginePanel:
    """A restored neural setup shows the engine, through the edit path (2.8.0)."""

    def _build(self, parent: tk.Frame, config: Any) -> dict[str, Any]:
        from audio_refinery.ui import setup_tab

        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

    def test_a_restored_neural_engine_narrows_the_panel(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.noise_reduction_params.broadband_engine = "rnnoise"
        config.noise_reduction_params.neural_amount = 0.4

        widgets = self._build(parent, config)["noise_widgets"]

        assert widgets["engine"].get() == "rnnoise"
        assert widgets["amount"].get() == 40
        assert widgets["neural_frame"].winfo_manager() == "pack"
        assert widgets["allow_row"].winfo_manager() == "pack"
        assert widgets["dpdfnet_note"].winfo_manager() == ""
        assert widgets["spectral_frame"].winfo_manager() == ""

    def test_a_restored_dpdfnet_engine_shows_its_own_controls(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.noise_reduction_params.broadband_engine = "dpdfnet"

        widgets = self._build(parent, config)["noise_widgets"]

        assert widgets["engine"].get() == "dpdfnet"
        assert widgets["neural_frame"].winfo_manager() == "pack"
        assert widgets["allow_row"].winfo_manager() == ""
        assert widgets["dpdfnet_note"].winfo_manager() == "pack"
        assert widgets["spectral_frame"].winfo_manager() == ""

    def test_a_legacy_stored_neural_engine_shows_rnnoise(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.noise_reduction_params.broadband_engine = "neural"

        widgets = self._build(parent, config)["noise_widgets"]

        assert widgets["engine"].get() == "rnnoise"
        assert config.noise_reduction_params.broadband_engine == "rnnoise"

    def test_an_unknown_engine_is_kept_and_shows_no_engine_controls(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.noise_reduction_params.broadband_engine = "magic"

        widgets = self._build(parent, config)["noise_widgets"]

        assert config.noise_reduction_params.broadband_engine == "magic"
        assert widgets["engine"].get() == "magic"
        assert widgets["spectral_frame"].winfo_manager() == ""
        assert widgets["neural_frame"].winfo_manager() == ""

    def test_choosing_spectral_writes_the_params_back(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.noise_reduction_params.broadband_engine = "rnnoise"

        widgets = self._build(parent, config)["noise_widgets"]
        widgets["engine"].set("spectral")

        assert config.noise_reduction_params.broadband_engine == "spectral"
        assert widgets["neural_frame"].winfo_manager() == ""
        assert widgets["spectral_frame"].winfo_manager() == "pack"

    def test_choosing_dpdfnet_hides_the_16_bit_opt_in(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        widgets = self._build(parent, config)["noise_widgets"]
        widgets["engine"].set("dpdfnet")

        assert config.noise_reduction_params.broadband_engine == "dpdfnet"
        assert widgets["allow_row"].winfo_manager() == ""
        assert widgets["dpdfnet_note"].winfo_manager() == "pack"
        widgets["engine"].set("rnnoise")
        assert widgets["allow_row"].winfo_manager() == "pack"
        assert widgets["dpdfnet_note"].winfo_manager() == ""

    def test_the_amount_reaches_the_params(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        widgets = self._build(parent, config)["noise_widgets"]

        widgets["amount"].set(35)

        assert config.noise_reduction_params.neural_amount == pytest.approx(0.35)

    def test_the_broadband_switch_writes_the_params(self, parent: tk.Frame) -> None:
        """A programmatic tick reaches the run, not only the checkbox display."""
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        widgets = self._build(parent, config)["noise_widgets"]

        widgets["broadband"].set(True)

        assert widgets["broadband"].get() is True
        assert config.noise_reduction_params.reduce_broadband is True

    def test_the_16_bit_opt_in_is_off_and_writes_back(self, parent: tk.Frame) -> None:
        """The downmix is a deliberate choice: off at build time, one tick on."""
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        widgets = self._build(parent, config)["noise_widgets"]

        assert widgets["allow_wide"].get() is False
        assert config.noise_reduction_params.allow_16bit_output is False

        widgets["allow_wide"].set(True)

        assert config.noise_reduction_params.allow_16bit_output is True

    def test_a_restored_opt_in_shows_on_the_panel(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.noise_reduction_params.allow_16bit_output = True

        widgets = self._build(parent, config)["noise_widgets"]

        assert widgets["allow_wide"].get() is True

    def test_the_hum_panel_opens_on_auto_and_can_be_overridden(
        self, parent: tk.Frame
    ) -> None:
        """Detection is the default; a radio choice turns it into the override."""
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        widgets = self._build(parent, config)["noise_widgets"]

        assert widgets["hum"].get() == "auto"
        assert config.noise_reduction_params.hum_auto is True

        widgets["hum"].set("50")

        assert config.noise_reduction_params.hum_auto is False
        assert config.noise_reduction_params.hum_frequency == 50

    def test_a_restored_hum_override_shows_on_the_panel(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.noise_reduction_params.hum_auto = False
        config.noise_reduction_params.hum_frequency = 60

        widgets = self._build(parent, config)["noise_widgets"]

        assert widgets["hum"].get() == "60"

    def test_the_panel_offers_a_report_only_analyse_action(
        self, parent: tk.Frame
    ) -> None:
        """The button is wired to its callback and its output is a label.

        The report is the whole output, so the panel owns a text variable the
        app fills; there is no path from this button to a run.
        """
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab

        calls: list[int] = []
        config = StageConfig()
        widgets = setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
            on_analyse_noise=lambda: calls.append(1),
        )["noise_widgets"]

        assert widgets["analyse_result"].get() == ""
        widgets["analyse"].invoke()

        assert calls == [1]

    def test_the_profile_panel_opens_on_auto_and_can_be_overridden(
        self, parent: tk.Frame
    ) -> None:
        """Detection is the default; unticking it is the manual region."""
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        widgets = self._build(parent, config)["noise_widgets"]

        assert widgets["profile"].get() is True
        assert config.noise_reduction_params.profile_auto is True

        widgets["profile"].set(False)

        assert config.noise_reduction_params.profile_auto is False

    def test_a_restored_manual_region_shows_on_the_panel(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.noise_reduction_params.profile_auto = False

        widgets = self._build(parent, config)["noise_widgets"]

        assert widgets["profile"].get() is False


# ── Best Audio panel (2.9.0) ──────────────────────────────────────────────────


def _iter_widgets(widget: tk.Misc):
    """Yield *widget* and every descendant."""
    yield widget
    for child in widget.winfo_children():
        yield from _iter_widgets(child)


def _checkbutton_for(parent: tk.Misc, variable: tk.Variable) -> tk.Checkbutton:
    """Return the Checkbutton bound to *variable*."""
    for widget in _iter_widgets(parent):
        if isinstance(widget, tk.Checkbutton):
            try:
                if str(widget.cget("variable")) == str(variable):
                    return widget
            except tk.TclError:  # pragma: no cover - defensive
                continue
    raise AssertionError(f"no checkbutton is bound to {variable}")


def _states(widget: tk.Misc) -> list[str]:
    """Return the ``state`` of every control below *widget* that has one."""
    found: list[str] = []
    for child in _iter_widgets(widget):
        try:
            state = str(child.cget("state"))
        except (tk.TclError, AttributeError):
            continue
        if state:
            found.append(state)
    return found


class TestSelectAllAndClearLogs:
    """The standalone Setup tab carries SELECT ALL and a live Clear Logs."""

    def _build(
        self,
        parent: tk.Frame,
        config: Any = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab

        if config is None:
            config = StageConfig()
        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
            **kwargs,
        )

    def test_standalone_shows_one_select_all_at_the_front_of_the_strip(
        self, parent: tk.Frame
    ) -> None:
        widgets = self._build(parent)
        panel: DriverControlsPanel = widgets["controls_panel"]
        found = [
            widget
            for widget in _iter_widgets(panel.control_strip)
            if isinstance(widget, tk.Checkbutton)
            and str(widget.cget("text")) == "SELECT ALL"
        ]
        assert len(found) == 1
        assert found[0].master is panel.control_strip
        assert found[0].grid_info()["column"] == 0
        assert widgets["select_all_cb"] is found[0]
        assert callable(widgets["select_all_toggle"])
        assert int(panel.mode_combo.grid_info()["column"]) >= 1
        assert str(found[0].cget("variable")) == str(widgets["select_all_var"])

    def test_select_all_is_ticked_when_every_saved_stage_is_on(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import REFINERY_STAGES, StageConfig

        config = StageConfig()
        for field, _name in REFINERY_STAGES:
            setattr(config, field, True)
        widgets = self._build(parent, config)

        assert widgets["select_all_var"].get() is True
        for field, _name in REFINERY_STAGES:
            assert widgets["stage_vars"][field].get() is True

    def test_select_all_clears_and_sets_all_seven_stages(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import REFINERY_STAGES, StageConfig

        config = StageConfig()
        for field, _name in REFINERY_STAGES:
            setattr(config, field, True)
        widgets = self._build(parent, config)
        checkbox = _checkbutton_for(
            widgets["controls_panel"].control_strip, widgets["select_all_var"]
        )

        checkbox.invoke()
        assert widgets["select_all_var"].get() is False
        for field, _name in REFINERY_STAGES:
            assert widgets["stage_vars"][field].get() is False
            assert getattr(config, field) is False

        checkbox.invoke()
        assert widgets["select_all_var"].get() is True
        for field, _name in REFINERY_STAGES:
            assert widgets["stage_vars"][field].get() is True
            assert getattr(config, field) is True

    def test_clearing_select_all_also_clears_best_audio(self, parent: tk.Frame) -> None:
        """The reporter's saved all-on state clears every tick in one click."""
        from audio_refinery.core.models import (
            AUTO_STAGES,
            REFINERY_STAGES,
            StageConfig,
        )

        config = StageConfig()
        for field, _name in REFINERY_STAGES:
            setattr(config, field, True)
        config.auto_stages = AUTO_STAGES
        widgets = self._build(parent, config)
        registry = widgets["auto_registry"]
        checkbox = widgets["select_all_cb"]
        assert widgets["select_all_var"].get() is True
        assert registry["_bulk_var"].get() is True

        checkbox.invoke()

        assert widgets["select_all_var"].get() is False
        for field, _name in REFINERY_STAGES:
            assert widgets["stage_vars"][field].get() is False
            assert getattr(config, field) is False
        assert config.auto_stages == ()
        assert registry["_bulk_var"].get() is False
        for stage in AUTO_STAGES:
            assert registry[stage]["var"].get() is False

        checkbox.invoke()
        assert widgets["select_all_var"].get() is True
        for field, _name in REFINERY_STAGES:
            assert widgets["stage_vars"][field].get() is True
            assert getattr(config, field) is True
        assert config.auto_stages == ()
        assert registry["_bulk_var"].get() is False

    def test_select_all_follows_individual_stage_boxes(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import REFINERY_STAGES, StageConfig

        config = StageConfig()
        for field, _name in REFINERY_STAGES:
            setattr(config, field, True)
        widgets = self._build(parent, config)
        eq_cb = _checkbutton_for(widgets["frame"], widgets["stage_vars"]["eq"])

        eq_cb.invoke()
        assert config.eq is False
        assert widgets["select_all_var"].get() is False

        eq_cb.invoke()
        assert config.eq is True
        assert widgets["select_all_var"].get() is True

    def test_the_shared_builder_handles_a_strip_without_stage_vars(
        self, parent: tk.Frame
    ) -> None:
        """Hidden grid children are skipped and an empty stage set never snaps on."""
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab

        holder = tk.Frame(parent)
        holder.pack()
        panel = DriverControlsPanel(
            holder,
            source_var=tk.StringVar(holder),
            mode_var=tk.StringVar(holder, value="Dry Run"),
            auto_start_var=tk.BooleanVar(holder),
            auto_end_var=tk.BooleanVar(holder),
            clear_logs_var=tk.BooleanVar(holder),
            parallel_var=tk.BooleanVar(holder),
            on_browse=lambda: None,
        )
        panel.pack()
        hidden = tk.Label(panel.control_strip, text="hidden")
        hidden.grid(row=0, column=99)
        hidden.grid_remove()
        config = StageConfig()

        select_var, checkbox, _toggle = setup_tab.attach_select_all_control(
            panel, config, {}, holder
        )

        assert select_var.get() is False
        checkbox.invoke()
        assert select_var.get() is True
        checkbox.invoke()
        assert select_var.get() is False
        assert config.declick is False
        assert config.normalise is False

    def test_clear_logs_is_live_in_the_standalone_window(
        self, parent: tk.Frame
    ) -> None:
        widgets = self._build(parent, driver_locked=False)
        panel: DriverControlsPanel = widgets["controls_panel"]

        assert str(panel.clear_logs_btn.cget("state")) == "normal"
        assert str(panel.auto_start_btn.cget("state")) == "disabled"

    def test_clear_logs_stays_disabled_for_a_driver_launch(
        self, parent: tk.Frame
    ) -> None:
        widgets = self._build(parent, driver_locked=True)
        panel: DriverControlsPanel = widgets["controls_panel"]

        assert str(panel.clear_logs_btn.cget("state")) == "disabled"


class TestBestAudioPanel:
    """One stored list drives the bulk box, the stage boxes and the locks."""

    def _build(self, parent: tk.Frame, config: Any) -> dict[str, Any]:
        from audio_refinery.ui import setup_tab

        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

    def test_the_bulk_box_selects_every_declared_stage(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import AUTO_STAGES, StageConfig

        config = StageConfig()
        widgets = self._build(parent, config)
        registry = widgets["auto_registry"]

        # ``invoke`` flips the box as a click does, then runs its command.
        _checkbutton_for(widgets["frame"], registry["_bulk_var"]).invoke()

        assert config.auto_stages == AUTO_STAGES
        for stage in AUTO_STAGES:
            assert registry[stage]["var"].get() is True

    def test_unticking_the_bulk_box_clears_them_again(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        widgets = self._build(parent, config)
        registry = widgets["auto_registry"]
        widgets["apply_auto_stages"](["trim", "eq"])

        # The box reads False while a partial list is selected, so one click
        # ticks it and selects every stage; a second clears them again.
        bulk = _checkbutton_for(widgets["frame"], registry["_bulk_var"])
        bulk.invoke()
        assert config.auto_stages == (
            "declick",
            "trim",
            "reduce_noise",
            "eq",
            "dynamics",
            "enhance",
        )
        bulk.invoke()

        assert config.auto_stages == ()

    def test_one_stage_box_adds_only_its_own_entry(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        widgets = self._build(parent, config)
        registry = widgets["auto_registry"]
        widgets["apply_auto_stages"](["trim"])

        _checkbutton_for(widgets["frame"], registry["eq"]["var"]).invoke()

        assert config.auto_stages == ("trim", "eq")
        assert registry["_bulk_var"].get() is False

    def test_the_manual_entries_are_locked_and_restored(self, parent: tk.Frame) -> None:
        """Contract rule A4: nothing is hidden, and the values survive.

        Changed in 4.1.0: the display-only stage mode selector is disabled at
        rest (W5-1), so compare the restored states with the initial states.
        """
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.declick_params.sensitivity = 0.22
        widgets = self._build(parent, config)
        registry = widgets["auto_registry"]
        body = registry["declick"]["body"]

        baseline = _states(body)
        assert baseline.count("disabled") == 1

        widgets["apply_auto_stages"](["declick"])
        assert _states(body).count("disabled") > baseline.count("disabled")

        widgets["apply_auto_stages"]([])
        assert _states(body) == baseline
        assert config.declick_params.sensitivity == 0.22

    def test_the_noise_analysis_stays_live_while_auto_decides(
        self, parent: tk.Frame
    ) -> None:
        """Ticking Auto for this stage is when its report is most wanted.

        Changed in 3.4.0: the lock greyed the Analyse button with the rest of
        the card, so the one action that reports what Auto would choose could
        not be pressed exactly when Auto was deciding.
        """
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab

        widgets = setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=StageConfig(),
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
            on_analyse_noise=lambda: None,
        )
        noise = widgets["noise_widgets"]

        widgets["apply_auto_stages"](["reduce_noise"])
        assert noise["analyse"].cget("state") == "normal"
        # The card's own settings are still locked: Auto supplies them.
        assert "disabled" in _states(noise["spectral_frame"])

        widgets["apply_auto_stages"]([])
        assert noise["analyse"].cget("state") == "normal"

    def test_a_noise_analysis_with_no_host_action_stays_disabled(
        self, parent: tk.Frame
    ) -> None:
        """An unwired button does not come alive because Auto is ticked."""
        from audio_refinery.core.models import StageConfig

        widgets = self._build(parent, StageConfig())
        noise = widgets["noise_widgets"]
        assert noise["analyse"].cget("state") == "disabled"

        widgets["apply_auto_stages"](["reduce_noise"])
        assert noise["analyse"].cget("state") == "disabled"

    def test_a_restored_selection_reaches_the_boxes(self, parent: tk.Frame) -> None:
        """The settings/CLI/preset route all end in the same function."""
        from audio_refinery.core.models import StageConfig

        config = StageConfig()
        config.auto_stages = ("trim", "eq")
        widgets = self._build(parent, config)
        registry = widgets["auto_registry"]

        assert registry["trim"]["var"].get() is True
        assert registry["eq"]["var"].get() is True
        assert registry["declick"]["var"].get() is False
        assert registry["_bulk_var"].get() is False

    def test_normalise_has_no_auto_box(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        widgets = self._build(parent, StageConfig())

        assert "normalise" not in widgets["auto_registry"]

    def test_the_preview_action_is_wired_and_writes_a_report_line(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab

        calls: list[int] = []
        config = StageConfig()
        widgets = setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
            on_preview_best_audio=lambda: calls.append(1),
        )

        # Changed in 3.4.0: the slot is the variable its label shows, so a host
        # can write the report.  It was a Label, and ``.set()`` on it raised
        # AttributeError, so the preview showed nothing in either window.
        assert isinstance(widgets["auto_result"], tk.StringVar)
        assert widgets["auto_result"].get() == ""
        shown = [
            widget
            for widget in _iter_widgets(widgets["frame"])
            if isinstance(widget, tk.Label)
            and str(widget.cget("textvariable")) == str(widgets["auto_result"])
        ]
        assert len(shown) == 1
        preview = next(
            widget
            for widget in _iter_widgets(widgets["frame"])
            if isinstance(widget, tk.Button)
            and widget.cget("text") == "Preview decisions"
        )
        preview.invoke()

        assert calls == [1]


class TestStageScrolling:
    """The stage cards scroll and the launch row keeps its height (3.3.0)."""

    def _build(self, parent: tk.Frame) -> dict[str, Any]:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab

        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=StageConfig(),
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

    def test_the_stage_cards_sit_in_the_scrolling_column(
        self, parent: tk.Frame
    ) -> None:
        widgets = self._build(parent)
        scroller = widgets["stages_scroller"]

        assert isinstance(scroller, ui_common.ScrolledBody)
        labels = [
            str(widget.cget("text"))
            for widget in _iter_widgets(scroller.inner)
            if isinstance(widget, tk.Label)
        ]
        assert "Pop & Click Remover" in labels

    def test_the_launch_row_is_reserved_before_the_column(
        self, parent: tk.Frame
    ) -> None:
        widgets = self._build(parent)
        scroller = widgets["stages_scroller"]
        launch_row = widgets["start_btn"].master
        tab = widgets["frame"]

        assert launch_row is not scroller.inner
        assert tab.pack_slaves().index(launch_row) < tab.pack_slaves().index(scroller)

    def test_the_tab_fits_the_default_window_height(self, parent: tk.Frame) -> None:
        widgets = self._build(parent)
        tab = widgets["frame"]
        tab.update_idletasks()

        assert tab.winfo_reqheight() <= SuiteApp.window_size[1]


def _settle(parent: tk.Frame, done: Any, timeout: float = 10.0) -> bool:
    """Pump the Tk loop until *done* is true, or the timeout passes."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        parent.update()
        if done():
            return True
        time.sleep(0.02)
    return False


class TestPreviewRunner:
    """Both read-only actions measure off the Tk thread and report themselves.

    Regression: the measurement ran on the Tk thread, so the window froze with
    no sign of work for several seconds, and the report was written into the
    panel's caption, where a folder's worth of lines pushed the stage cards into
    a few centimetres at the bottom of the window.
    """

    def _runner(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> tuple[Any, tk.StringVar, tk.Button, list[tuple[Any, str, str]]]:
        from audio_refinery.ui import setup_tab

        status = tk.StringVar(master=parent, value="")
        button = tk.Button(parent, text="Preview decisions")
        opened: list[tuple[Any, str, str]] = []

        class _Window:
            def destroy(self) -> None:
                pass

        def _show(root: Any, title: str, text: str) -> _Window:
            opened.append((root, title, text))
            return _Window()

        monkeypatch.setattr(setup_tab, "show_text_window", _show)
        return (
            setup_tab.SlowActionRunner(parent, status, button),
            status,
            button,
            opened,
        )

    def test_progress_is_shown_and_the_report_opens(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        runner, status, button, opened = self._runner(parent, monkeypatch)
        report = "a.wav (measured 2026-12-12T10:00:00): trim: 12 ms\nb.wav: trim: 8 ms"
        release = time.monotonic() + 0.3

        def _work(progress: Any) -> str:
            progress(1, 2, "a.wav")
            while time.monotonic() < release:
                time.sleep(0.01)
            progress(2, 2, "b.wav")
            return report

        runner.start(_work)
        assert button.cget("state") == "disabled"
        assert status.get().startswith("Measuring")

        assert _settle(parent, lambda: bool(opened))
        assert button.cget("state") == "normal"
        assert status.get() == (
            "Preview complete: 2 file(s) measured. "
            "The preview window shows the decisions."
        )
        assert opened[-1][1] == "Best Audio preview"
        assert opened[-1][2] == report

    def test_a_prompt_stays_on_the_status_line(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        runner, status, _button, opened = self._runner(parent, monkeypatch)

        runner.start(lambda _progress: "Choose a source folder first.")

        assert _settle(
            parent, lambda: status.get() != "Measuring the first files\u2026"
        )
        assert status.get() == "Choose a source folder first."
        assert opened == []

    def test_a_second_start_while_running_is_ignored(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        runner, _status, _button, opened = self._runner(parent, monkeypatch)
        release = time.monotonic() + 0.3

        def _slow(progress: Any) -> str:
            progress(1, 1, "a.wav")
            while time.monotonic() < release:
                time.sleep(0.01)
            return "a.wav (measured x): trim: 1 ms"

        runner.start(_slow)
        runner.start(lambda _progress: "second run")

        assert _settle(parent, lambda: bool(opened))
        assert opened[-1][2] == "a.wav (measured x): trim: 1 ms"

    def test_the_report_can_stay_on_the_status_line(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        """The noise analysis reports in its own stage card, not a window."""
        from audio_refinery.ui import setup_tab

        status = tk.StringVar(master=parent, value="")
        button = tk.Button(parent, text="Analyse noise")
        opened: list[Any] = []
        monkeypatch.setattr(setup_tab, "show_text_window", lambda *_a: opened.append(1))
        runner = setup_tab.SlowActionRunner(parent, status, button, window=False)

        def _work(progress: Any) -> str:
            progress(1, 1, "01 - Track.wav")
            return "01 - Track.wav: hum none detected"

        runner.start(_work)

        assert _settle(parent, lambda: status.get().startswith("01 - Track.wav"))
        assert status.get() == "01 - Track.wav: hum none detected"
        assert opened == []

    def test_a_button_the_host_disabled_stays_disabled(
        self, parent: tk.Frame, monkeypatch: Any
    ) -> None:
        """A stage's Auto lock owns its controls; the runner must not unlock it."""
        runner, _status, button, opened = self._runner(parent, monkeypatch)
        button.configure(state="disabled")

        def _work(progress: Any) -> str:
            progress(1, 1, "a.wav")
            return "a.wav (measured x): trim: 1 ms"

        runner.start(_work)

        assert _settle(parent, lambda: bool(opened))
        assert button.cget("state") == "disabled"


class TestFieldOrder:
    """Stage fields follow the controls they depend on (D43)."""

    def _build(self, parent: tk.Frame, config: Any) -> dict[str, Any]:
        from audio_refinery.ui import setup_tab

        return setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )

    @staticmethod
    def _index(widgets: list[Any], text: str) -> int:
        matches = [
            i
            for i, widget in enumerate(widgets)
            if "text" in widget.keys() and str(widget.cget("text")).strip() == text
        ]
        assert len(matches) == 1, f"expected one widget labelled {text!r}"
        return matches[0]

    def test_trim_mode_precedes_its_fields_and_range(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        self._build(parent, StageConfig())
        widgets = layout_widgets(parent)
        order = [
            self._index(widgets, text)
            for text in (
                "Trim by:",
                "Silence",
                "Exact range",
                "Silence Threshold (dB):",
                "Apply Smart Fades",
                "Fade-in (ms):",
                "Fade-out (ms):",
                "Start (ms):",
                "End (ms):",
                "Duration (ms):",
                "Stream copy",
            )
        ]
        assert order == sorted(order)

    def test_eq_buttons_follow_their_values(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab

        self._build(parent, StageConfig(eq=True))
        widgets = layout_widgets(parent)
        kinds = [
            i
            for i, widget in enumerate(widgets)
            if isinstance(widget, ttk.Combobox)
            and tuple(str(v) for v in widget.cget("values"))
            == tuple(setup_tab.EQ_BAND_KINDS)
        ]
        assert len(kinds) == 1
        add_at = self._index(widgets, "Add / Update")
        order = [
            kinds[0],
            self._index(widgets, "Frequency (Hz):"),
            self._index(widgets, "Gain (dB):"),
            self._index(widgets, "Q:"),
            add_at,
        ]
        assert order == sorted(order)
        add_button = widgets[add_at]
        assert [
            str(child.cget("text")) for child in add_button.master.pack_slaves()
        ] == ["Add / Update", "Remove"]

    def test_normalise_target_precedes_its_fields(self, parent: tk.Frame) -> None:
        from audio_refinery.core.models import StageConfig

        self._build(parent, StageConfig())
        widgets = layout_widgets(parent)
        order = [
            self._index(widgets, text)
            for text in (
                "Target:",
                "Target LUFS:",
                "Tolerance (LUFS):",
                "True peak ceiling (dBTP):",
                "Loudness range (LU):",
                "True peak target (dBTP):",
                "Strategy:",
                "Album loudness",
            )
        ]
        assert order == sorted(order)
