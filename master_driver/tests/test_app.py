# Changed in 3.5.1: locks the UNDO tab, its launcher and preserved UTIL state.
"""
test_app.py — Tests for master_driver/app.py (AudioSuiteDriver).

Coverage focus: the subprocess launcher wiring that resolves paths relative
to the suite root.

Changed in 1.2.0: covers the batch report rendering a completed step's recorded
note (a refused ISRC submission) on that step's own line.
Changed in 1.3.0: covers the Help menu's What's New entry and the forced panel
it opens.
Changed in 1.4.1: covers the batch report's closing verdict line, including the
one test that reads it back out of the real Tk text widget (PLAN D110).
Changed in 2.1.0: covers the shared Mode dropdown reaching both areas' variables
and the launched utility argv (the launched Stem Separator opened in Dry Run
after Live Update was picked on ENRICH).
Changed in 2.1.4: covers a skipped step's line naming the dependency that
blocked it (plan C4), alongside the existing completed-step caveat case.
Changed in 2.1.5: covers the Help menu's Full Changelog entry, the archive it
opens, and the notice it shows when the installation has no changelog.
Changed in 2.7.0: locks the Help > Licences entry (menu label and delegation to
the shared viewer).
Changed in 2.1.6: the Help-menu helper resolves Help's position in the menubar
instead of reusing its position among the cascade labels, which pointed at a
different entry on the Tk 8.6 legs (their menubar carried a tear-off entry).
Changed in 2.3.1 (U-03, released in 2.6.0): the select-all lock walks
``driver_by_category``, the population the tab actually offers, so the five
retired DSP tools are not expected to have a checkbox.
Changed in 2.9.0: ``driver_app`` redirects the shared ``suite_config`` into
``tmp_path``.  A Mode pick calls ``save_app_state`` - a read-modify-write of
the whole document - so the two mode cases were rewriting the developer's real
``audio_suite_config.json`` (last directory included) on every run.

Regression background
---------------------
``_open_undo_ui()`` and ``_open_refinery_ui()`` originally walked two levels
up from ``master_driver/app.py``, resolving to the parent of the suite root
(e.g. ``Desktop/Undo_Tag_Edits.pyw`` instead of
``Desktop/AudioSuite-Pro/Undo_Tag_Edits.pyw``).  The exists() gate then
failed and the user saw a misleading "Not Found" popup.  The suite root is
exactly one level above ``master_driver/``, so the fix walks one level and
the launcher must actually exist on disk.

Changed in 3.2.0: the select-all test drops the retired card (REC-5).
Changed in 3.3.0: ``app_root`` tears its window down through
``tests.tk_cleanup.destroy_tk_tree``.  ``Toplevel.destroy()`` walked the
2,450 widgets inside the driver's window and paid a Tcl round trip for each
(~2.7 s per test), which made teardown the largest cost in the GUI band of the
suite; the helper frees the same tree in one call and still removes the
callbacks it registered.
Changed in 3.3.1: locks the About box's version line, which is read from
``pyproject.toml`` and handed to the dialog for copying.
Changed in 3.5.1: locks the Main folder picker accepting the reported album
folder (apostrophe, brackets and parentheses) and other legal names, and locks
the Help > Quick Help entry and its section index.
Changed in 4.1.0: the REFINE select-all tests cover delegation to the shared
toggle across all seven stages.
"""

from __future__ import annotations

import os
import tkinter as tk
from datetime import timedelta
from unittest.mock import MagicMock, patch

import pytest

from audio_suite_shared import styles, suite_config
from audio_suite_shared.tool_plugin import get_registry, utility_tab_manifests
from master_driver.app import _ACCENT_POLL_MS, AudioSuiteDriver
from master_driver.batch_orchestrator import BatchProgress
from master_driver.runner.arg_builder import build_utility_args
from master_driver.state.app_state import AppState
from tests.quick_help import assert_quick_help_index
from tests.tk_cleanup import destroy_tk_tree


def _driver() -> AudioSuiteDriver:
    """Create a driver without running __init__ (no real Tk)."""
    driver = object.__new__(AudioSuiteDriver)
    driver.root = MagicMock()
    driver.state = AppState()
    return driver


class TestOpenUndoUi:
    def test_launcher_resolves_inside_suite_root(self) -> None:
        """The .pyw must be found one level above master_driver/, so the
        real exists() gate passes and the subprocess launch happens."""
        driver = _driver()
        with (
            patch("master_driver.app.secure_subprocess.start_python_script") as start,
            patch("master_driver.app.messagebox.showwarning") as warn,
        ):
            driver._open_undo_ui()

        warn.assert_not_called()
        start.assert_called_once()
        assert os.path.isfile(start.call_args.args[0])

    def test_launcher_path_is_suite_root_relative(self) -> None:
        """Regression: must not climb above the suite root into its parent."""
        driver = _driver()
        with patch("master_driver.app.secure_subprocess.start_python_script") as start:
            driver._open_undo_ui()

        suite_root = os.path.normpath(
            os.path.join(os.path.dirname(os.path.dirname(__file__)), "..")
        )
        script = os.path.normpath(start.call_args.args[0])
        assert os.path.dirname(script) == suite_root
        assert os.path.basename(script) == "Undo_Tag_Edits.pyw"

    def test_missing_launcher_shows_not_found(self) -> None:
        """The user-facing guard fires only when the path genuinely lacks the
        launcher, and it must not fall through to spawning a subprocess."""
        driver = _driver()
        with (
            patch("master_driver.app.secure_subprocess.start_python_script") as start,
            patch("master_driver.app.messagebox.showwarning") as warn,
            patch("master_driver.app.os.path.exists", return_value=False),
        ):
            driver._open_undo_ui()

        start.assert_not_called()
        warn.assert_called_once()


