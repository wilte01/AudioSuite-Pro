"""Tests for the capture-time lock in ``utilities/capture_guide_shots.py``.

The lock exists because a figure's silent failure mode is a filler that changes
nothing: the window is still a real one, the grab still succeeds, and the guide
ships an idle Processing tab under a "part-way through a run" caption, or one
tool's status lines under another tool's caption.  No compile, lint or type
check can see either, so the capture reads the filled tab back and refuses a
figure that is empty, carries another tool's declared line, or carries a status
token only another tool publishes.

These tests hold the lock for every tool that declares a run, so a registry that
loses one tool's lines, or a lock that only works for the tool it was written
against, fails here.

Changed in 2.5.0: initial version - the lock and its vocabulary registry, held
for every declaring tool.

Changed in 3.6.0: locks that a mapped matplotlib canvas is re-synced to its own
pixel size after a DPI-aware capture maps the window, and that the Audio
Refinery Noise Reduction shot helper enables the stage and broadband switches
and selects DPDFNet.

Changed in 4.1.0: locks that the Audio Refinery Setup shot helper clears Best
Audio and every Auto box as well as restoring the four default stages.
"""

from __future__ import annotations

import re
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from typing import Any

import pytest

from utilities import capture_guide_shots as capture

#: Every tool whose figures carry declared status lines. ReplayGain Analyzer is
#: absent: a healthy run publishes empty display lines, so its figure is the
#: worker grid rather than a per-file list, and the lock leaves it alone.
DECLARED_RUNS = [
    pytest.param(tool_id, run, id=tool_id)
    for tool_id, run in sorted(capture.SAMPLE_RUNS.items())
    if capture.DECLARED_LINES.get(tool_id)
]


def _line_owned_only_by(exclude: str) -> tuple[str, str]:
    """Return one declared line that only a tool other than ``exclude`` owns."""
    for tool_id, lines in sorted(capture.DECLARED_LINES.items()):
        if tool_id == exclude:
            continue
        for line in sorted(lines):
            if capture._LINE_OWNERS.get(line) == frozenset({tool_id}):
                return tool_id, line
    raise AssertionError(f"no exclusively-owned line in the registry besides {exclude}")


def _token_owned_only_by(exclude: str) -> tuple[str, str]:
    """Return one status token that only a tool other than ``exclude`` publishes."""
    for token, owners in sorted(capture.TOKEN_OWNERS.items()):
        if len(owners) != 1:
            continue
        (tool_id,) = owners
        if tool_id != exclude:
            return tool_id, token
    raise AssertionError(f"no exclusive status token in the registry besides {exclude}")


class TestTheVocabulary:
    """The registry the lock compares a figure against is populated."""

    def test_cover_every_tool_that_declares_a_run(self) -> None:
        assert DECLARED_RUNS, "no tool declares sample lines"

    def test_every_tool_with_a_run_declares_lines(self) -> None:
        assert capture.DECLARED_LINES, "no tool declares sample lines"

        for tool_id, lines in capture.DECLARED_LINES.items():
            if tool_id == "replaygain_analyzer":
                # A healthy ReplayGain run publishes empty display lines; its
                # figure is the worker grid, not a per-file list.
                assert lines == frozenset()
                continue
            assert lines, f"{tool_id} declares an empty sample run"

    def test_bpm_analyzer_lines_are_registered_without_a_sample_run(self) -> None:
        assert "bpm_analyzer" in capture.DECLARED_LINES
        assert "bpm_analyzer" not in capture.SAMPLE_RUNS

    def test_an_exclusive_token_names_the_one_tool_that_publishes_it(self) -> None:
        assert capture.TOKEN_OWNERS["FINGERPRINT"] == frozenset({"duplicate_finder"})

    def test_a_shared_token_names_every_tool_that_publishes_it(self) -> None:
        assert len(capture.TOKEN_OWNERS["DRY RUN"]) > 1


class TestEveryDeclaredFiguresRun:
    """A filled Processing figure must be that tool's run, and only that run."""

    @pytest.mark.parametrize(("tool_id", "run"), DECLARED_RUNS)
    def test_the_tools_own_lines_pass(
        self, tool_id: str, run: capture.SampleRun
    ) -> None:
        capture._check_sample_content(tool_id, run, list(run.lines))

    @pytest.mark.parametrize(("tool_id", "run"), DECLARED_RUNS)
    def test_an_empty_figure_fails(self, tool_id: str, run: capture.SampleRun) -> None:
        with pytest.raises(RuntimeError, match="still empty"):
            capture._check_sample_content(tool_id, run, [])

    @pytest.mark.parametrize(("tool_id", "run"), DECLARED_RUNS)
    def test_another_tools_declared_line_fails(
        self, tool_id: str, run: capture.SampleRun
    ) -> None:
        other, foreign = _line_owned_only_by(tool_id)

        with pytest.raises(RuntimeError, match=other):
            capture._check_sample_content(tool_id, run, [*run.lines, foreign])

    @pytest.mark.parametrize(("tool_id", "run"), DECLARED_RUNS)
    def test_another_tools_status_token_fails(
        self, tool_id: str, run: capture.SampleRun
    ) -> None:
        other, token = _token_owned_only_by(tool_id)
        shown = [*run.lines, f"[{token}] 99 - Sample Track.flac"]

        with pytest.raises(RuntimeError, match=re.escape(f"[{token}]")):
            capture._check_sample_content(tool_id, run, shown)

    @pytest.mark.parametrize(("tool_id", "run"), DECLARED_RUNS)
    def test_a_figure_with_no_run_lines_fails(
        self, tool_id: str, run: capture.SampleRun
    ) -> None:
        with pytest.raises(RuntimeError, match="not this tool's sample run"):
            capture._check_sample_content(tool_id, run, ["Processing..."])

    def test_a_run_without_lines_is_left_alone(self) -> None:
        empty_run = capture.SampleRun(status="Measuring loudness...", lines=())

        capture._check_sample_content("replaygain_analyzer", empty_run, [])


