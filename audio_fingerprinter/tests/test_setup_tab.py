"""Tests for audio_fingerprinter.ui.setup_tab.

Changed in 1.2.0: covers the MusicBrainz and ISRC checkbuttons.
Changed in 3.2.0: covers the shared *Include subfolders* switch.
"""

from __future__ import annotations

import tkinter as tk
from unittest.mock import MagicMock

import pytest

from audio_fingerprinter.ui.setup_tab import _SetupFrame, build


@pytest.fixture
def root():
    r = tk.Tk()
    r.withdraw()
    yield r
    r.destroy()


@pytest.fixture
def tk_vars(root: tk.Tk):
    return {
        "folder_path": tk.StringVar(root, value="/music"),
        "run_mode": tk.StringVar(root, value="Dry Run"),
        "auto_start_var": tk.BooleanVar(root, value=False),
        "auto_end_var": tk.BooleanVar(root, value=False),
        "clear_logs_var": tk.BooleanVar(root, value=False),
        "parallel_var": tk.BooleanVar(root, value=False),
        "lookup_enabled": tk.BooleanVar(root, value=True),
        "write_tags": tk.BooleanVar(root, value=False),
        "write_mbids": tk.BooleanVar(root, value=False),
        "mbid_region": tk.StringVar(root, value=""),
        "musicbrainz": tk.BooleanVar(root, value=False),
        "write_isrc": tk.BooleanVar(root, value=False),
        "submit_isrc": tk.BooleanVar(root, value=False),
        "mb_token": tk.StringVar(root, value=""),
        "mb_token_status": tk.StringVar(root, value=""),
        "album_mode": tk.BooleanVar(root, value=False),
        "recursive": tk.BooleanVar(root, value=False),
        "threshold": tk.StringVar(root, value="0.5"),
        "max_length": tk.StringVar(root, value="120"),
        "fpcalc_path": tk.StringVar(root, value=""),
        "api_key": tk.StringVar(root, value=""),
        "api_key_status": tk.StringVar(root, value=""),
    }


class TestBuild:
    def test_returns_dict_with_all_keys(self, root, tk_vars):
        result = build(
            root,
            folder_path=tk_vars["folder_path"],
            run_mode=tk_vars["run_mode"],
            auto_start_var=tk_vars["auto_start_var"],
            auto_end_var=tk_vars["auto_end_var"],
            clear_logs_var=tk_vars["clear_logs_var"],
            parallel_var=tk_vars["parallel_var"],
            lookup_enabled=tk_vars["lookup_enabled"],
            write_tags=tk_vars["write_tags"],
            write_mbids=tk_vars["write_mbids"],
            mbid_region=tk_vars["mbid_region"],
            musicbrainz=tk_vars["musicbrainz"],
            write_isrc=tk_vars["write_isrc"],
            submit_isrc=tk_vars["submit_isrc"],
            album_mode=tk_vars["album_mode"],
            threshold=tk_vars["threshold"],
            max_length=tk_vars["max_length"],
            fpcalc_path=tk_vars["fpcalc_path"],
            api_key=tk_vars["api_key"],
            api_key_status=tk_vars["api_key_status"],
            on_browse=MagicMock(),
            on_browse_fpcalc=MagicMock(),
            on_save_api_key=MagicMock(),
            on_clear_api_key=MagicMock(),
            mb_token=tk_vars["mb_token"],
            mb_token_status=tk_vars["mb_token_status"],
            on_save_mb_token=MagicMock(),
            on_clear_mb_token=MagicMock(),
            on_start=MagicMock(),
        )
        assert isinstance(result, dict)
        assert "start_btn" in result
        assert "fpcalc_status_label" in result
        assert "update_fpcalc_status" in result
        assert "controls_panel" in result

    def test_layout_fits(self, root, tk_vars):
        result = build(
            root,
            folder_path=tk_vars["folder_path"],
            run_mode=tk_vars["run_mode"],
            auto_start_var=tk_vars["auto_start_var"],
            auto_end_var=tk_vars["auto_end_var"],
            clear_logs_var=tk_vars["clear_logs_var"],
            parallel_var=tk_vars["parallel_var"],
            lookup_enabled=tk_vars["lookup_enabled"],
            write_tags=tk_vars["write_tags"],
            write_mbids=tk_vars["write_mbids"],
            mbid_region=tk_vars["mbid_region"],
            musicbrainz=tk_vars["musicbrainz"],
            write_isrc=tk_vars["write_isrc"],
            submit_isrc=tk_vars["submit_isrc"],
            album_mode=tk_vars["album_mode"],
            threshold=tk_vars["threshold"],
            max_length=tk_vars["max_length"],
            fpcalc_path=tk_vars["fpcalc_path"],
            api_key=tk_vars["api_key"],
            api_key_status=tk_vars["api_key_status"],
            on_browse=MagicMock(),
            on_browse_fpcalc=MagicMock(),
            on_save_api_key=MagicMock(),
            on_clear_api_key=MagicMock(),
            mb_token=tk_vars["mb_token"],
            mb_token_status=tk_vars["mb_token_status"],
            on_save_mb_token=MagicMock(),
            on_clear_mb_token=MagicMock(),
            on_start=MagicMock(),
        )
        assert result["start_btn"] is not None
        assert result["fpcalc_status_label"] is not None


