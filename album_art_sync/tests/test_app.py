"""Tests for the real Album Art Sync window and its shared preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W3-4).
These tests build the actual Tk window against an isolated shared config and
lock the saved-value seeding, folder-only launches, explicit run-only CLI
overrides, the deferred auto-start and user edits after launch.
"""

from __future__ import annotations

import json
import sys
import time
import tkinter as tk
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

import audio_suite_shared.suite_config as suite_config
from album_art_sync import app as album_art_app
from album_art_sync.app import AudioSuiteV6
from audio_suite_shared import suite_app
from tests.tk_cleanup import destroy_tk_tree


@pytest.fixture()
def app_root(root: tk.Tk) -> Iterator[tk.Toplevel]:
    """Give each test its own withdrawn Toplevel under the shared root."""
    top = tk.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


@pytest.fixture(autouse=True)
def isolated_preferences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Keep every test away from the developer's shared and Fanart configs."""
    from album_art_sync.config import settings

    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    isolated = tmp_path / "album_art_config"
    isolated.mkdir()
    monkeypatch.setattr(settings, "CONFIG_DIR", isolated, raising=False)
    monkeypatch.setattr(settings, "legacy_config_paths", lambda: [], raising=False)
    monkeypatch.setattr(
        album_art_app, "LEGACY_PRESETS_PATH", tmp_path / "missing_presets.json"
    )
    yield config_file
    suite_config._invalidate_cache()


