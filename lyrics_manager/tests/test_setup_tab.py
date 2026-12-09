# Changed in 3.2.0: the *Include subfolders* switch (REC-2).
# Changed in 3.3.0: the request timeout is a slider (REC-2 follow-up).
"""tests/test_setup_tab.py — Lyrics Manager Setup tab wiring under a hidden Tk root.

Changed in 2.9.0: ``parent`` is the test's own container on the shared root
and the fixture destroys it, so a build cannot leave a second title label on the
session root for the shell contract to count and the module no longer declares
``clean_shared_root``.
"""

from __future__ import annotations

import tkinter as tk
from unittest.mock import MagicMock

from lyrics_manager.ui.setup_tab import build


def _checkbutton_variables(widget: tk.Widget) -> list[str]:
    found: list[str] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Checkbutton):
            found.append(str(child.cget("variable")))
        found.extend(_checkbutton_variables(child))
    return found


def _descendant_texts(widget: tk.Widget) -> list[str]:
    texts: list[str] = []
    for child in widget.winfo_children():
        if isinstance(child, (tk.Label, tk.Button, tk.Checkbutton, tk.LabelFrame)):
            texts.append(str(child.cget("text")))
        texts.extend(_descendant_texts(child))
    return texts


def _build_tab(parent: tk.Frame, **override: object) -> dict[str, object]:
    """Construct the Setup tab in *parent* and return its widgets."""
    kwargs: dict[str, object] = dict(
        folder_path=tk.StringVar(),
        run_mode=tk.StringVar(value="Dry Run"),
        provider=tk.StringVar(),
        request_timeout=tk.StringVar(value="10.0"),
        skip_existing=tk.BooleanVar(value=True),
        plain_fallback=tk.BooleanVar(value=True),
        auto_start_var=tk.BooleanVar(),
        auto_end_var=tk.BooleanVar(),
        clear_logs_var=tk.BooleanVar(),
        parallel_var=tk.BooleanVar(),
        on_browse=MagicMock(),
        on_start=MagicMock(),
        parallel_mode=tk.BooleanVar(),
        max_workers=tk.IntVar(value=4),
        on_save_preset=MagicMock(),
        on_delete_preset=MagicMock(),
        recursive=tk.BooleanVar(),
    )
    kwargs.update(override)
    return build(parent, **kwargs)  # type: ignore[arg-type]


class TestPresetRow:
    """The zero-argument preset callbacks must survive the base constructor
    and render the preset row (regression: the base __init__ used to clobber
    the subclass-set callbacks with its own None defaults, so the row was
    never created in the real window)."""

    def test_row_renders_with_zero_arg_handlers(self, parent: tk.Frame) -> None:
        widgets = _build_tab(parent)
        assert widgets["preset_combo"] is not None
        assert "refresh_preset_list" in widgets

    def test_row_hidden_without_save_handler(self, parent: tk.Frame) -> None:
        widgets = _build_tab(parent, on_save_preset=None)
        assert "preset_combo" not in widgets
        assert "refresh_preset_list" not in widgets

    def test_save_button_is_wired(self, parent: tk.Frame) -> None:
        save = MagicMock()
        widgets = _build_tab(parent, on_save_preset=save)
        combo = widgets["preset_combo"]
        assert combo is not None
        buttons = [
            child
            for child in combo.master.winfo_children()
            if isinstance(child, tk.Button)
        ]
        save_button = next(
            button for button in buttons if button.cget("text") == "Save"
        )
        assert save_button is not None

    def test_delete_button_is_wired(self, parent: tk.Frame) -> None:
        delete = MagicMock()
        widgets = _build_tab(parent, on_delete_preset=delete)
        combo = widgets["preset_combo"]
        assert combo is not None
        buttons = [
            child
            for child in combo.master.winfo_children()
            if isinstance(child, tk.Button)
        ]
        delete_button = next(
            button for button in buttons if button.cget("text") == "Delete"
        )
        assert delete_button is not None

    def test_refresh_seeds_preset_values(self, parent: tk.Frame) -> None:
        widgets = _build_tab(parent)
        refresh = widgets["refresh_preset_list"]
        assert callable(refresh)
        refresh(["A", "B"])
        assert list(widgets["preset_combo"]["values"]) == ["A", "B"]


class TestIncludeSubfolders:
    """The tab offers the scope switch bound to the window's variable."""

    def test_the_switch_is_bound_to_the_variable(self, parent: tk.Frame) -> None:
        var = tk.BooleanVar()
        _build_tab(parent, recursive=var)
        assert str(var) in _checkbutton_variables(parent)

    def test_the_switch_is_captioned(self, parent: tk.Frame) -> None:
        _build_tab(parent)
        assert "Include subfolders" in _descendant_texts(parent)

    def test_no_switch_without_a_variable(self, parent: tk.Frame) -> None:
        _build_tab(parent, recursive=None)
        assert "Include subfolders" not in _descendant_texts(parent)


def _find_scales(widget: tk.Widget) -> list[tk.Scale]:
    found: list[tk.Scale] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Scale):
            found.append(child)
        found.extend(_find_scales(child))
    return found


def _find_entries(widget: tk.Widget) -> list[tk.Entry]:
    found: list[tk.Entry] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Entry):
            found.append(child)
        found.extend(_find_entries(child))
    return found


class TestTimeoutSlider:
    """The request timeout is a slider over the range the tool accepts."""

    def test_the_timeout_binds_to_a_slider(self, parent: tk.Frame) -> None:
        var = tk.StringVar(value="10.0")
        _build_tab(parent, request_timeout=var)
        bound = {str(scale.cget("variable")) for scale in _find_scales(parent)}
        assert str(var) in bound

    def test_the_timeout_has_no_typed_entry(self, parent: tk.Frame) -> None:
        var = tk.StringVar(value="10.0")
        _build_tab(parent, request_timeout=var)
        typed = {str(entry.cget("textvariable")) for entry in _find_entries(parent)}
        assert str(var) not in typed

    def test_the_slider_spans_one_to_sixty_seconds(self, parent: tk.Frame) -> None:
        var = tk.StringVar(value="10.0")
        _build_tab(parent, request_timeout=var)
        scale = next(
            widget
            for widget in _find_scales(parent)
            if str(widget.cget("variable")) == str(var)
        )
        assert float(scale.cget("from")) == 1
        assert float(scale.cget("to")) == 60
