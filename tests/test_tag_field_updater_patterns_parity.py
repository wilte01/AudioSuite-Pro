"""The Tag Field Updater card's pattern box and saved group reach the run.

Changed in 3.4.0: card gained patterns/group; Changed in 3.8.0: --template.
Could not try several patterns or reload a named set.  This test
types into the card, loads a saved group into it, and reads the built argv back
through the tool's own parser, so a value that stops travelling fails here.
Changed in 4.1.0: the card uses the shared full default pattern set and a Load
button for saved groups (W4-3).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

import pytest

from audio_suite_shared import suite_config
from master_driver.runner.arg_builder import _build_utility_tool_args
from master_driver.ui.cards import tag_field_updater_card
from tag_field_updater.core.filename_patterns import DEFAULT_PATTERNS
from tag_field_updater.utils import cli_args as tag_cli
from tag_field_updater.utils.config import ActionGroup


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep card preference traces away from the developer's config."""
    path = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", path)
    monkeypatch.setattr(suite_config, "_LOCK_PATH", path.with_suffix(".json.lock"))
    suite_config._invalidate_cache()
    yield
    suite_config._invalidate_cache()


def _button(frame: tk.Misc, text: str):
    """Return the ttk Button under *frame* whose caption is *text*."""
    for widget in _find(frame, ttk.Button):
        if str(widget.cget("text")) == text:
            return widget
    raise AssertionError(f"no button labelled {text!r}")


class _State:
    """The card's variables plus the two the builder reads for display flags."""

    def __init__(self, parent: tk.Misc) -> None:
        self.module_toggles = {
            "tag_field_updater": tk.BooleanVar(master=parent, value=True)
        }
        self.tag_field_updater_filename_mode = tk.BooleanVar(master=parent, value=True)
        self.tag_field_updater_patterns = tk.StringVar(
            master=parent, value="\n".join(DEFAULT_PATTERNS)
        )
        self.tag_field_updater_action_group = tk.StringVar(master=parent, value="")
        self.tag_field_updater_only_fill_blanks = tk.BooleanVar(
            master=parent, value=True
        )
        self.tag_field_updater_rule_template = tk.StringVar(master=parent, value="")
        self.util_clear_logs_var = tk.BooleanVar(master=parent, value=False)
        self.parallel_var = tk.BooleanVar(master=parent, value=False)


def _find(widget: tk.Misc, cls: type) -> list[tk.Misc]:
    """Return every descendant of *cls* under *widget*."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        if isinstance(child, cls):
            found.append(child)
        found.extend(_find(child, cls))
    return found


def _combo_for(frame: tk.Misc, variable: tk.Variable) -> ttk.Combobox:
    """Return the combobox bound to *variable*."""
    for combo in _find(frame, ttk.Combobox):
        if str(combo.cget("textvariable")) == str(variable):
            return combo
    raise AssertionError("no combobox is bound to the expected variable")


def test_the_box_and_its_variable_carry_every_pattern(parent: tk.Frame) -> None:
    """The prefill route and the typing route write the same variable."""
    frame = tk.Frame(parent)
    frame.pack()
    state = _State(parent)
    tag_field_updater_card.build(frame, state)

    (box,) = _find(frame, tk.Text)
    assert box.get("1.0", "end-1c") == "\n".join(DEFAULT_PATTERNS)

    state.tag_field_updater_patterns.set("%artist% - %title%\n%artist%_%title%")
    assert box.get("1.0", "end-1c") == "%artist% - %title%\n%artist%_%title%"

    box.delete("1.0", "end")
    box.insert("1.0", "%track%. %title%")
    box.edit_modified(True)
    box.event_generate("<<Modified>>")

    assert state.tag_field_updater_patterns.get() == "%track%. %title%"


def test_the_card_says_a_pattern_is_required(parent: tk.Frame) -> None:
    """The card names the field the batch refuses to launch without."""
    frame = tk.Frame(parent)
    frame.pack()
    state = _State(parent)
    state.tag_field_updater_patterns.set("")
    tag_field_updater_card.build(frame, state)

    required = [
        str(label.cget("text"))
        for label in _find(frame, tk.Label)
        if "Required when Tag from filenames is ticked" in str(label.cget("text"))
    ]
    assert required, "the card does not say a pattern is required"
    assert "pattern" in required[0]


def test_a_saved_group_fills_the_box(parent: tk.Frame) -> None:
    """Choosing a group copies its patterns and its write mode into the card."""
    frame = tk.Frame(parent)
    frame.pack()
    state = _State(parent)
    tag_field_updater_card.build(frame, state)
    group = ActionGroup(
        "Bandcamp", ("%artist% - %title%", "%artist%_%title%"), only_fill_blanks=False
    )

    with patch.object(
        tag_field_updater_card.action_config, "get_action_group", return_value=group
    ):
        state.tag_field_updater_action_group.set("Bandcamp")
        _button(frame, "Load").invoke()

    assert state.tag_field_updater_patterns.get().splitlines() == list(group.patterns)
    assert state.tag_field_updater_only_fill_blanks.get() is False
    assert state.tag_field_updater_rule_template.get() == ""
    assert state.tag_field_updater_filename_mode.get() is True


def test_the_patterns_and_the_group_reach_the_run(parent: tk.Frame, tmp_path) -> None:
    """Every line travels as its own ``--pattern``, which the tool reads back."""
    state = _State(parent)
    state.tag_field_updater_patterns.set("%artist% - %title%\n%artist%_%title%")
    state.tag_field_updater_action_group.set("Bandcamp")
    state.tag_field_updater_only_fill_blanks.set(False)

    argv = _build_utility_tool_args(
        "tag_field_updater", str(tmp_path), "--live", "--start", "--end", state
    )

    assert argv.count("--pattern") == 2
    parsed = tag_cli.parse(["Tag_Field_Updater.pyw", *argv])
    assert parsed.patterns == ("%artist% - %title%", "%artist%_%title%")
    assert parsed.action_group == "Bandcamp"
    assert parsed.only_fill_blanks is False


def test_a_rule_template_clears_the_filename_source(parent: tk.Frame) -> None:
    """Choosing a rule template turns the filename source off on the card."""
    frame = tk.Frame(parent)
    frame.pack()
    state = _State(parent)
    tag_field_updater_card.build(frame, state)

    state.tag_field_updater_rule_template.set("GenreClean")
    _combo_for(frame, state.tag_field_updater_rule_template).event_generate(
        "<<ComboboxSelected>>"
    )

    assert state.tag_field_updater_filename_mode.get() is False


def test_the_template_reaches_the_run(parent: tk.Frame, tmp_path) -> None:
    """A chosen rule template travels as ``--template`` with no pattern flags."""
    state = _State(parent)
    state.tag_field_updater_rule_template.set("GenreClean")

    argv = _build_utility_tool_args(
        "tag_field_updater", str(tmp_path), "--live", "--start", "--end", state
    )

    assert "--pattern" not in argv
    assert "--action-group" not in argv
    assert argv[argv.index("--template") + 1] == "GenreClean"
    parsed = tag_cli.parse(["Tag_Field_Updater.pyw", *argv])
    assert parsed.rule_template == "GenreClean"
