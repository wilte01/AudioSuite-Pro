"""Tests for Duplicate Finder controls shared by both surfaces.

Changed in 4.1.0: new tests (PLAN_2026-12-26_parameter_consistency.md W4-8).
The exact-matching and disposition choices, similarity slider, disposition
hint, quarantine folder row with its Browse dialog, shared caption and the
preference traces are shared by the window and the Master Driver card.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from types import SimpleNamespace

import pytest

from audio_suite_shared import styles
from duplicate_finder.core import parameters
from duplicate_finder.core.disposition import LABELS
from duplicate_finder.ui import rows
from duplicate_finder.utils import config as prefs


def _texts(root_widget: tk.Misc) -> list[str]:
    texts: list[str] = []
    for child in root_widget.winfo_children():
        if isinstance(child, tk.Label):
            text = str(child.cget("text"))
            if text:
                texts.append(text)
        texts.extend(_texts(child))
    return texts


class TestSharedRows:
    def test_exact_mode_row_uses_the_canonical_label_and_choices(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(master=parent, value="off")
        combo = rows.exact_mode_row(parent, var)

        assert parameters.EXACT_MODE.label in _texts(parent)
        assert tuple(str(value) for value in combo.cget("values")) == (
            parameters.EXACT_MODE.display_values()
        )
        var.set("only")
        assert combo.get() == "only"

    def test_threshold_row_takes_bounds_step_and_label_from_the_spec(
        self, parent: tk.Frame
    ) -> None:
        var = tk.DoubleVar(master=parent, value=parameters.THRESHOLD.default)
        scale = rows.threshold_row(parent, var)

        assert float(scale.cget("from")) == parameters.THRESHOLD.minimum
        assert float(scale.cget("to")) == parameters.THRESHOLD.maximum
        assert float(scale.cget("resolution")) == parameters.THRESHOLD.step
        assert parameters.THRESHOLD.label in _texts(parent)
        assert "0.02 to 0.4" in _texts(parent)

    def test_disposition_row_and_hint_use_the_shared_wording(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(master=parent, value=parameters.DISPOSITION.default)
        combo = rows.disposition_row(parent, var)
        hint = rows.disposition_hint(parent)

        assert parameters.DISPOSITION.label in _texts(parent)
        assert tuple(str(value) for value in combo.cget("values")) == (
            parameters.DISPOSITION.stored_values()
        )
        assert str(hint.cget("text")) == LABELS[parameters.DISPOSITION.default]

    def test_quarantine_row_uses_the_canonical_label_and_shared_hint(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(master=parent, value="")
        calls: list[str] = []
        entry, button, label = rows.quarantine_row(
            parent, var, lambda: calls.append("browse")
        )
        hint = rows.quarantine_hint(parent)

        assert str(label.cget("text")) == parameters.QUARANTINE_DIR.label
        assert str(button.cget("text")) == "Browse"
        assert str(hint.cget("text")) == parameters.QUARANTINE_HINT
        var.set("D:/q")
        assert entry.get() == "D:/q"
        button.invoke()
        assert calls == ["browse"]

    def test_browse_uses_the_shared_title_and_cancelled_keeps_value(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        calls: list[dict[str, object]] = []
        monkeypatch.setattr(
            rows.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        var = tk.StringVar(master=parent, value="D:/keep")

        rows.browse_quarantine_folder(var)

        assert calls[-1]["title"] == parameters.QUARANTINE_DIALOG_TITLE
        assert calls[-1]["initialdir"] == ""
        assert var.get() == "D:/keep"

        target = tmp_path / "quarantine"
        target.mkdir()
        monkeypatch.setattr(
            rows.filedialog, "askdirectory", lambda **kwargs: str(target)
        )
        var.set(str(tmp_path))

        rows.browse_quarantine_folder(var)

        assert var.get() == str(target)


class TestSharedDispositionState:
    def test_apply_disposition_greys_the_folder_and_updates_the_hint(
        self, parent: tk.Frame
    ) -> None:
        var = tk.StringVar(master=parent, value="quarantine")
        entry, button, caption = rows.quarantine_row(parent, var, lambda: None)
        hint = rows.disposition_hint(parent)

        rows.bind_disposition(
            var, entry=entry, browse=button, caption=caption, hint=hint
        )
        assert str(entry.cget("state")) == "normal"
        assert str(button.cget("state")) == "normal"
        assert str(hint.cget("text")) == LABELS["quarantine"]

        var.set("delete")

        assert str(entry.cget("state")) == "disabled"
        assert str(button.cget("state")) == "disabled"
        assert str(entry.cget("bg")) == styles.BG_READONLY
        assert str(entry.cget("disabledbackground")) == styles.BG_READONLY
        assert str(entry.cget("disabledforeground")) == styles.FG_SUB
        assert str(button.cget("bg")) == styles.BG_READONLY
        assert str(button.cget("disabledforeground")) == styles.FG_SUB
        assert str(caption.cget("fg")) == styles.FG_SUB
        assert str(hint.cget("text")) == LABELS["delete"]

        var.set("asx-stub")
        assert str(hint.cget("text")) == LABELS["asx-stub"]
        assert str(entry.cget("state")) == "disabled"

        var.set("quarantine")
        assert str(entry.cget("state")) == "normal"
        assert str(button.cget("state")) == "normal"
        assert str(entry.cget("bg")) == styles.BG_WHITE
        assert str(button.cget("bg")) == styles.get_main()
        assert str(caption.cget("fg")) == styles.FG_MAIN
        assert str(hint.cget("text")) == LABELS["quarantine"]

    def test_bind_disposition_removes_its_trace_when_the_row_is_destroyed(
        self, parent: tk.Frame
    ) -> None:
        frame = tk.Frame(parent)
        frame.pack()
        var = tk.StringVar(master=frame, value="quarantine")
        entry, button, caption = rows.quarantine_row(frame, var, lambda: None)
        hint = rows.disposition_hint(frame)
        before = len(var.trace_info())

        rows.bind_disposition(
            var, entry=entry, browse=button, caption=caption, hint=hint
        )
        assert len(var.trace_info()) == before + 1

        frame.destroy()

        assert len(var.trace_info()) == before


class TestPreferenceTraces:
    def test_window_traces_save_each_shared_setting(
        self, parent: tk.Frame, isolated_preferences: Path
    ) -> None:
        window = SimpleNamespace(
            exact_mode=tk.StringVar(master=parent, value="off"),
            threshold=tk.DoubleVar(master=parent, value=0.1),
            disposition=tk.StringVar(master=parent, value="quarantine"),
            quarantine_dir=tk.StringVar(master=parent, value=""),
        )
        rows.trace_window_preferences(window)
        count = len(window.exact_mode.trace_info())
        rows.trace_window_preferences(window)
        assert len(window.exact_mode.trace_info()) == count

        window.exact_mode.set("only")
        window.threshold.set(0.2)
        window.disposition.set("delete")
        window.quarantine_dir.set("D:/window")

        assert prefs.load_exact_mode() == "only"
        assert prefs.load_threshold() == "0.2"
        assert prefs.load_disposition() == "delete"
        assert prefs.load_quarantine_dir() == "D:/window"

    def test_card_traces_save_each_shared_setting(
        self, parent: tk.Frame, isolated_preferences: Path
    ) -> None:
        state = SimpleNamespace(
            duplicate_exact_mode=tk.StringVar(master=parent, value="off"),
            duplicate_threshold=tk.StringVar(master=parent, value="0.1"),
            duplicate_disposition=tk.StringVar(master=parent, value="quarantine"),
            duplicate_quarantine_dir=tk.StringVar(master=parent, value=""),
        )
        rows.trace_card_preferences(state)
        count = len(state.duplicate_exact_mode.trace_info())
        rows.trace_card_preferences(state)
        assert len(state.duplicate_exact_mode.trace_info()) == count

        state.duplicate_exact_mode.set("also")
        state.duplicate_threshold.set("0.3")
        state.duplicate_disposition.set("asx-stub")
        state.duplicate_quarantine_dir.set("D:/card")

        assert prefs.load_exact_mode() == "also"
        assert prefs.load_threshold() == "0.3"
        assert prefs.load_disposition() == "asx-stub"
        assert prefs.load_quarantine_dir() == "D:/card"
