"""Tests for the Stem Separator Setup tab.

The row is optional: the tab builds without a variable for the stack's own
smoke tests, and draws the switch only when the window passes one.

Changed in 3.2.0: initial version, covering the *Include subfolders* row.
Changed in 3.3.0: locks the scrolling settings column - the tab fits the
850x950 window it opens at, and the start button stays outside the column.

Changed in 3.5.1: Phase 5 locks the output layout and mix file Guide links.
"""

from __future__ import annotations

import tkinter as tk

from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.ui_common import GuideLink
from stem_separator.core.models import STEM_NAMES
from stem_separator.ui import setup_tab
from tests.quick_help import iter_widgets


def _checkbuttons(widget: tk.Misc) -> list[tk.Checkbutton]:
    found: list[tk.Checkbutton] = []
    if isinstance(widget, tk.Checkbutton):
        found.append(widget)
    for child in widget.winfo_children():
        found.extend(_checkbuttons(child))
    return found


def _build(parent: tk.Frame, recursive: tk.BooleanVar | None) -> None:
    def _noop() -> None:
        return None

    setup_tab.build(
        parent,
        folder_path=tk.StringVar(master=parent, value=""),
        output_dir=tk.StringVar(master=parent, value=""),
        model=tk.StringVar(master=parent, value="htdemucs"),
        stem_vars={
            stem: tk.BooleanVar(master=parent, value=True) for stem in STEM_NAMES
        },
        write_mix=tk.BooleanVar(master=parent, value=False),
        device=tk.StringVar(master=parent, value="auto"),
        device_status=tk.StringVar(master=parent, value=""),
        run_mode=tk.StringVar(master=parent, value="Dry Run"),
        on_browse=_noop,
        on_browse_output=_noop,
        on_refresh_device=_noop,
        on_start=_noop,
        auto_start_var=tk.BooleanVar(master=parent, value=False),
        auto_end_var=tk.BooleanVar(master=parent, value=False),
        clear_logs_var=tk.BooleanVar(master=parent, value=False),
        parallel_var=tk.BooleanVar(master=parent, value=False),
        recursive=recursive,
    )


class TestIncludeSubfolders:
    """The switch is the window's, not a second copy of the setting."""

    def test_the_row_is_bound_to_the_window_variable(self, parent) -> None:
        var = tk.BooleanVar(master=parent, value=False)

        _build(parent, var)

        variables = [str(b.cget("variable")) for b in _checkbuttons(parent)]
        assert str(var) in variables

    def test_without_a_variable_the_row_is_absent(self, parent) -> None:
        _build(parent, None)

        texts = [str(b.cget("text")) for b in _checkbuttons(parent)]
        assert "Include subfolders" not in texts


class TestSetupScrolls:
    """The settings scroll so the tab fits the window it opens at (3.3.0)."""

    def _tab(self, parent: tk.Frame) -> setup_tab._SetupFrame:
        _build(parent, None)
        tab = parent.pack_slaves()[-1]
        assert isinstance(tab, setup_tab._SetupFrame)
        tab.update_idletasks()
        return tab

    def test_the_tab_fits_the_default_window_height(self, parent: tk.Frame) -> None:
        tab = self._tab(parent)

        assert tab.winfo_reqheight() <= SuiteApp.window_size[1]
        assert tab.scrolled_body is not None

    def test_the_start_button_is_outside_the_scrolling_column(
        self, parent: tk.Frame
    ) -> None:
        tab = self._tab(parent)
        body = tab.scrolled_body
        assert body is not None
        assert tab.start_btn is not None
        assert tab.pack_slaves().index(tab.start_btn) < tab.pack_slaves().index(body)


class TestGuideLinks:
    """The output layout and mix explanations are Guide links (Phase 5)."""

    def test_explanations_are_guide_links(self, parent: tk.Frame) -> None:
        _build(parent, None)
        widgets = list(iter_widgets(parent))
        links = {
            widget.target_key: str(widget.cget("text"))
            for widget in widgets
            if isinstance(widget, GuideLink)
        }
        assert links["stem_separator.output_layout"] == "Guide: Output layout"
        assert links["stem_separator.setup.mix"] == "Guide: Mix file"
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert "Also write mix.wav" in texts
        assert not any("Also write mix.wav (sum" in text for text in texts)
        assert not any("Each track gets its own subfolder" in text for text in texts)