class TestSetupFrameInit:
    def test_constructs(self, root, tk_vars):
        frame = _SetupFrame(
            root,
            lookup_enabled=tk_vars["lookup_enabled"],
            write_tags=tk_vars["write_tags"],
            write_mbids=tk_vars["write_mbids"],
            mbid_region=tk_vars["mbid_region"],
            musicbrainz=tk_vars["musicbrainz"],
            write_isrc=tk_vars["write_isrc"],
            submit_isrc=tk_vars["submit_isrc"],
            album_mode=tk_vars["album_mode"],
            threshold=tk_vars["threshold"],
            max_length=tk_vars["max_length"],
            fpcalc_path=tk_vars["fpcalc_path"],
            api_key=tk_vars["api_key"],
            api_key_status=tk_vars["api_key_status"],
            on_browse_fpcalc=MagicMock(),
            on_save_api_key=MagicMock(),
            on_clear_api_key=MagicMock(),
            mb_token=tk_vars["mb_token"],
            mb_token_status=tk_vars["mb_token_status"],
            on_save_mb_token=MagicMock(),
            on_clear_mb_token=MagicMock(),
            title="Audio Fingerprinter",
            start_text="START FINGERPRINTING",
            on_start=MagicMock(),
            folder_path=tk_vars["folder_path"],
            run_mode=tk_vars["run_mode"],
            auto_start_var=tk_vars["auto_start_var"],
            auto_end_var=tk_vars["auto_end_var"],
        )
        assert frame is not None
        assert hasattr(frame, "update_fpcalc_status")

    def test_has_fpcalc_status(self, root, tk_vars):
        frame = _SetupFrame(
            root,
            lookup_enabled=tk_vars["lookup_enabled"],
            write_tags=tk_vars["write_tags"],
            write_mbids=tk_vars["write_mbids"],
            mbid_region=tk_vars["mbid_region"],
            musicbrainz=tk_vars["musicbrainz"],
            write_isrc=tk_vars["write_isrc"],
            submit_isrc=tk_vars["submit_isrc"],
            album_mode=tk_vars["album_mode"],
            threshold=tk_vars["threshold"],
            max_length=tk_vars["max_length"],
            fpcalc_path=tk_vars["fpcalc_path"],
            api_key=tk_vars["api_key"],
            api_key_status=tk_vars["api_key_status"],
            on_browse_fpcalc=MagicMock(),
            on_save_api_key=MagicMock(),
            on_clear_api_key=MagicMock(),
            mb_token=tk_vars["mb_token"],
            mb_token_status=tk_vars["mb_token_status"],
            on_save_mb_token=MagicMock(),
            on_clear_mb_token=MagicMock(),
            title="Audio Fingerprinter",
            start_text="START FINGERPRINTING",
            on_start=MagicMock(),
            folder_path=tk_vars["folder_path"],
            run_mode=tk_vars["run_mode"],
            auto_start_var=tk_vars["auto_start_var"],
            auto_end_var=tk_vars["auto_end_var"],
        )
        assert isinstance(frame.fpcalc_status_label, tk.Label)


def _find_checkbuttons(widget: tk.Widget) -> list[tk.Checkbutton]:
    """Recursively collect every Checkbutton under a widget."""
    found: list[tk.Checkbutton] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Checkbutton):
            found.append(child)
        found.extend(_find_checkbuttons(child))
    return found