class _StubWidget:
    """A widget tree node for the canvas resync helper."""

    def __init__(self, children: list[Any]) -> None:
        self._children = children

    def winfo_children(self) -> list[Any]:
        return list(self._children)


class _StubCanvas(tk.Canvas):
    """A Canvas stand-in that records Configure events without a display."""

    def __init__(self, *args: Any, mapped: bool, bound: bool, **kwargs: Any) -> None:
        del args, kwargs
        self._mapped = mapped
        self._bound = bound
        self.events: list[tuple[str, dict[str, Any]]] = []

    def winfo_children(self) -> list[Any]:
        return []

    def winfo_ismapped(self) -> bool:
        return self._mapped

    def winfo_width(self) -> int:
        return 640

    def winfo_height(self) -> int:
        return 480

    def bind(self, *args: Any, **kwargs: Any) -> Any:
        del args, kwargs
        return "configured" if self._bound else ""

    def event_generate(self, *args: Any, **kwargs: Any) -> Any:
        self.events.append((args[0], dict(kwargs)))
        return None


class TestProgressBar:
    """The Processing bar matches how far the declared run really got."""

    def test_the_cue_sheet_bar_is_empty_while_the_sheet_is_only_planned(
        self, root
    ) -> None:
        """The cue sheet processor reports 0 of 9 processed, so the bar is empty."""
        box = tk.Listbox(root)
        bar = ttk.Progressbar(root)
        stats = tk.Label(root)
        status = tk.Label(root)
        run = capture.SAMPLE_RUNS["cue_sheet"]
        app = SimpleNamespace(
            file_listbox=box,
            progress=bar,
            stats_label=stats,
            overall_status=status,
        )
        try:
            capture._populate_run_processing(app, run, "cue_sheet")

            assert float(bar.cget("value")) == 0.0
            assert float(bar.cget("maximum")) == len(capture.SAMPLE_TRACKS)
            assert list(box.get(0, tk.END)) == list(run.lines)
        finally:
            for widget in (box, bar, stats, status):
                widget.destroy()


class TestRefineryNoiseShot:
    """The Noise Reduction close-up's helper and plan keep the caption's state."""

    def test_the_helper_ticks_the_stage_and_broadband_and_selects_dpdfnet(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import StageConfig
        from audio_refinery.ui import setup_tab
        from noise_reduction.core.models import DPDFNET_ENGINE

        config = StageConfig()
        state = setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        app = SimpleNamespace(_setup_state=state, config=config)

        capture._refinery_noise_example(app)

        assert config.reduce_noise is True
        assert state["stage_vars"]["reduce_noise"].get() is True
        assert state["noise_widgets"]["broadband"].get() is True
        assert config.noise_reduction_params.reduce_broadband is True
        assert state["noise_widgets"]["engine"].get() == DPDFNET_ENGINE
        assert config.noise_reduction_params.broadband_engine == DPDFNET_ENGINE
        assert state["noise_widgets"]["dpdfnet_note"].winfo_manager() == "pack"
        assert state["noise_widgets"]["allow_row"].winfo_manager() == ""
        plan = next(p for p in capture.TOOL_PLANS if p.tool_id == "audio_refinery")
        assert any(
            shot.title == "Noise Reduction"
            and shot.prepare is capture._refinery_noise_example
            for shot in plan.panel_shots
        )


class TestRefinerySetupShot:
    """The Setup figure shows the documented first-launch defaults."""

    def test_the_override_clears_best_audio_and_restores_stage_defaults(
        self, parent: tk.Frame
    ) -> None:
        from audio_refinery.core.models import AUTO_STAGES, StageConfig
        from audio_refinery.ui import setup_tab

        config = StageConfig()
        state = setup_tab.build(
            parent=parent,
            source_path=tk.StringVar(),
            output_path=None,
            config=config,
            on_browse_src=lambda: None,
            on_browse_out=lambda: None,
            on_start=lambda: None,
            on_reset=lambda: None,
        )
        state["apply_auto_stages"](AUTO_STAGES)
        app = SimpleNamespace(_setup_state=state, config=config)

        capture._populate_refinery_setup(app)

        assert config.auto_stages == ()
        registry = state["auto_registry"]
        assert registry["_bulk_var"].get() is False
        for stage in AUTO_STAGES:
            assert registry[stage]["var"].get() is False
        assert (
            config.declick,
            config.trim,
            config.reduce_noise,
            config.eq,
            config.dynamics,
            config.enhance,
            config.normalise,
        ) == (True, True, False, False, False, True, True)
        assert state["select_all_var"].get() is False


class TestCanvasResync:
    """A DPI-aware capture re-lays each mapped matplotlib canvas to its size."""

    def test_a_mapped_canvas_gets_a_configure_at_its_own_size(self) -> None:
        canvas = _StubCanvas(mapped=True, bound=True)

        capture._resync_scaled_canvases(_StubWidget([canvas]))

        assert canvas.events == [("<Configure>", {"width": 640, "height": 480})]

    def test_an_unmapped_or_unbound_canvas_is_left_alone(self) -> None:
        unmapped = _StubCanvas(mapped=False, bound=True)
        unbound = _StubCanvas(mapped=True, bound=False)

        capture._resync_scaled_canvases(_StubWidget([unmapped, unbound]))

        assert unmapped.events == []
        assert unbound.events == []