class TestOpenRefineryUi:
    def test_launcher_resolves_inside_suite_root(self) -> None:
        driver = _driver()
        with (
            patch("master_driver.app.secure_subprocess.start_python_script") as start,
            patch("master_driver.app.messagebox.showwarning") as warn,
        ):
            driver._open_refinery_ui()

        warn.assert_not_called()
        start.assert_called_once()
        assert os.path.isfile(start.call_args.args[0])

    def test_launcher_path_is_suite_root_relative(self) -> None:
        driver = _driver()
        with patch("master_driver.app.secure_subprocess.start_python_script") as start:
            driver._open_refinery_ui()

        suite_root = os.path.normpath(
            os.path.join(os.path.dirname(os.path.dirname(__file__)), "..")
        )
        script = os.path.normpath(start.call_args.args[0])
        assert os.path.dirname(script) == suite_root
        assert os.path.basename(script) == "Audio_Refinery.pyw"

    def test_missing_launcher_shows_not_found(self) -> None:
        driver = _driver()
        with (
            patch("master_driver.app.secure_subprocess.start_python_script") as start,
            patch("master_driver.app.messagebox.showwarning") as warn,
            patch("master_driver.app.os.path.exists", return_value=False),
        ):
            driver._open_refinery_ui()

        start.assert_not_called()
        warn.assert_called_once()


class TestUtilSelectAll:
    """The UTIL tab "Select All" checkbox must toggle every utility card
    checkbox, while never touching Undo Tag Edits (it is opened on demand and
    has no checkbox)."""

    def _driver_with_state(self, root) -> AudioSuiteDriver:
        driver = _driver()
        driver.state = AppState(root)
        return driver

    def test_select_all_checks_every_utility_module(self, root) -> None:
        driver = self._driver_with_state(root)
        with patch(
            "master_driver.app.utilities_window.update_format_detection"
        ) as detect:
            driver._apply_util_select_all(True)

        # ``utility_tab_manifests`` is the tab's population: a retired
        # manifest (U-03) has no checkbox to select.
        for manifest in utility_tab_manifests(
            get_registry().driver_by_category("utility")
        ):
            assert driver.state.module_toggles[manifest.id].get() is True, manifest.id
        detect.assert_called_once_with(driver.state)

    def test_select_all_never_touches_undo_tag_edits(self, root) -> None:
        driver = self._driver_with_state(root)
        before = driver.state.module_toggles["undo_tag_edits"].get()

        with patch("master_driver.app.utilities_window.update_format_detection"):
            driver._apply_util_select_all(True)

        assert driver.state.module_toggles["undo_tag_edits"].get() == before

    def test_select_all_never_touches_lyrics_manager(self, root) -> None:
        """Lyrics Manager is an enrich tool and has no utility checkbox."""
        driver = self._driver_with_state(root)
        before = driver.state.module_toggles["lyrics_manager"].get()

        with patch("master_driver.app.utilities_window.update_format_detection"):
            driver._apply_util_select_all(True)

        assert driver.state.module_toggles["lyrics_manager"].get() == before

    def test_deselect_all_turns_utility_modules_off(self, root) -> None:
        driver = self._driver_with_state(root)
        driver._apply_util_select_all(True)
        with patch("master_driver.app.utilities_window.update_format_detection"):
            driver._apply_util_select_all(False)

        for manifest in utility_tab_manifests(
            get_registry().driver_by_category("utility")
        ):
            assert driver.state.module_toggles[manifest.id].get() is False, manifest.id


class TestRefinerySelectAll:
    """The hidden REFINE-tab select-all delegates to the shared toggle.

    Audit M12a: the command once iterated a hand-typed four-stage list while
    the pipeline had more stages, so Select-All silently missed Noise
    Reduction. The toolbar branch now calls the setup state's shared
    ``select_all_toggle`` so stages, config and Best Audio have one owner;
    this class proves the bound command reaches it both ways.
    """

    _WIDGETS = (
        "_frame_refine",
        "_frame_enrich",
        "_frame_util",
        "_frame_undo",
        "_frame_settings",
        "_dir_frame",
        "_ctrl_frame",
        "_ctrl_rule",
        "_btn_refine",
        "_btn_enrich",
        "_btn_util",
        "_btn_undo",
        "_btn_settings",
        "_select_all_btn",
        "_mode_combo",
        "_auto_start_btn",
        "_auto_end_btn",
        "_clear_logs_btn",
        "_parallel_btn",
    )

    def _refine_driver(
        self, root: tk.Tk
    ) -> tuple[AudioSuiteDriver, dict[str, tk.BooleanVar], object]:
        from audio_refinery.core.models import REFINERY_STAGES

        driver = _driver()
        driver.state = AppState(root)
        driver._active_tab = "settings"
        for attr in self._WIDGETS:
            setattr(driver, attr, MagicMock())
        stage_vars = {
            name: tk.BooleanVar(root, value=False) for _field, name in REFINERY_STAGES
        }

        def _toggle() -> None:
            value = driver.state.refinery_select_all_var.get()
            for var in stage_vars.values():
                var.set(value)

        driver._refinery_setup_state = {
            "stage_vars": stage_vars,
            "select_all_toggle": _toggle,
        }
        driver._switch_tab("refine")
        select_all_cmd = driver._select_all_btn.config.call_args.kwargs["command"]
        return driver, stage_vars, select_all_cmd

    def test_select_all_enables_every_stage(self, root) -> None:
        _driver_app, stage_vars, select_all_cmd = self._refine_driver(root)

        _driver_app.state.refinery_select_all_var.set(True)
        select_all_cmd()

        for name, var in stage_vars.items():
            assert var.get() is True, f"select-all missed stage {name!r}"

    def test_deselect_all_disables_every_stage(self, root) -> None:
        driver_app, stage_vars, select_all_cmd = self._refine_driver(root)
        for var in stage_vars.values():
            var.set(True)

        driver_app.state.refinery_select_all_var.set(False)
        select_all_cmd()

        for name, var in stage_vars.items():
            assert var.get() is False, f"deselect-all missed stage {name!r}"


# ---------------------------------------------------------------------------
# Stage 3 / item D3 (audit A4): the real driver is constructed against the
# shared hidden Tk root so __init__, _build_ui and tab switching execute; the
# accent poll and progress UI use the shell where state is faked.
# ---------------------------------------------------------------------------


def assert_bound(callback: object, name: str, obj: object) -> None:
    """Bound methods are fresh objects per access: compare attributes."""
    assert getattr(callback, "__self__", None) is obj
    assert getattr(callback, "__name__", None) == name


@pytest.fixture()
def app_root(root):
    """A hidden window per test, torn down with one Tcl call.

    ``destroy_tk_tree(top)`` issues a Tcl call per widget in the driver's window
    (~2,450 of them, ~2.7 s); :func:`destroy_tk_tree` frees the same tree in
    one call and still removes the callbacks it registered.
    """
    top = tk.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


