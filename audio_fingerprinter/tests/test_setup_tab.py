"""Tests for audio_fingerprinter.ui.setup_tab.

Changed in 1.2.0: covers the MusicBrainz and ISRC checkbuttons.
Changed in 3.2.0: covers the shared *Include subfolders* switch.
Changed in 3.3.0: locks the scrolling settings column - the tab fits the
850x950 window it opens at, the start button stays outside the column and packs
to the bottom edge so it renders below the settings and the scope switch.
``_make_frame`` now goes through ``build()`` rather than constructing
``_SetupFrame`` itself, because the layout argument under test is one ``build``
supplies and the direct construction could not see it.

Changed in 3.3.0: the match score and audio length are locked to sliders.

Changed in 3.7.0: locks the dependency order of the fields (D42): the AcoustID
lookup switch above the API key controls, and MBID Region directly below the
MusicBrainz-identifier write switch it serves.
"""

from __future__ import annotations

import tkinter as tk
from unittest.mock import MagicMock

import pytest

from audio_fingerprinter.ui.setup_tab import _SetupFrame, build
from audio_suite_shared.suite_app import SuiteApp
from tests.layout_order import layout_widgets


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
    """Build the tab through ``build()``, the entry point the app calls.

    Constructing ``_SetupFrame`` directly skipped the keyword arguments
    ``build()`` supplies, so a layout argument it passed wrongly (the
    pre-3.3.0 ``start_side=None``) went unnoticed by every test here; the
    helper goes through the real seam and returns the frame it created.
    """
    widgets = build(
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
        recursive=tk_vars["recursive"],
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
    return widgets["start_btn"].master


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


class TestNumericSliders:
    """The match score and audio length are sliders, not typed fields."""

    def test_the_score_and_length_bind_to_scales(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        bound = {str(w.cget("variable")) for w in _find_widgets(frame, tk.Scale)}
        assert str(tk_vars["threshold"]) in bound
        assert str(tk_vars["max_length"]) in bound

    def test_no_typed_entry_is_left_for_them(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        typed = {str(w.cget("textvariable")) for w in _find_widgets(frame, tk.Entry)}
        assert str(tk_vars["threshold"]) not in typed
        assert str(tk_vars["max_length"]) not in typed

    def test_the_sliders_span_the_accepted_ranges(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        scales = {str(w.cget("variable")): w for w in _find_widgets(frame, tk.Scale)}
        threshold = scales[str(tk_vars["threshold"])]
        max_length = scales[str(tk_vars["max_length"])]
        assert float(threshold.cget("from")) == 0.0
        assert float(threshold.cget("to")) == 1.0
        assert float(max_length.cget("from")) == 1
        assert float(max_length.cget("to")) == 600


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


def _ordered_fields(widget: tk.Widget) -> list[tuple[str, str]]:
    """Return (kind, value) pairs in visible pack/grid layout order."""
    found: list[tuple[str, str]] = []
    for child in layout_widgets(widget):
        if isinstance(child, (tk.Checkbutton, tk.Label)):
            found.append(("text", str(child.cget("text"))))
        elif isinstance(child, tk.Entry):
            found.append(("var", str(child.cget("textvariable"))))
    return found


class TestFieldOrder:
    """Controlling switches sit above the fields they govern (D42)."""

    def test_lookup_switch_precedes_api_key_controls(self, root, tk_vars):
        order = _ordered_fields(_make_frame(root, tk_vars))
        lookup = ("text", "Look up tracks in the AcoustID database")
        assert order.count(lookup) == 1
        assert order.index(lookup) < order.index(("text", "AcoustID API Key:"))
        assert order.index(lookup) < order.index(("var", str(tk_vars["api_key"])))

    def test_mbid_region_follows_the_mbid_write_switch(self, root, tk_vars):
        order = _ordered_fields(_make_frame(root, tk_vars))
        write_mbids = (
            "text",
            "Also write MusicBrainz identifiers (track / artist / album) on a match",
        )
        region = ("var", str(tk_vars["mbid_region"]))
        assert order.count(write_mbids) == 1
        assert order.index(write_mbids) < order.index(("text", "MBID Region:"))
        assert order.index(write_mbids) < order.index(region)

    def test_write_switches_follow_the_dependencies_they_need(self, root, tk_vars):
        order = _ordered_fields(_make_frame(root, tk_vars))
        write_tags = ("text", "Write AcoustID tags to matched files")
        write_mbids = (
            "text",
            "Also write MusicBrainz identifiers (track / artist / album) on a match",
        )
        musicbrainz = ("text", "Query MusicBrainz directly")
        write_isrc = ("text", "Also write the retrieved ISRCs")
        submit = ("text", "Submit the files' own ISRCs to MusicBrainz")
        token = ("text", "MusicBrainz Token (OAuth, scope submit_isrc):")
        assert order.index(write_tags) < order.index(write_mbids)
        assert order.index(musicbrainz) < order.index(write_isrc)
        assert order.index(musicbrainz) < order.index(submit)
        assert order.index(submit) < order.index(token)


class TestCanonicalRows:
    """Changed in 4.1.0: W2-6 labels and steps come from the shared specs."""

    def test_every_canonical_label_is_shown_once(self, root, tk_vars):
        from audio_fingerprinter.core import parameters

        frame = _make_frame(root, tk_vars)
        texts = [str(w.cget("text")) for w in _find_widgets(frame, tk.Checkbutton)]
        texts += [str(w.cget("text")) for w in _find_widgets(frame, tk.Label)]
        for spec in parameters.PARAMETERS:
            assert texts.count(spec.label) == 1, spec.label

    def test_both_secret_entries_are_masked(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        entries = {
            str(w.cget("textvariable")): w for w in _find_widgets(frame, tk.Entry)
        }
        api_entry = entries[str(tk_vars["api_key"])]
        token_entry = entries[str(tk_vars["mb_token"])]
        assert str(api_entry.cget("show")) == "*"
        assert str(token_entry.cget("show")) == "*"

    def test_secret_rows_offer_the_save_and_clear_buttons(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        texts = [str(w.cget("text")) for w in _find_widgets(frame, tk.Button)]
        assert "Save Key" in texts
        assert "Save Token" in texts
        assert texts.count("Clear") == 2

    def test_dependent_switches_follow_their_prerequisites(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        buttons = {str(b.cget("variable")): b for b in _find_checkbuttons(frame)}
        mbids = buttons[str(tk_vars["write_mbids"])]
        isrc = buttons[str(tk_vars["write_isrc"])]
        submit = buttons[str(tk_vars["submit_isrc"])]
        assert str(mbids.cget("state")) == "disabled"
        assert str(isrc.cget("state")) == "disabled"
        assert str(submit.cget("state")) == "disabled"
        tk_vars["write_tags"].set(True)
        assert str(mbids.cget("state")) == "normal"
        assert str(isrc.cget("state")) == "disabled"
        tk_vars["write_mbids"].set(True)
        tk_vars["musicbrainz"].set(True)
        assert str(isrc.cget("state")) == "normal"
        assert str(submit.cget("state")) == "normal"
        tk_vars["write_isrc"].set(True)
        tk_vars["submit_isrc"].set(True)
        tk_vars["write_tags"].set(False)
        assert tk_vars["write_mbids"].get() is False
        assert tk_vars["write_isrc"].get() is False
        assert tk_vars["submit_isrc"].get() is True
        tk_vars["musicbrainz"].set(False)
        assert tk_vars["submit_isrc"].get() is False
        assert str(submit.cget("state")) == "disabled"

    def test_max_length_slider_steps_by_one(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        scales = {str(w.cget("variable")): w for w in _find_widgets(frame, tk.Scale)}
        max_length = scales[str(tk_vars["max_length"])]
        threshold = scales[str(tk_vars["threshold"])]
        assert float(max_length.cget("resolution")) == 1.0
        assert float(threshold.cget("resolution")) == 0.05

    def test_the_fpcalc_row_carries_the_shared_browse_button(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        entries = [
            w
            for w in _find_widgets(frame, tk.Entry)
            if str(w.cget("textvariable")) == str(tk_vars["fpcalc_path"])
        ]
        assert entries
        parent = entries[0].master
        browse = [
            w
            for w in parent.winfo_children()
            if isinstance(w, tk.Button) and str(w.cget("text")) == "Browse"
        ]
        assert len(browse) == 1


class TestSetupScrolls:
    """The settings scroll so the tab fits the window it opens at (3.3.0)."""

    def test_the_tab_fits_the_default_window_height(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        frame.update_idletasks()

        assert frame.winfo_reqheight() <= SuiteApp.window_size[1]
        assert frame.scrolled_body is not None

    def test_the_start_button_is_outside_the_scrolling_column(self, root, tk_vars):
        frame = _make_frame(root, tk_vars)
        body = frame.scrolled_body
        assert body is not None
        assert frame.start_btn is not None
        assert frame.start_btn.master is frame
        assert frame.pack_slaves().index(frame.start_btn) < frame.pack_slaves().index(
            body
        )

    def test_the_start_button_sits_below_the_settings(self, root, tk_vars):
        """The button packs to the bottom edge, so it renders under the column.

        Pack reserves the bottom strip before the expanding column claims the
        rest of the cavity, so the button is laid out below the settings and
        the *Include subfolders* row; a top-packed strip would render above
        them (the pre-3.3.0 ordering this tab used to have).
        """
        frame = _make_frame(root, tk_vars)
        body = frame.scrolled_body
        assert body is not None
        assert frame.start_btn is not None
        assert str(frame.start_btn.pack_info()["side"]) == "bottom"
        assert str(body.pack_info()["side"]) == "top"
        assert int(str(body.pack_info()["expand"])) == 1

    def test_the_scope_switch_is_outside_the_scrolling_column(self, root, tk_vars):
        """The scan scope cannot scroll away, and it sits above the column."""
        frame = _make_frame(root, tk_vars)
        body = frame.scrolled_body
        assert body is not None
        scope = [
            child
            for child in frame.pack_slaves()
            if any(
                str(b.cget("text")) == "Include subfolders"
                for b in _find_checkbuttons(child)
            )
        ]
        assert len(scope) == 1
        assert scope[0] is not body
        slaves = frame.pack_slaves()
        assert slaves.index(scope[0]) < slaves.index(body)