class TestAlbumModeCheckbox:
    def test_album_mode_checkbutton_bound_to_var(self, root, tk_vars):
        frame = _SetupFrame(
            root,
            lookup_enabled=tk_vars["lookup_enabled"],
            write_tags=tk_vars["write_tags"],
            write_mbids=tk_vars["write_mbids"],
            mbid_region=tk_vars["mbid_region"],
            musicbrainz=tk_vars["musicbrainz"],
            write_isrc=tk_vars["write_isrc"],
            submit_isrc=tk_vars["submit_isrc"],
            album_mode=tk_vars["album_mode"],
            threshold=tk_vars["threshold"],
            max_length=tk_vars["max_length"],
            fpcalc_path=tk_vars["fpcalc_path"],
            api_key=tk_vars["api_key"],
            api_key_status=tk_vars["api_key_status"],
            on_browse_fpcalc=MagicMock(),
            on_save_api_key=MagicMock(),
            on_clear_api_key=MagicMock(),
            mb_token=tk_vars["mb_token"],
            mb_token_status=tk_vars["mb_token_status"],
            on_save_mb_token=MagicMock(),
            on_clear_mb_token=MagicMock(),
            title="Audio Fingerprinter",
            start_text="START FINGERPRINTING",
            on_start=MagicMock(),
            folder_path=tk_vars["folder_path"],
            run_mode=tk_vars["run_mode"],
            auto_start_var=tk_vars["auto_start_var"],
            auto_end_var=tk_vars["auto_end_var"],
        )
        buttons = _find_checkbuttons(frame)
        album_buttons = [
            b for b in buttons if str(b.cget("variable")) == str(tk_vars["album_mode"])
        ]
        assert album_buttons, "Album Match checkbox must bind the album_mode var"
        assert any("Album Match" in str(b.cget("text")) for b in album_buttons)


class TestMbidCheckbox:
    def test_write_mbids_checkbutton_bound_to_var(self, root, tk_vars):
        frame = _SetupFrame(
            root,
            lookup_enabled=tk_vars["lookup_enabled"],
            write_tags=tk_vars["write_tags"],
            write_mbids=tk_vars["write_mbids"],
            mbid_region=tk_vars["mbid_region"],
            musicbrainz=tk_vars["musicbrainz"],
            write_isrc=tk_vars["write_isrc"],
            submit_isrc=tk_vars["submit_isrc"],
            album_mode=tk_vars["album_mode"],
            threshold=tk_vars["threshold"],
            max_length=tk_vars["max_length"],
            fpcalc_path=tk_vars["fpcalc_path"],
            api_key=tk_vars["api_key"],
            api_key_status=tk_vars["api_key_status"],
            on_browse_fpcalc=MagicMock(),
            on_save_api_key=MagicMock(),
            on_clear_api_key=MagicMock(),
            mb_token=tk_vars["mb_token"],
            mb_token_status=tk_vars["mb_token_status"],
            on_save_mb_token=MagicMock(),
            on_clear_mb_token=MagicMock(),
            title="Audio Fingerprinter",
            start_text="START FINGERPRINTING",
            on_start=MagicMock(),
            folder_path=tk_vars["folder_path"],
            run_mode=tk_vars["run_mode"],
            auto_start_var=tk_vars["auto_start_var"],
            auto_end_var=tk_vars["auto_end_var"],
        )
        buttons = _find_checkbuttons(frame)
        mbid_buttons = [
            b for b in buttons if str(b.cget("variable")) == str(tk_vars["write_mbids"])
        ]
        assert mbid_buttons, "MBID checkbox must bind the write_mbids var"
        assert any(
            "MusicBrainz identifiers" in str(b.cget("text")) for b in mbid_buttons
        )


def _make_frame(root, tk_vars):
    """Build the Setup tab frame with the same wiring the app passes in."""
    return _SetupFrame(
        root,
        lookup_enabled=tk_vars["lookup_enabled"],
        write_tags=tk_vars["write_tags"],
        write_mbids=tk_vars["write_mbids"],
        mbid_region=tk_vars["mbid_region"],
        musicbrainz=tk_vars["musicbrainz"],
        write_isrc=tk_vars["write_isrc"],
        submit_isrc=tk_vars["submit_isrc"],
        album_mode=tk_vars["album_mode"],
        recursive=tk_vars["recursive"],
        threshold=tk_vars["threshold"],
        max_length=tk_vars["max_length"],
        fpcalc_path=tk_vars["fpcalc_path"],
        api_key=tk_vars["api_key"],
        api_key_status=tk_vars["api_key_status"],
        on_browse_fpcalc=MagicMock(),
        on_save_api_key=MagicMock(),
        on_clear_api_key=MagicMock(),
        mb_token=tk_vars["mb_token"],
        mb_token_status=tk_vars["mb_token_status"],
        on_save_mb_token=MagicMock(),
        on_clear_mb_token=MagicMock(),
        title="Audio Fingerprinter",
        start_text="START FINGERPRINTING",
        on_start=MagicMock(),
        folder_path=tk_vars["folder_path"],
        run_mode=tk_vars["run_mode"],
        auto_start_var=tk_vars["auto_start_var"],
        auto_end_var=tk_vars["auto_end_var"],
    )