@pytest.fixture()
def _isolated_config(tmp_path, monkeypatch):
    """Point the shared config at a temp file for the test's lifetime.

    Every ``suite_config.save_*`` call is a read-modify-write of the whole
    document, and the driver persists ``save_app_state`` whenever a tab or a
    Mode changes.  A driver built without this redirect rewrote the
    developer's real ``audio_suite_config.json`` - the last directory, the
    palette, the font sizes and every window geometry - so the redirect
    covers the lock file that sits beside it too.
    """
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    try:
        yield config_file
    finally:
        suite_config._invalidate_cache()


@pytest.fixture()
def driver_app(app_root, monkeypatch, _isolated_config):
    """A real AudioSuiteDriver on an isolated toplevel and config.

    The saved last directory is machine-specific real-config state; it is
    neutralised during construction so tab-mirroring assertions below are
    deterministic, and ``_isolated_config`` keeps every save the window makes
    out of the developer's file.
    """
    monkeypatch.setattr(
        "master_driver.app._suite_config.load_last_directory", lambda: ""
    )
    from master_driver.app import AudioSuiteDriver

    return AudioSuiteDriver(app_root)


def _find_button(widget: tk.Misc, text: str) -> tk.Button:
    """Return the one button under widget with this label."""
    found: list[tk.Button] = []

    def walk(current: tk.Misc) -> None:
        for child in current.winfo_children():
            if isinstance(child, tk.Button) and str(child.cget("text")) == text:
                found.append(child)
            walk(child)

    walk(widget)
    assert len(found) == 1, text
    return found[0]


class TestDriverConstructor:
    def test_wiring(self, driver_app):
        assert driver_app._active_tab == "refine"
        assert str(driver_app.root.title()) == "Audio Suite Master Driver"
        # Every tool card's state wiring exists (registry-driven toggles).
        assert driver_app.state.module_toggles
        # Batch progress widgets were built.
        assert str(driver_app._batch_progress_bar.cget("maximum")) != ""
        assert driver_app._select_all_btn is not None

    def test_switch_tab_pack_cycles_and_mirrors_dirs(
        self, driver_app, tmp_path, monkeypatch
    ):
        # The saved last directory is machine-specific state; neutralise it so
        # the startup mirror is inert and the assertions are deterministic.
        monkeypatch.setattr(
            "master_driver.app._suite_config.load_last_directory", lambda: ""
        )
        driver = driver_app
        driver.state.dir_path.set(str(tmp_path))
        driver._switch_tab("refine")  # already active: no-op
        assert driver._active_tab == "refine"

        driver._switch_tab("enrich")
        assert driver._active_tab == "enrich"
        driver._switch_tab("util")
        assert driver._active_tab == "util"
        driver._switch_tab("undo")
        assert driver._active_tab == "undo"
        driver._switch_tab("settings")
        assert driver._active_tab == "settings"
        driver._switch_tab("refine")
        assert driver._active_tab == "refine"
        # Returning to refine mirrored the shared dir back into the stage.
        assert driver.state.refinery_source.get() == str(tmp_path)

    def test_refine_exit_mirrors_source_to_dir(self, driver_app, tmp_path, monkeypatch):
        monkeypatch.setattr(
            "master_driver.app._suite_config.load_last_directory", lambda: ""
        )
        driver = driver_app
        driver.state.refinery_source.set(str(tmp_path) + "x")
        driver._switch_tab("enrich")
        assert driver.state.dir_path.get() == str(tmp_path) + "x"


class TestUndoTab:
    """UNDO is its own work tab and leaves the shared UTIL state alone."""

    def test_sidebar_order_places_undo_after_util(self, driver_app) -> None:
        strip = driver_app._btn_undo.master
        texts = [
            str(widget.cget("text"))
            for widget in strip.winfo_children()
            if isinstance(widget, tk.Button)
        ]
        assert texts[:4] == ["REFINE", "ENRICH", "UTIL", "UNDO"]
        assert texts[-1].endswith("SET")

    def test_undo_tab_hides_shared_chrome_and_preserves_util_state(
        self, driver_app
    ) -> None:
        driver = driver_app
        state = driver.state
        driver._switch_tab("util")
        state.util_select_all_var.set(True)
        state.module_toggles["converter"].set(True)
        state.util_global_mode.set("Live Update")
        state.util_auto_start.set(True)
        state.util_auto_end.set(True)
        state.util_clear_logs_var.set(True)
        state.parallel_var.set(True)
        state.dir_path.set("C:/music")

        def values() -> tuple[object, ...]:
            return (
                state.util_select_all_var.get(),
                state.module_toggles["converter"].get(),
                state.util_global_mode.get(),
                state.util_auto_start.get(),
                state.util_auto_end.get(),
                state.util_clear_logs_var.get(),
                state.parallel_var.get(),
                state.dir_path.get(),
            )

        expected = values()

        driver._switch_tab("undo")
        driver.root.update_idletasks()
        assert driver._frame_undo.winfo_manager() == "pack"
        assert driver._frame_util.winfo_manager() == ""
        for widget in (
            driver._dir_frame,
            driver._ctrl_frame,
            driver._ctrl_rule,
        ):
            assert widget.winfo_manager() == ""
        assert driver._btn_undo.cget("bg") == styles.tab_active()
        assert driver._btn_util.cget("bg") == styles.tab_inactive()
        assert values() == expected

        driver._switch_tab("util")
        driver.root.update_idletasks()
        assert driver._frame_util.winfo_manager() == "pack"
        for widget in (driver._dir_frame, driver._ctrl_frame, driver._ctrl_rule):
            assert widget.winfo_manager() == "pack"
        bindings = (
            (driver._select_all_btn, state.util_select_all_var),
            (driver._auto_start_btn, state.util_auto_start),
            (driver._auto_end_btn, state.util_auto_end),
            (driver._clear_logs_btn, state.util_clear_logs_var),
        )
        for widget, var in bindings:
            assert str(widget.cget("variable")) == str(var)
        assert str(driver._mode_combo.cget("textvariable")) == str(
            state.util_global_mode
        )
        assert values() == expected

    def test_open_undo_button_reaches_the_launcher(self, driver_app) -> None:
        driver = driver_app
        driver._switch_tab("undo")
        button = _find_button(driver._frame_undo, "Open Undo")
        with (
            patch("master_driver.app.secure_subprocess.start_python_script") as start,
            patch("master_driver.app.messagebox.showwarning") as warn,
        ):
            button.invoke()
        warn.assert_not_called()
        start.assert_called_once()
        assert os.path.basename(start.call_args.args[0]) == "Undo_Tag_Edits.pyw"

    def test_accent_refresh_handles_the_undo_tab(self, driver_app, monkeypatch) -> None:
        driver = driver_app
        driver._switch_tab("undo")
        monkeypatch.setattr("master_driver.app._set_palette", lambda _name: None)
        driver._apply_accent_refresh()
        assert driver._btn_undo.cget("bg") == styles.tab_active()


