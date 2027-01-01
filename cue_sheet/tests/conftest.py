"""conftest.py for CUE Sheet Generator tests.

Changed in 4.1.0: W4-11 makes the window, card and CLI read and save the shared
CUE Sheet Generator settings, so every test in this package stays off the
developer's config.
"""

import pytest


@pytest.fixture(autouse=True)
def isolated_preferences(tmp_path, monkeypatch):
    """Point the shared preference store at a scratch file."""
    from audio_suite_shared import suite_config

    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()
