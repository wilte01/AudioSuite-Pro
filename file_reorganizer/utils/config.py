"""
config.py — File Reorganizer preference persistence.

Delegates to ``audio_suite_shared.suite_config`` so that settings are stored
in the shared ``audio_suite_config.json`` at the suite root, alongside all
other tool preferences (project convention — see AGENTS.md).

Also performs a one-time migration of the deprecated tool-local
``reorganizer_config.json`` into the shared config.

Changed in 2.5.0: that legacy file resolves through
``suite_paths.suite_path``, so a packaged build still finds it inside
``file_reorganizer/`` (D-44).

Changed in 4.1.0: each setting loads and saves through the shared store key
with its old nested ``card_settings`` name as the read fallback, so the window
and the card read and write the same four values (PLAN_2026-12-26 W2-2).

``config_path`` parameters are accepted for interface compatibility with the
tempo/mood config-wrapper convention and are otherwise unused.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from audio_suite_shared import suite_config
from audio_suite_shared.suite_paths import suite_path
from file_reorganizer.core import parameters
from file_reorganizer.core.defaults import DEFAULT_SPECIFIC, DEFAULT_VARIOUS

logger = logging.getLogger(__name__)

_KEY_DEST_DIR = parameters.DESTINATION_DIR.saved_key
_KEY_ACTION = parameters.ACTION.saved_key
_KEY_SPECIFIC = parameters.SPECIFIC_PATTERN.saved_key
_KEY_VARIOUS = parameters.VARIOUS_PATTERN.saved_key

_LEGACY_CONFIG_NAME = "reorganizer_config.json"

_LEGACY_MAPPING: dict[str, str] = {
    parameters.DESTINATION_DIR.key: _KEY_DEST_DIR,
    parameters.ACTION.key: _KEY_ACTION,
    parameters.SPECIFIC_PATTERN.key: _KEY_SPECIFIC,
    parameters.VARIOUS_PATTERN.key: _KEY_VARIOUS,
}

_ACTION_DEFAULT = "copy"


def _legacy_config_path(legacy_path: str = "") -> Path:
    """Return the legacy config path, honouring an explicit override."""
    if legacy_path:
        return Path(legacy_path)
    return suite_path("file_reorganizer", _LEGACY_CONFIG_NAME)


def _legacy_card_key(shared_key: str) -> str:
    """Return the old nested card_settings name for a shared key."""
    return parameters.LEGACY_CARD_KEYS.get(shared_key, shared_key)


def migrate_legacy(legacy_path: str = "") -> None:
    """One-time migration of the tool-local config into the shared config.

    Reads the deprecated ``reorganizer_config.json`` (if present) and copies
    each value into the shared config, but only for keys that are not already
    stored there — a fresh shared value always wins over a stale legacy file.
    The legacy file is deleted after a successful read.

    Args:
        legacy_path: Override for tests; defaults to the historical location.

    Returns:
        None. Read/write failures are logged and never raise.
    """
    path = _legacy_config_path(legacy_path)
    if not path.exists():
        return
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("Could not read legacy config %s: %s", path, exc, exc_info=True)
        return
    if not isinstance(data, dict):
        logger.warning("Legacy config %s does not contain a JSON object", path)
        return
    for legacy_key, shared_key in _LEGACY_MAPPING.items():
        if legacy_key not in data:
            continue
        if suite_config.load_shared_preference(shared_key) is not None:
            continue
        suite_config.save_value(shared_key, data[legacy_key])
    try:
        path.unlink()
    except OSError as exc:
        logger.warning(
            "Could not delete legacy config %s: %s", path, exc, exc_info=True
        )


def _load_text(shared_key: str, default: str) -> str:
    """Read one shared string preference, falling back to its old card value."""
    value = suite_config.load_shared_preference(
        shared_key, default, legacy_key=_legacy_card_key(shared_key)
    )
    return value if isinstance(value, str) else default


def _load_action() -> str:
    """Read the saved action id, falling back to the default."""
    value = suite_config.load_shared_preference(
        _KEY_ACTION, _ACTION_DEFAULT, legacy_key=_legacy_card_key(_KEY_ACTION)
    )
    if isinstance(value, str) and value in parameters.ACTION.stored_values():
        return value
    return _ACTION_DEFAULT


def load_dest_dir() -> str:
    """Return the saved destination directory, or ``""``."""
    migrate_legacy()
    return _load_text(_KEY_DEST_DIR, "")


def load_action() -> str:
    """Return the saved action id (``copy`` or ``move``), default ``copy``."""
    migrate_legacy()
    return _load_action()


def load_specific_pattern() -> str:
    """Return the saved Specific Artists pattern template."""
    migrate_legacy()
    return _load_text(_KEY_SPECIFIC, DEFAULT_SPECIFIC)


def load_various_pattern() -> str:
    """Return the saved Various Artists pattern template."""
    migrate_legacy()
    return _load_text(_KEY_VARIOUS, DEFAULT_VARIOUS)


def save_dest_dir(dest_dir: str) -> None:
    """Persist the destination directory to the shared suite config."""
    suite_config.save_value(_KEY_DEST_DIR, dest_dir)


def save_action(action: str) -> None:
    """Persist the action id (``copy`` or ``move``)."""
    suite_config.save_value(_KEY_ACTION, action)


def save_specific_pattern(pattern: str) -> None:
    """Persist the Specific Artists pattern template."""
    suite_config.save_value(_KEY_SPECIFIC, pattern)


def save_various_pattern(pattern: str) -> None:
    """Persist the Various Artists pattern template."""
    suite_config.save_value(_KEY_VARIOUS, pattern)


def load_settings(config_path: str = "") -> dict[str, str]:
    """Load all persisted settings from the shared suite config.

    Values from a legacy tool-local config (if present) are migrated first.

    Args:
        config_path: Ignored; retained for interface compatibility.

    Returns:
        A dict with ``dest_dir``, ``action``, ``specific_pattern`` and
        ``various_pattern``.  Missing or non-string values fall back to the
        module defaults (action ``"copy"``, templates from the defaults).
    """
    migrate_legacy(config_path)
    return {
        "dest_dir": _load_text(_KEY_DEST_DIR, ""),
        "action": _load_action(),
        "specific_pattern": _load_text(_KEY_SPECIFIC, DEFAULT_SPECIFIC),
        "various_pattern": _load_text(_KEY_VARIOUS, DEFAULT_VARIOUS),
    }


def save_settings(
    config_path: str = "",
    *,
    dest_dir: str = "",
    action: str = _ACTION_DEFAULT,
    specific_pattern: str = DEFAULT_SPECIFIC,
    various_pattern: str = DEFAULT_VARIOUS,
) -> None:
    """Persist all File Reorganizer settings to the shared suite config.

    Args:
        config_path: Ignored; retained for interface compatibility.
        dest_dir: Destination directory path.
        action: ``"copy"`` or ``"move"``.
        specific_pattern: Specific-artist pattern template.
        various_pattern: Various-artist pattern template.

    Returns:
        None.
    """
    save_dest_dir(dest_dir)
    save_action(action)
    save_specific_pattern(specific_pattern)
    save_various_pattern(various_pattern)