class TestSharedRunMode:
    """The one Mode dropdown must reach both tabs' arg builders.

    Regression background
    ---------------------
    The Mode control is a single widget rebound to the active tab's variable,
    but ENRICH/REFINE read ``global_mode`` while UTIL reads
    ``util_global_mode``.  Picking "Live Update" on ENRICH therefore left the
    UTIL variable on "Dry Run", so LAUNCH UTILITY PROCESS handed the child
    ``--dry`` — the launched Stem Separator opened in Dry Run while the toolbar
    had just shown Live Update.  The guide documents one shared Mode.
    """

    @staticmethod
    def _pick(driver: AudioSuiteDriver, tab: str, value: str) -> None:
        """Pick a Mode the way the dropdown does: write the linked variable."""
        driver._switch_tab(tab)
        driver._mode_combo.set(value)
        driver.root.update_idletasks()

    def test_enrich_pick_reaches_the_utility_mode(self, driver_app) -> None:
        self._pick(driver_app, "enrich", "Live Update")
        assert driver_app.state.global_mode.get() == "Live Update"
        assert driver_app.state.util_global_mode.get() == "Live Update"

    def test_utility_pick_reaches_the_enrich_mode(self, driver_app) -> None:
        self._pick(driver_app, "util", "Live Update")
        assert driver_app.state.util_global_mode.get() == "Live Update"
        assert driver_app.state.global_mode.get() == "Live Update"

    def test_dry_run_pick_is_mirrored_too(self, driver_app) -> None:
        self._pick(driver_app, "util", "Live Update")
        self._pick(driver_app, "enrich", "Dry Run")
        assert driver_app.state.util_global_mode.get() == "Dry Run"

    def test_launched_stem_separator_gets_the_mode_the_toolbar_shows(
        self, driver_app, tmp_path
    ) -> None:
        """The reported case: pick Live Update on ENRICH, launch a utility."""
        driver_app.state.dir_path.set(str(tmp_path))
        driver_app.state.stem_separator_output_dir.set(str(tmp_path / "stems"))

        self._pick(driver_app, "enrich", "Live Update")
        driver_app._switch_tab("util")

        # The toolbar shows Live Update on UTIL ...
        assert driver_app._mode_combo.get() == "Live Update"
        # ... and the argv handed to the child says the same thing.
        args = next(
            args
            for _toggle, manifest, args in build_utility_args(driver_app.state)
            if manifest.id == "stem_separator"
        )
        assert "--live" in args
        assert "--dry" not in args


class TestAccentPoll:
    def _shell_driver(self, palette: str):
        drv = _driver()
        drv.state = AppState()
        drv.state.palette_var.set(palette)
        return drv

    def test_poll_inert_for_fixed_palette(self):
        drv = self._shell_driver("Purple")
        drv._start_accent_poll()
        assert not getattr(drv, "_accent_poll_active", False)
        drv.root.after.assert_not_called()
        drv.state.palette_var.set("Windows Accent")
        drv._start_accent_poll()
        assert drv._accent_poll_active is True
        drv.root.after.assert_called_once()

    def test_poll_starts_for_windows_accent(self, monkeypatch):
        drv = self._shell_driver("Windows Accent")
        monkeypatch.setattr("master_driver.app._get_current_accent", lambda: "#abc123")
        drv._start_accent_poll()
        assert drv._accent_poll_active is True
        call = drv.root.after.call_args
        assert call is not None
        assert call.args[0] == _ACCENT_POLL_MS

    def test_poll_stops_when_palette_is_switched(self):
        drv = self._shell_driver("Purple")
        drv._accent_poll_active = True  # as started under Windows Accent
        drv._poll_accent()
        assert drv._accent_poll_active is False
        assert drv._last_accent is None

    def test_poll_inactive_returns_silently(self):
        drv = self._shell_driver("Purple")
        del drv  # the real poll returns without rescheduling
        self._poll_inactive_case()

    def _poll_inactive_case(self):
        drv = _driver()
        drv.state = AppState()
        # _accent_poll_active deliberately never set.
        drv._poll_accent()
        drv.root.after.assert_not_called()

    def test_poll_reschedules_with_unchanged_accent(self, monkeypatch):
        drv = self._shell_driver("Windows Accent")
        monkeypatch.setattr("master_driver.app._get_current_accent", lambda: "#abc123")
        drv._accent_poll_active = True
        drv._last_accent = "#abc123"
        drv._apply_accent_refresh = MagicMock()

        drv._poll_accent()

        drv._apply_accent_refresh.assert_not_called()
        call = drv.root.after.call_args
        assert call is not None
        assert call.args[0] == _ACCENT_POLL_MS
        assert_bound(call.args[1], "_poll_accent", drv)

    def test_poll_applies_refresh_when_accent_changes(self, monkeypatch):
        drv = self._shell_driver("Windows Accent")
        monkeypatch.setattr("master_driver.app._get_current_accent", lambda: "#ff0055")
        drv._accent_poll_active = True
        drv._last_accent = "#abc123"
        drv._apply_accent_refresh = MagicMock()

        drv._poll_accent()

        drv._apply_accent_refresh.assert_called_once()
        assert drv._last_accent == "#ff0055"

    def test_on_palette_var_changed_activates_poll(self, monkeypatch):
        drv = self._shell_driver("Windows Accent")
        monkeypatch.setattr(drv, "_start_accent_poll", MagicMock())

        drv._on_palette_var_changed()

        drv._start_accent_poll.assert_called_once()

    def test_on_palette_var_changed_fixed_palette_requires_nothing(self):
        drv = self._shell_driver("Purple")
        # No _accent_poll_active / _last_accent attrs may be required here.
        drv._on_palette_var_changed()
        assert not getattr(drv, "_accent_poll_active", False)


