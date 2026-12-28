"""Tests for audio_fingerprinter.ui.rows.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-6).
"""

from __future__ import annotations

import tkinter as tk
from unittest.mock import MagicMock

from audio_fingerprinter.core import parameters
from audio_fingerprinter.ui import rows
from audio_suite_shared import styles


def _find(widget: tk.Misc, kind: type) -> list[tk.Widget]:
    found: list[tk.Widget] = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found.extend(_find(child, kind))
    return found


class TestRows:
    def test_switch_row_binds_its_variable_and_label(self, parent) -> None:
        variable = tk.BooleanVar(parent, value=False)
        spec = parameters.PARAMETERS[0]
        button = rows.switch_row(parent, spec, variable)
        assert str(button.cget("text")) == spec.label
        assert str(button.cget("variable")) == str(variable)
        assert str(button.cget("disabledforeground")) == styles.FG_SUB

    def test_secret_row_masks_and_wires_its_buttons_and_status(self, parent) -> None:
        variable = tk.StringVar(parent, value="")
        status = tk.StringVar(parent, value="stored")
        save = MagicMock()
        clear = MagicMock()
        rows.secret_row(
            parent,
            "AcoustID API Key:",
            variable,
            status,
            save,
            clear,
            save_text="Save Key",
        )
        entry = _find(parent, tk.Entry)[0]
        assert str(entry.cget("show")) == "*"
        assert str(entry.cget("textvariable")) == str(variable)
        buttons = {str(b.cget("text")): b for b in _find(parent, tk.Button)}
        assert set(buttons) == {"Save Key", "Clear"}
        buttons["Save Key"].invoke()
        buttons["Clear"].invoke()
        save.assert_called_once()
        clear.assert_called_once()
        labels = _find(parent, tk.Label)
        assert any(str(label.cget("text")) == "AcoustID API Key:" for label in labels)
        assert any(str(label.cget("textvariable")) == str(status) for label in labels)

    def test_fpcalc_row_has_the_canonical_label_and_browse(self, parent) -> None:
        variable = tk.StringVar(parent, value="")
        on_browse = MagicMock()
        rows.fpcalc_row(
            parent,
            parameters.PARAMETERS[1],
            variable,
            on_browse,
        )
        entry = _find(parent, tk.Entry)[0]
        assert str(entry.cget("textvariable")) == str(variable)
        button = _find(parent, tk.Button)[0]
        assert str(button.cget("text")) == "Browse"
        button.invoke()
        on_browse.assert_called_once()
        labels = _find(parent, tk.Label)
        assert any(
            str(label.cget("text")) == parameters.PARAMETERS[1].label
            for label in labels
        )

    def test_bind_dependency_rows_greys_out_and_clears_dependents(self, parent) -> None:
        write_tags = tk.BooleanVar(parent, value=False)
        write_mbids = tk.BooleanVar(parent, value=False)
        musicbrainz = tk.BooleanVar(parent, value=False)
        write_isrc = tk.BooleanVar(parent, value=False)
        submit_isrc = tk.BooleanVar(parent, value=False)
        mbids_button = tk.Checkbutton(parent, variable=write_mbids)
        isrc_button = tk.Checkbutton(parent, variable=write_isrc)
        submit_button = tk.Checkbutton(parent, variable=submit_isrc)
        rows.bind_dependency_rows(
            write_tags,
            write_mbids,
            musicbrainz,
            write_isrc,
            submit_isrc,
            mbids_button,
            isrc_button,
            submit_button,
        )
        assert str(mbids_button.cget("state")) == "disabled"
        assert str(isrc_button.cget("state")) == "disabled"
        assert str(submit_button.cget("state")) == "disabled"

        write_tags.set(True)
        assert str(mbids_button.cget("state")) == "normal"
        assert str(isrc_button.cget("state")) == "disabled"
        assert str(submit_button.cget("state")) == "disabled"

        write_mbids.set(True)
        musicbrainz.set(True)
        assert str(isrc_button.cget("state")) == "normal"
        assert str(submit_button.cget("state")) == "normal"
        write_isrc.set(True)
        submit_isrc.set(True)

        write_tags.set(False)
        assert write_mbids.get() is False
        assert write_isrc.get() is False
        assert submit_isrc.get() is True
        assert str(submit_button.cget("state")) == "normal"
        assert str(mbids_button.cget("state")) == "disabled"
        assert str(isrc_button.cget("state")) == "disabled"

        musicbrainz.set(False)
        assert submit_isrc.get() is False
        assert str(submit_button.cget("state")) == "disabled"
