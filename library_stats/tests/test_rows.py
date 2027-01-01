"""Tests for library_stats.ui.rows (W4-9).

Changed in 4.1.0: new file locks the shared Library Statistics rows, Browse
dialogs and preference traces used by the window and the Master Driver card
(PLAN_2026-12-26_parameter_consistency.md W4-9).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from library_stats.core import parameters
from library_stats.ui import rows
from library_stats.utils import config as prefs


def _widget_texts(widget: tk.Misc) -> list[str]:
    """Collect every caption under *widget* in layout order."""
    found: list[str] = []
    for child in widget.winfo_children():
        try:
            found.append(str(child.cget("text")))
        except tk.TclError:
            pass
        found.extend(_widget_texts(child))
    return found


class TestRows:
    def test_scan_mode_row_uses_the_spec_label_and_choices(self, root: tk.Tk) -> None:
        frame = tk.Frame(root)
        try:
            var = tk.StringVar(master=frame, value="Full Scan")
            combo = rows.scan_mode_row(frame, var)
            assert isinstance(combo, ttk.Combobox)
            assert tuple(combo.cget("values")) == parameters.SCAN_MODE.display_values()
            assert combo.getvar(str(combo.cget("textvariable"))) == "Full Scan"
            assert "Scan Mode:" in _widget_texts(frame)
        finally:
            frame.destroy()

    def test_export_rows_use_the_five_canonical_labels_in_order(
        self, root: tk.Tk
    ) -> None:
        frame = tk.Frame(root)
        try:
            variables = {
                spec.key: tk.StringVar(master=frame)
                for spec in parameters.PARAMETERS
                if spec.key.startswith("export_")
            }
            built = rows.export_rows(frame, variables)

            assert len(built) == 5
            labels = [str(caption.cget("text")) for _entry, _button, caption in built]
            assert rows.LABEL_WIDTH >= len("Export Rekordbox XML (optional):")
            assert labels == [
                "Export CSV (optional):",
                "Export JSON (optional):",
                "Export M3U (optional):",
                "Export HTML (optional):",
                "Export Rekordbox XML (optional):",
            ]
            for entry, button, _caption in built:
                assert str(entry.cget("textvariable")) in {
                    str(var) for var in variables.values()
                }
                assert str(button.cget("text")) == "Browse"
        finally:
            frame.destroy()

    def test_camelot_row_is_the_shared_switch(self, root: tk.Tk) -> None:
        frame = tk.Frame(root)
        try:
            var = tk.BooleanVar(master=frame, value=True)
            switch = rows.camelot_row(frame, var)
            assert isinstance(switch, tk.Checkbutton)
            assert str(switch.cget("text")) == "Camelot column"
            assert switch.getvar(str(switch.cget("variable"))) in (1, True)
        finally:
            frame.destroy()


class TestBrowse:
    def test_browse_uses_the_shared_title_extension_and_filetypes(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch, tmp_path: Any
    ) -> None:
        frame = tk.Frame(root)
        try:
            var = tk.StringVar(master=frame, value=str(tmp_path / "old.csv"))
            calls: list[dict[str, Any]] = []
            monkeypatch.setattr(
                rows.filedialog,
                "asksaveasfilename",
                lambda **kwargs: calls.append(kwargs) or str(tmp_path / "new.csv"),
            )

            rows.browse_export_file(var, "export_csv")

            dialog = parameters.EXPORT_FILES["export_csv"]
            assert calls == [
                {
                    "title": dialog.title,
                    "initialdir": str(tmp_path),
                    "initialfile": "old.csv",
                    "defaultextension": dialog.extension,
                    "filetypes": list(dialog.filetypes),
                }
            ]
            assert var.get() == str(tmp_path / "new.csv")
        finally:
            frame.destroy()

    def test_cancelled_browse_leaves_the_path_untouched(
        self, root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        frame = tk.Frame(root)
        try:
            var = tk.StringVar(master=frame, value="keep.json")
            monkeypatch.setattr(
                rows.filedialog, "asksaveasfilename", MagicMock(return_value="")
            )

            rows.browse_export_file(var, "export_json")

            assert var.get() == "keep.json"
        finally:
            frame.destroy()


class TestPreferenceTraces:
    def test_card_trace_saves_user_edits_once(self, root: tk.Tk) -> None:
        frame = tk.Frame(root)
        try:
            state = SimpleNamespace(
                library_stats_incremental=tk.StringVar(
                    master=frame, value="Incremental Scan"
                ),
                library_stats_export_csv=tk.StringVar(master=frame, value=""),
                library_stats_export_json=tk.StringVar(master=frame, value=""),
                library_stats_export_m3u=tk.StringVar(master=frame, value=""),
                library_stats_export_html=tk.StringVar(master=frame, value=""),
                library_stats_export_rekordbox=tk.StringVar(master=frame, value=""),
                library_stats_camelot=tk.BooleanVar(master=frame, value=False),
            )
            rows.trace_card_preferences(state)
            rows.trace_card_preferences(state)

            assert prefs.load_mode() == "Incremental Scan"
            state.library_stats_incremental.set("Full Scan")
            state.library_stats_export_csv.set("D:/user.csv")
            state.library_stats_camelot.set(True)

            assert prefs.load_mode() == "Full Scan"
            assert prefs.load_export_csv() == "D:/user.csv"
            assert prefs.load_camelot() is True
        finally:
            frame.destroy()

    def test_window_trace_saves_user_edits(self, root: tk.Tk) -> None:
        frame = tk.Frame(root)
        try:
            window = SimpleNamespace(
                scan_mode=tk.StringVar(master=frame, value="Direct Scan"),
                export_csv_var=tk.StringVar(master=frame, value=""),
                export_json_var=tk.StringVar(master=frame, value=""),
                export_m3u_var=tk.StringVar(master=frame, value=""),
                export_html_var=tk.StringVar(master=frame, value=""),
                export_rekordbox_var=tk.StringVar(master=frame, value=""),
                _camelot_var=tk.BooleanVar(master=frame, value=False),
            )
            rows.trace_window_preferences(window)

            window.scan_mode.set("Full Scan")
            window.export_html_var.set("D:/user.html")
            window._camelot_var.set(True)

            assert prefs.load_mode() == "Full Scan"
            assert prefs.load_export_html() == "D:/user.html"
            assert prefs.load_camelot() is True
        finally:
            frame.destroy()