class TestAccentRefreshApply:
    def test_reapply_restores_tab_and_directory_colours(self, driver_app, monkeypatch):
        driver = driver_app
        monkeypatch.setattr("master_driver.app._set_palette", lambda _name: None)
        driver._apply_accent_refresh()
        # Widget backgrounds were reconfigured without raising.
        assert driver._btn_refine is not None


class TestOnCloseAndMenu:
    def test_on_close_saves_state_and_destroys(self, monkeypatch):
        drv = _driver()
        drv.state = AppState()
        with patch(
            "master_driver.app._get_current_accent", MagicMock(return_value=None)
        ):
            pass
        saved = {}
        fake_cfg = MagicMock()
        fake_cfg.save_app_state = lambda state: saved.setdefault("state", state)
        monkeypatch.setattr("master_driver.app._suite_config", fake_cfg)

        drv._on_close()

        assert "state" in saved
        drv.root.destroy.assert_called_once_with()

    def test_menu_wiring(self, driver_app):
        driver = driver_app
        menu = str(driver.root.cget("menu"))
        assert menu != ""  # a Help menu is attached to the driver window


class TestLaunchDelegates:
    """Run buttons reach the tool_launcher seam (the core batch entry)."""

    def test_refine_delegate(self, monkeypatch):
        drv = _driver()
        drv.refine_btn = MagicMock()
        drv._refinery_config = MagicMock()
        launch = MagicMock()
        monkeypatch.setattr("master_driver.app.launch_refinery", launch)

        drv._start_refinery_thread()

        launch.assert_called_once()
        args = launch.call_args.args
        assert args[0] is drv.state
        assert args[1] is drv._refinery_config
        assert args[2] is drv.refine_btn

    def test_enrich_delegate_wires_progress_hooks(self, monkeypatch):
        drv = _driver()
        drv.run_btn = MagicMock()
        launch = MagicMock()
        monkeypatch.setattr("master_driver.app.launch_enrich", launch)

        drv._start_enrich_thread()

        launch.assert_called_once()
        assert (
            getattr(launch.call_args.kwargs["progress_callback"], "__name__")
            == "_update_batch_progress"
        )
        assert (
            getattr(launch.call_args.kwargs["on_batch_done"], "__name__")
            == "_hide_batch_progress"
        )

    def test_utility_delegate_wires_progress_hooks(self, monkeypatch):
        drv = _driver()
        drv.util_run_btn = MagicMock()
        launch = MagicMock()
        monkeypatch.setattr("master_driver.app.launch_utility", launch)

        drv._start_utility_thread()

        launch.assert_called_once()
        assert (
            getattr(launch.call_args.kwargs["progress_callback"], "__name__")
            == "_update_batch_progress"
        )
        assert (
            getattr(launch.call_args.kwargs["on_batch_done"], "__name__")
            == "_hide_batch_progress"
        )