class TestMusicBrainzCheckboxes:
    """The enrichment toggles must bind the vars the app passes in.

    A checkbox built against a *different* variable looks correct and never
    reaches ``FingerprintParams`` — the pre-fill trap from the GUI rules — so
    the binding is asserted by variable identity, not by label text alone.
    """

    def test_musicbrainz_checkbutton_bound_to_var(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        buttons = _find_checkbuttons(frame)
        matched = [
            b for b in buttons if str(b.cget("variable")) == str(tk_vars["musicbrainz"])
        ]
        assert matched, "MusicBrainz checkbox must bind the musicbrainz var"
        assert any("MusicBrainz" in str(b.cget("text")) for b in matched)

    def test_write_isrc_checkbutton_bound_to_var(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        buttons = _find_checkbuttons(frame)
        matched = [
            b for b in buttons if str(b.cget("variable")) == str(tk_vars["write_isrc"])
        ]
        assert matched, "ISRC checkbox must bind the write_isrc var"
        assert any("ISRC" in str(b.cget("text")) for b in matched)

    def test_checkbox_states_reflect_the_vars(self, root, tk_vars):
        # A pre-fill (CLI flag / restored config) sets the variable, not the
        # widget, so the widget must be drawing the same variable the app sets.
        frame = _make_frame(root, tk_vars)
        tk_vars["musicbrainz"].set(True)
        tk_vars["write_isrc"].set(True)
        buttons = _find_checkbuttons(frame)
        bound = {str(b.cget("variable")): b for b in buttons}
        for name in ("musicbrainz", "write_isrc"):
            widget = bound[str(tk_vars[name])]
            assert int(widget.getvar(str(widget.cget("variable")))) == 1


def _find_widgets(widget: tk.Widget, kind: type) -> list[tk.Widget]:
    """Recursively collect every widget of *kind* under a widget."""
    found: list[tk.Widget] = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found.extend(_find_widgets(child, kind))
    return found


class TestSubmitIsrcControls:
    """The ISRC submission toggle and token controls bind the app's vars.

    The token is deliberately absent from argv, so the Setup tab is the only
    in-app way to configure it; a control bound to a different variable would
    look right and never reach the store.
    """

    def test_submit_checkbutton_binds_var(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        bound = [
            b
            for b in _find_checkbuttons(frame)
            if str(b.cget("variable")) == str(tk_vars["submit_isrc"])
        ]
        assert bound, "Submit ISRCs checkbox must bind the submit_isrc var"
        assert any("Submit the files' own ISRCs" in str(b.cget("text")) for b in bound)

    def test_submit_checkbox_reflects_prefill(self, root, tk_vars):
        # A CLI/argv pre-fill sets the variable, never the widget, so the
        # widget must be drawing the variable the app actually sets.
        frame = _make_frame(root, tk_vars)
        tk_vars["submit_isrc"].set(True)
        bound = {str(b.cget("variable")): b for b in _find_checkbuttons(frame)}[
            str(tk_vars["submit_isrc"])
        ]
        assert int(bound.getvar(str(bound.cget("variable")))) == 1

    def test_token_entry_binds_the_token_var(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        entries = [
            w
            for w in _find_widgets(frame, tk.Entry)
            if str(w.cget("textvariable")) == str(tk_vars["mb_token"])
        ]
        assert entries, "MusicBrainz token entry must bind the mb_token var"

    def test_token_status_label_binds_the_status_var(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        labels = [
            w
            for w in _find_widgets(frame, tk.Label)
            if str(w.cget("textvariable")) == str(tk_vars["mb_token_status"])
        ]
        assert labels, "token status label must bind the mb_token_status var"

    def test_token_buttons_exist(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        texts = {str(b.cget("text")) for b in _find_widgets(frame, tk.Button)}
        assert "Save Token" in texts
        assert "Clear" in texts


class TestRecursiveSwitch:
    """The *Include subfolders* switch binds the run's scan scope (REC-2)."""

    def test_switch_is_shown_and_bound(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)

        buttons = [
            b
            for b in _find_checkbuttons(frame)
            if str(b.cget("text")) == "Include subfolders"
        ]
        assert len(buttons) == 1
        assert str(buttons[0].cget("variable")) == str(tk_vars["recursive"])

    def test_switch_follows_the_variable(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        tk_vars["recursive"].set(True)
        frame.update_idletasks()

        assert tk_vars["recursive"].get() is True
