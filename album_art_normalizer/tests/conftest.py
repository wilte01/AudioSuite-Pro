"""conftest.py for album_art_normalizer tests.

The shared hidden Tk root and the `root`/`tk_root` fixtures live in the
repo-root conftest.py.

Changed in 4.1.0: every test in this package points ``suite_config`` at a
scratch file (its lock beside it), so the saved resolution and scope the
window and card now share never touch the developer's real configuration
(W2-4).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def scratch_suite_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Point the shared config at a scratch file and return its path."""
    import audio_suite_shared.suite_config as suite_config

    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()