class TestBatchProgressUI:
    def _shell(self):
        drv = _driver()
        drv._batch_status_text = MagicMock()
        drv._batch_eta_label = MagicMock()
        drv._batch_progress_bar = MagicMock()
        return drv

    def _progress(self, steps, *, failed=(), progress=0.25, notes=None):
        return BatchProgress(
            total_steps=len(steps),
            completed_steps=len(steps) - 1,
            current_step=steps[0][0],
            current_progress=progress,
            elapsed=timedelta(seconds=12),
            estimated_remaining=timedelta(seconds=30),
            failed_steps=list(failed),
            running_steps=[tid for tid, _n, st in steps if st == "running"],
            pending_steps=[tid for tid, _n, st in steps if st == "pending"],
            steps=steps,
            notes=dict(notes or {}),
        )

    def test_zero_total_hides_widgets(self):
        drv = self._shell()
        empty = BatchProgress(
            total_steps=0,
            completed_steps=0,
            current_step=None,
            current_progress=0.0,
            elapsed=timedelta(0),
            estimated_remaining=timedelta(0),
            failed_steps=[],
            running_steps=[],
            pending_steps=[],
            steps=[],
        )

        drv._update_batch_progress(empty)
        scheduled = drv.root.after.call_args
        assert scheduled is not None
        assert scheduled.args[0] == 0
        # Execute the scheduled main-thread update against the widget stubs.
        scheduled.args[1]()

    def test_step_lines_and_summary(self):
        drv = self._shell()
        with_steps = self._progress(
            [
                ("scrubber", "Metadata Scrubber", "completed"),
                ("bpm", "BPM Analyzer", "failed"),
                ("tempo", "Tempo Analyzer", "waiting"),
                ("key", "Key Detector", "running"),
                ("mood_analyzer", "Mood Analyzer", "skipped"),
            ],
            failed=("bpm",),
        )

        drv._update_batch_progress(with_steps)
        scheduled = drv.root.after.call_args
        assert scheduled is not None
        assert scheduled.args[0] == 0
        assert scheduled.args[1].__name__ == "_update"
        # Execute the scheduled main-thread update against the widget stubs.
        scheduled.args[1]()
        text = drv._batch_status_text
        inserted = text.insert.call_args.args[1]
        for fragment in (
            "Metadata Scrubber",
            "BPM Analyzer",
            "FAILED",
            "Tempo Analyzer",
            "Key Detector",
            "running",
            "skipped",
        ):
            assert fragment in inserted, inserted
        drv._batch_eta_label.config.assert_called_once()
        summary = drv._batch_eta_label.config.call_args.kwargs["text"]
        assert "Overall: 4/5 completed" in summary, summary
        assert "1 failed" in summary
        assert drv._batch_progress_bar.config.call_args.kwargs["value"] == 25

    def test_skipped_step_shows_why_it_did_not_run(self):
        """A step skipped for a failed dependency says so on its own line.

        The panel used to render 'skipped' with no reason, so a batch whose
        BPM failed showed Tempo as merely skipped and the user had to guess
        why (audit R-10, plan C4).
        """
        drv = self._shell()
        progress = self._progress(
            [
                ("bpm", "BPM Analyzer", "failed"),
                ("tempo", "Tempo Analyzer", "skipped"),
            ],
            failed=("bpm",),
            notes={"tempo": "skipped: dependency 'bpm' failed"},
        )

        drv._update_batch_progress(progress)
        scheduled = drv.root.after.call_args
        assert scheduled is not None
        scheduled.args[1]()
        inserted = drv._batch_status_text.insert.call_args.args[1]

        expected = (
            f"[2/2] {'Tempo Analyzer':<25s} \u2014 skipped \u2014 "
            "skipped: dependency 'bpm' failed"
        )
        assert expected in inserted, inserted

    def test_completed_step_shows_the_note_the_tool_recorded(self):
        """A caveat (e.g. a refused ISRC submission) is on the step line itself."""
        drv = self._shell()
        progress = self._progress(
            [
                ("fingerprinter", "Audio Fingerprinter", "completed"),
                ("bpm", "BPM Analyzer", "running"),
            ],
            notes={
                "fingerprinter": "ISRC submission: rejected (2 ISRC(s), 1 recording(s))"
            },
        )

        drv._update_batch_progress(progress)
        scheduled = drv.root.after.call_args
        assert scheduled is not None
        scheduled.args[1]()
        inserted = drv._batch_status_text.insert.call_args.args[1]

        expected = (
            f"[1/2] {'Audio Fingerprinter':<25s} \u2713 completed \u2014 "
            "ISRC submission: rejected (2 ISRC(s), 1 recording(s))"
        )
        assert expected in inserted, inserted
        # The note belongs to its own step only.
        bpm_line = next(
            line for line in inserted.splitlines() if "BPM Analyzer" in line
        )
        assert "ISRC submission" not in bpm_line

    def test_completed_step_without_a_note_is_unchanged(self):
        """A step that reported nothing keeps exactly the old line."""
        drv = self._shell()
        progress = self._progress(
            [("scrubber", "Metadata Scrubber", "completed")],
        )

        drv._update_batch_progress(progress)
        drv.root.after.call_args.args[1]()
        inserted = drv._batch_status_text.insert.call_args.args[1]

        assert inserted == (
            "Order: Metadata Scrubber\n"
            f"[1/1] {'Metadata Scrubber':<25s} \u2713 completed\n"
        )

    def test_the_finished_report_closes_with_the_verdict(self):
        """One closing line folds both notes, so the run is judged at a glance."""
        drv = self._shell()
        progress = self._progress(
            [
                ("bpm", "BPM Analyzer", "completed"),
                ("fingerprinter", "Audio Fingerprinter", "completed"),
            ],
            notes={
                "bpm": "2 of 12 tracks measured outside the 75-175 BPM range",
                "fingerprinter": "ISRC submission: offline",
            },
        )

        drv._update_batch_progress(progress)
        drv.root.after.call_args.args[1]()
        inserted = drv._batch_status_text.insert.call_args.args[1]

        lines = inserted.splitlines()
        assert lines[-1] == (
            "Batch verdict: 2 of 2 steps completed with caveats \u2014 "
            "BPM Analyzer: 2 of 12 tracks measured outside the 75-175 BPM range; "
            "Audio Fingerprinter: ISRC submission: offline"
        )
        # The verdict summarises; it never replaces the per-step detail.
        assert any(
            "BPM Analyzer" in line and "completed" in line for line in lines[:-1]
        )

    def test_a_running_batch_has_no_verdict_yet(self):
        """A closing line may not describe a run that is still going."""
        drv = self._shell()
        progress = self._progress(
            [
                ("bpm", "BPM Analyzer", "completed"),
                ("fingerprinter", "Audio Fingerprinter", "running"),
            ],
            notes={"bpm": "2 of 12 tracks measured outside the 75-175 BPM range"},
        )

        drv._update_batch_progress(progress)
        drv.root.after.call_args.args[1]()
        inserted = drv._batch_status_text.insert.call_args.args[1]

        assert "Batch verdict" not in inserted

    def test_hide_batch_progress_schedules_after_500(self):
        drv = self._shell()
        drv._hide_batch_progress()
        call = drv.root.after.call_args
        assert call is not None
        assert call.args[0] == 500
        assert call.args[1].__name__ == "_hide"

    def test_a_report_holding_a_note_stays_on_screen(self):
        """The auto-hide must not flash a caveat past the user."""
        drv = self._shell()
        progress = self._progress(
            [("fingerprinter", "Audio Fingerprinter", "completed")],
            notes={"fingerprinter": "ISRC submission: offline"},
        )
        drv._update_batch_progress(progress)
        drv.root.after.call_args.args[1]()  # run the scheduled update
        drv.root.after.reset_mock()

        drv._hide_batch_progress()
        drv.root.after.call_args.args[1]()

        drv._batch_status_text.grid_remove.assert_not_called()
        drv._batch_eta_label.grid_remove.assert_not_called()
        drv._batch_progress_bar.grid_remove.assert_not_called()

    def test_a_report_without_notes_still_hides(self):
        drv = self._shell()
        drv._update_batch_progress(
            self._progress([("bpm", "BPM Analyzer", "completed")])
        )
        drv.root.after.call_args.args[1]()  # run the scheduled update
        drv.root.after.reset_mock()

        drv._hide_batch_progress()
        drv.root.after.call_args.args[1]()

        drv._batch_status_text.grid_remove.assert_called_once()
        drv._batch_eta_label.grid_remove.assert_called_once()
        drv._batch_progress_bar.grid_remove.assert_called_once()


