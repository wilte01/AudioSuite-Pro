"""conftest.py for library_stats tests.

The shared hidden Tk root and the `root`/`tk_root` fixtures live in the
repo-root conftest.py.
"""

import pytest

from audio_suite_shared.plugin_system import PLUGIN_DIR_ENV, reset_plugins_for_tests


@pytest.fixture(autouse=True)
def _isolated_plugin_root(tmp_path, monkeypatch):
    """Point plugin discovery at an empty tree for this suite.

    Changed in 2.1.0: this package now hosts a plugin extension point, so its
    unit tests must not depend on which plugins a checkout has enabled (the
    bundled example among them).  A test that wants a contribution installs one
    itself; everything else sees no plugins at all.
    """
    monkeypatch.setenv(PLUGIN_DIR_ENV, str(tmp_path / "no-plugins"))
    reset_plugins_for_tests()
    yield
    reset_plugins_for_tests()


@pytest.fixture(autouse=True)
def isolated_preferences(tmp_path, monkeypatch):
    """Point the shared preference store at a scratch file.

    Changed in 4.1.0: W4-9 makes the window, card and CLI read and save the
    shared Library Statistics settings, so every test in this package must
    stay off the developer's config.
    """
    from audio_suite_shared import suite_config

    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


@pytest.fixture(autouse=True)
def isolated_cli_cache(tmp_path, monkeypatch):
    """Keep any CLI-created cache inside the test's temp directory."""
    from library_stats import cli as cli_module
    from library_stats.library_cache import LibraryCache

    created = []

    def _factory(cache_path=None):
        cache = LibraryCache(
            cache_path or tmp_path / f"cli_library_cache_{len(created)}.db"
        )
        created.append(cache)
        return cache

    monkeypatch.setattr(cli_module, "LibraryCache", _factory)
    yield
    for cache in created:
        cache.close()