class TestSharedPreferencesAndCliWiring:
    """Changed in 4.1.0: W3-4 shares all five settings and keeps overrides run-only."""

    @staticmethod
    def _snapshot(cfg_path: Path) -> dict[str, Any]:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        data.pop("last_directory", None)
        data.pop("album_art_sync_window", None)
        return data

    @staticmethod
    def _save_all(
        recursive: bool = True,
        embed: str = "1200",
        min_dim: str = "800",
        threshold: str = "0.90",
        purge: bool = False,
    ) -> None:
        from album_art_sync.utils import config as album_art_config

        album_art_config.save_recursive(recursive)
        album_art_config.save_embed_size(embed)
        album_art_config.save_min_dimension(min_dim)
        album_art_config.save_match_threshold(threshold)
        album_art_config.save_purge(purge)

    @staticmethod
    def _pinned_app(app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch) -> Any:
        monkeypatch.setattr(
            album_art_app.suite_config, "load_last_directory", lambda: ""
        )
        monkeypatch.setattr(sys, "argv", ["album_art_sync"])
        return AudioSuiteV6(app_root)

    def test_window_opens_on_saved_preferences(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        self._save_all()
        before = self._snapshot(isolated_preferences)

        app = self._pinned_app(app_root, monkeypatch)

        assert app.recursive.get() is True
        assert app.size_var.get() == "1200"
        assert app.min_dim_var.get() == "800"
        assert app.match_threshold_var.get() == "0.90"
        assert app.purge_var.get() is False
        assert self._snapshot(isolated_preferences) == before

    def test_folder_only_launch_keeps_saved_preferences_with_real_handler(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        self._save_all()
        before = self._snapshot(isolated_preferences)
        monkeypatch.setattr(
            album_art_app.suite_config, "load_last_directory", lambda: ""
        )
        monkeypatch.setattr(sys, "argv", ["album_art_sync", str(tmp_path)])

        app = AudioSuiteV6(app_root)
        app_root.update()

        assert app.folder_path.get() == str(tmp_path)
        assert app.recursive.get() is True
        assert app.size_var.get() == "1200"
        assert app.min_dim_var.get() == "800"
        assert app.match_threshold_var.get() == "0.90"
        assert app.purge_var.get() is False
        assert self._snapshot(isolated_preferences) == before

    def test_an_embed_only_override_keeps_the_other_saved_settings(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        self._save_all()
        before = self._snapshot(isolated_preferences)
        monkeypatch.setattr(
            album_art_app.suite_config, "load_last_directory", lambda: ""
        )
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "album_art_sync",
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--embed-size",
                "1000",
            ],
        )

        app = AudioSuiteV6(app_root)
        app_root.update()

        assert app.size_var.get() == "1000"
        assert app.recursive.get() is True
        assert app.min_dim_var.get() == "800"
        assert app.match_threshold_var.get() == "0.90"
        assert app.purge_var.get() is False
        assert self._snapshot(isolated_preferences) == before

    def test_cli_flags_override_run_without_saving_and_user_edits_persist(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        from album_art_sync.utils import config as album_art_config

        self._save_all(
            recursive=False,
            embed="800",
            min_dim="500",
            threshold="0.85",
            purge=True,
        )
        before = self._snapshot(isolated_preferences)
        monkeypatch.setattr(
            album_art_app.suite_config, "load_last_directory", lambda: ""
        )
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "album_art_sync",
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--embed-size",
                "1000",
                "--min-dimension",
                "800",
                "--match-threshold",
                "0.90",
                "--no-purge",
                "--recursive",
            ],
        )

        app = AudioSuiteV6(app_root)

        assert app.size_var.get() == "1000"
        assert app.min_dim_var.get() == "800"
        assert app.match_threshold_var.get() == "0.90"
        assert app.purge_var.get() is False
        assert app.recursive.get() is True

        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:
            app_root.update()
            time.sleep(0.01)

        assert self._snapshot(isolated_preferences) == before

        app.size_var.set("600")
        app.min_dim_var.set("300")
        app.match_threshold_var.set("0.70")
        app.purge_var.set(True)
        app.recursive.set(False)
        app_root.update()

        assert album_art_config.load_embed_size() == "600"
        assert album_art_config.load_min_dimension() == "300"
        assert album_art_config.load_match_threshold() == "0.70"
        assert album_art_config.load_purge() is True
        assert album_art_config.load_recursive() is False

    def test_boundary_cli_values_are_kept_for_the_run_without_saving(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        self._save_all(
            recursive=False,
            embed="800",
            min_dim="500",
            threshold="0.85",
            purge=True,
        )
        before = self._snapshot(isolated_preferences)
        monkeypatch.setattr(
            album_art_app.suite_config, "load_last_directory", lambda: ""
        )
        monkeypatch.setattr(
            suite_app.SuiteApp, "claim_folder_run", MagicMock(return_value=True)
        )
        fake_start = MagicMock()
        monkeypatch.setattr(suite_app.SuiteApp, "_start_worker", fake_start)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "album_art_sync",
                str(tmp_path),
                "--dry",
                "--no-start",
                "--no-end",
                "--min-dimension",
                "2000",
                "--match-threshold",
                "0.01",
            ],
        )

        app = AudioSuiteV6(app_root)
        assert app.min_dim_var.get() == "2000"
        assert app.match_threshold_var.get() == "0.01"

        app.start_thread()

        assert fake_start.call_count == 1
        assert app._run_min_dim == 2000
        assert app._run_match_threshold == 0.01
        assert self._snapshot(isolated_preferences) == before

    def test_deferred_auto_start_keeps_explicit_cli_values_without_saving(
        self,
        isolated_preferences: Path,
        app_root: tk.Toplevel,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        self._save_all(
            recursive=False,
            embed="800",
            min_dim="500",
            threshold="0.85",
            purge=True,
        )
        before = self._snapshot(isolated_preferences)
        monkeypatch.setattr(
            album_art_app.suite_config, "load_last_directory", lambda: ""
        )
        monkeypatch.setattr(
            suite_app.SuiteApp, "claim_folder_run", MagicMock(return_value=True)
        )
        fake_start = MagicMock()
        monkeypatch.setattr(suite_app.SuiteApp, "_start_worker", fake_start)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "album_art_sync",
                str(tmp_path),
                "--dry",
                "--start",
                "--no-end",
                "--embed-size",
                "1200",
                "--min-dimension",
                "750",
                "--match-threshold",
                "0.88",
                "--no-purge",
                "--recursive",
                "--clear-logs",
                "--parallel-run",
            ],
        )

        app = AudioSuiteV6(app_root)
        deadline = time.monotonic() + 1.9
        while time.monotonic() < deadline and fake_start.call_count == 0:
            app_root.update()
            time.sleep(0.01)
        app_root.update()

        assert fake_start.call_count == 1
        assert app.min_dim_var.get() == "750"
        assert app.match_threshold_var.get() == "0.88"
        assert app._run_embed_size == 1200
        assert app._run_min_dim == 750
        assert app._run_match_threshold == 0.88
        assert app._run_purge is False
        assert app._run_recursive is True
        assert self._snapshot(isolated_preferences) == before