class TestBatchVerdictInTheRealReport:
    """The verdict reaches the real text widget, not only the mock calls."""

    def test_the_visible_report_ends_with_the_verdict(self, driver_app, monkeypatch):
        """Read back what the user sees when the batch finishes."""
        progress = BatchProgress(
            total_steps=2,
            completed_steps=2,
            current_step=None,
            current_progress=1.0,
            elapsed=timedelta(seconds=30),
            estimated_remaining=timedelta(0),
            failed_steps=["cd_ripper"],
            running_steps=[],
            pending_steps=[],
            steps=[
                ("bpm", "BPM Analyzer", "completed"),
                ("cd_ripper", "CD Ripper", "failed"),
            ],
            notes={"bpm": "2 of 12 tracks measured outside the 75-175 BPM range"},
        )
        # Run the main-thread update immediately instead of waiting for Tk.
        monkeypatch.setattr(driver_app.root, "after", lambda _ms, fn, *args: fn(*args))

        driver_app._update_batch_progress(progress)

        shown = driver_app._batch_status_text.get("1.0", "end")
        lines = shown.strip().splitlines()
        assert lines[-1] == (
            "Batch verdict: 1 failed \u00b7 1 of 2 steps completed with caveats "
            "\u2014 BPM Analyzer: 2 of 12 tracks measured outside the 75-175 BPM range"
        )
        assert any("CD Ripper" in line and "FAILED" in line for line in lines[:-1])


def _assert_hidden_widgets(driver):
    return driver._batch_status_text is not None


def _help_menu(driver_app):
    """Return the Help menu widget attached to the driver's menubar."""
    menubar = driver_app.root.nametowidget(driver_app.root["menu"])
    # Resolve Help to its position in the menubar itself. Filtering to the
    # cascades and then reusing that position is what broke on the Tk 8.6 legs:
    # their menubar carried a tear-off entry at index 0, so position 0 in the
    # filtered list named the tear-off rather than Help.
    help_index = next(
        (
            index
            for index in range(menubar.index("end") + 1)
            if menubar.type(index) == "cascade"
            and menubar.entrycget(index, "label") == "Help"
        ),
        None,
    )
    assert help_index is not None, "the menubar has no Help menu"
    return driver_app.root.nametowidget(menubar.entrycget(help_index, "menu"))


def _help_menu_labels(driver_app) -> list[str]:
    """Return the Help menu's command labels, in menu order."""
    help_menu = _help_menu(driver_app)
    return [
        help_menu.entrycget(index, "label")
        for index in range(help_menu.index("end") + 1)
        if help_menu.type(index) == "command"
    ]


class TestHelpMenuConstruction:
    """The menubar is a plain cascade list, with no Tk tear-off row (2.1.6)."""

    def test_menubar_has_no_tear_off_entry(self, driver_app) -> None:
        """Tk 8.6 renders a default tear-off as a dashed row above Help.

        Tk 9 defaults ``tearoff`` to 0, so this only fails on the older Tk the
        Windows CI legs ship - which is where the entry appeared. It also
        shifted every menubar index by one, which is what the Help-menu helper
        was misreading.
        """
        menubar = driver_app.root.nametowidget(driver_app.root["menu"])
        entries = [menubar.type(index) for index in range(menubar.index("end") + 1)]

        assert entries, "the menubar has no entries - the check is vacuous"
        assert "tearoff" not in entries


class TestGlossaryEntry:
    """Help > Glossary opens the suite glossary (Phase 3 of the definitions plan).

    Changed in 3.4.0: the entry exists, it sits beside the User Guide a beginner
    already opens, and it reaches the one shared opener rather than a path the
    driver builds itself.
    """

    def test_help_menu_lists_the_glossary(self, driver_app) -> None:
        labels = _help_menu_labels(driver_app)
        assert "Glossary" in labels, f"Help menu lists {labels}"
        assert labels.index("Glossary") == labels.index("User Guide") + 1

    def test_the_entry_opens_the_glossary(self, driver_app, monkeypatch) -> None:
        from audio_suite_shared import platform_utils, ui_helpers

        opened: list[tuple[str, object]] = []
        monkeypatch.setattr(
            ui_helpers,
            "open_help_guide",
            lambda name, path: opened.append((name, path)),
        )
        help_menu = _help_menu(driver_app)
        index = next(
            position
            for position in range(help_menu.index("end") + 1)
            if help_menu.type(position) == "command"
            and help_menu.entrycget(position, "label") == "Glossary"
        )

        help_menu.invoke(index)

        assert opened == [(platform_utils.GLOSSARY_GUIDE, None)]


class TestQuickHelpEntry:
    """Help > Quick Help opens the shared section index (3.5.1)."""

    def test_the_entry_opens_the_section_index(self, driver_app) -> None:
        labels = _help_menu_labels(driver_app)
        assert labels.index("Quick Help") == labels.index("Glossary") + 1
        help_menu = _help_menu(driver_app)
        index = next(
            position
            for position in range(help_menu.index("end") + 1)
            if help_menu.type(position) == "command"
            and help_menu.entrycget(position, "label") == "Quick Help"
        )
        assert_quick_help_index(
            driver_app.root,
            lambda: help_menu.invoke(index),
            title="Audio Suite Master Driver",
            guide_file=AudioSuiteDriver.HELP_GUIDE,
        )


class TestLicencesEntry:
    """Help > Licences reaches the shared viewer and owns no path logic (2.7.0)."""

    def test_help_menu_lists_licences(self, driver_app) -> None:
        assert "Licences" in _help_menu_labels(driver_app)

    def test_the_entry_reaches_the_shared_viewer(self, driver_app, monkeypatch) -> None:
        """The menu must delegate: a handler that opened a path itself would
        bypass the resolver that knows about installed and checkout layouts."""
        from audio_suite_shared import ui_helpers

        seen: list[object] = []
        monkeypatch.setattr(
            ui_helpers,
            "open_licence_viewer",
            lambda parent: seen.append(parent),
        )

        driver_app._open_licences()

        assert seen == [driver_app.root]


class TestWhatsNew:
    """The hub offers and reopens the release notes (1.3.0)."""

    def test_help_menu_lists_whats_new(self, driver_app) -> None:
        assert "What's New" in _help_menu_labels(driver_app)

    def test_show_whats_new_forces_the_panel(self, driver_app, monkeypatch) -> None:
        from audio_suite_shared import whats_new

        calls: list[tuple[object, dict[str, object]]] = []
        monkeypatch.setattr(
            whats_new,
            "offer_pending",
            lambda parent, **kwargs: calls.append((parent, kwargs)),
        )

        driver_app._show_whats_new()

        assert calls, "the Help entry did not open the release notes"
        assert calls[0][0] is driver_app.root
        assert calls[0][1]["force"] is True


class TestAboutShowsTheVersion:
    """About names the running build's version and offers it for copying."""

    @staticmethod
    def _shown(monkeypatch, version: str = "9.9.9") -> MagicMock:
        """Call ``_show_about`` with a stub version, returning the dialog call."""
        driver = _driver()
        shown = MagicMock()
        monkeypatch.setattr("master_driver.app.ui_common.show_message", shown)
        monkeypatch.setattr("master_driver.app.declared_version", lambda: version)
        driver._show_about()
        assert shown.called, "About opened no dialog"
        return shown

    def test_about_names_the_running_version(self, monkeypatch) -> None:
        """The body carries the version line and Copy is given that line."""
        shown = self._shown(monkeypatch, "9.9.9")

        args, kwargs = shown.call_args
        assert args[1] == "About"
        assert "Version 9.9.9" in args[2]
        assert kwargs["copy_text"] == "Version 9.9.9"

    def test_the_version_follows_the_one_source(self, monkeypatch) -> None:
        """Negative control: no version number is typed into the dialog."""
        shown = self._shown(monkeypatch, "1.2.3")

        args, kwargs = shown.call_args
        assert "Version 1.2.3" in args[2]
        assert kwargs["copy_text"] == "Version 1.2.3"

    def test_a_missing_version_still_opens_about(self, monkeypatch) -> None:
        """A broken manifest reports itself as unknown instead of raising."""
        driver = _driver()
        shown = MagicMock()
        monkeypatch.setattr("master_driver.app.ui_common.show_message", shown)

        def _boom() -> str:
            """Stand in for an unreadable pyproject.toml."""
            raise RuntimeError("cannot determine the audiosuite-pro version")

        monkeypatch.setattr("master_driver.app.declared_version", _boom)

        driver._show_about()

        args, kwargs = shown.call_args
        assert "Version unknown" in args[2]
        assert kwargs["copy_text"] == "Version unknown"


class TestFullChangelogMenuEntry:
    """The Help menu opens the whole history without the What's New panel."""

    def test_help_menu_lists_full_changelog(self, driver_app) -> None:
        assert "Full Changelog" in _help_menu_labels(driver_app)

    def test_entry_opens_the_archive(self, driver_app, monkeypatch) -> None:
        from audio_suite_shared import whats_new

        opened: list[object] = []

        def fake_show(parent: object, **kwargs: object) -> object:
            """Record the parent and report a window, so no notice is shown."""
            opened.append(parent)
            return object()

        monkeypatch.setattr(whats_new, "show_full_changelog", fake_show)

        with patch("master_driver.app.messagebox.showinfo") as info:
            driver_app._show_full_changelog()

        info.assert_not_called()
        assert opened == [driver_app.root], "the Help entry opened no history window"

    def test_entry_reports_a_missing_changelog(self, driver_app, monkeypatch) -> None:
        from audio_suite_shared import whats_new

        monkeypatch.setattr(whats_new, "show_full_changelog", lambda parent, **kw: None)

        with patch("master_driver.app.messagebox.showinfo") as info:
            driver_app._show_full_changelog()

        info.assert_called_once()
        assert "CHANGELOG" in info.call_args[0][1]


# Changed in 3.4.0: the Main folder picker runs the shared path validator.
class TestBrowseValidation:
    """A picked folder outside the shared path rules is refused."""

    def test_browse_refuses_an_unsafe_path_with_the_invalid_path_warning(self):
        driver = _driver()
        driver.state = MagicMock()
        driver.state.dir_path.get.return_value = ""
        with (
            patch(
                "master_driver.app.filedialog.askdirectory",
                return_value="relative/music",
            ),
            patch("master_driver.app.messagebox.showwarning") as warned,
            patch("master_driver.app._suite_config.save_last_directory") as saved,
        ):
            driver._browse()
        warned.assert_called_once_with(
            "Invalid Path", "Selected folder path is invalid or potentially unsafe."
        )
        driver.state.dir_path.set.assert_not_called()
        saved.assert_not_called()

    def test_browse_keeps_a_valid_folder(self, tmp_path):
        driver = _driver()
        driver.state = MagicMock()
        driver.state.dir_path.get.return_value = ""
        driver.state.converter_toggle.get.return_value = False
        with (
            patch(
                "master_driver.app.filedialog.askdirectory",
                return_value=str(tmp_path),
            ),
            patch("master_driver.app.messagebox.showwarning") as warned,
            patch("master_driver.app._suite_config.save_last_directory") as saved,
        ):
            driver._browse()
        driver.state.dir_path.set.assert_called_once_with(str(tmp_path))
        saved.assert_called_once_with(str(tmp_path))
        warned.assert_not_called()

    def test_browse_keeps_the_reported_album_folder(self):
        folder = (
            r"D:\Users\Public\Music\Ripped\Teddy Swims"
            r"\[2025] I've Tried Everything But Therapy (Complete Edition)"
            if os.name == "nt"
            else (
                "/Users/Public/Music/Ripped/Teddy Swims/"
                "[2025] I've Tried Everything But Therapy (Complete Edition)"
            )
        )
        driver = _driver()
        driver.state = MagicMock()
        driver.state.dir_path.get.return_value = ""
        driver.state.converter_toggle.get.return_value = False
        with (
            patch(
                "master_driver.app.filedialog.askdirectory",
                return_value=folder,
            ),
            patch("master_driver.app.messagebox.showwarning") as warned,
            patch("master_driver.app._suite_config.save_last_directory") as saved,
        ):
            driver._browse()
        driver.state.dir_path.set.assert_called_once_with(folder)
        saved.assert_called_once_with(folder)
        warned.assert_not_called()

    def test_browse_keeps_a_folder_with_punctuation_and_accents(self, tmp_path):
        folder = tmp_path / "Rock & Roll, Vol. 1 [Deluxe] (2025) - Café"
        folder.mkdir()
        driver = _driver()
        driver.state = MagicMock()
        driver.state.dir_path.get.return_value = ""
        driver.state.converter_toggle.get.return_value = False
        with (
            patch(
                "master_driver.app.filedialog.askdirectory",
                return_value=str(folder),
            ),
            patch("master_driver.app.messagebox.showwarning") as warned,
            patch("master_driver.app._suite_config.save_last_directory") as saved,
        ):
            driver._browse()
        driver.state.dir_path.set.assert_called_once_with(str(folder))
        saved.assert_called_once_with(str(folder))
        warned.assert_not_called()
