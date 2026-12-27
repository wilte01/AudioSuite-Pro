"""config.py — Album Art Normalizer's saved preferences.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-4).
The embedded-image resolution and the scan scope are saved in the shared
``audio_suite_config.json`` under the keys the parameter definitions name.  The
window, the Master Driver card and a fresh launch read them here, so a surface
opens on the value the other surface saved.

An old nested ``card_settings`` copy is read through
``suite_config.load_shared_preference`` until a shared key is saved.
"""

from __future__ import annotations

from audio_suite_shared import suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

from ..core import parameters


def load_recursive() -> bool:
    """Return whether the saved scan reads sub-folders.

    Returns:
        The saved boolean, or ``DEFAULT_RECURSIVE_SCAN`` when unusable.
    """
    stored = suite_config.load_shared_preference(
        parameters.RECURSIVE_KEY, DEFAULT_RECURSIVE_SCAN
    )
    if isinstance(stored, bool):
        return stored
    return DEFAULT_RECURSIVE_SCAN


def save_recursive(recursive: bool) -> None:
    """Persist the scan scope.

    Args:
        recursive: Whether discovery also reads the folder's sub-folders.
    """
    suite_config.save_value(parameters.RECURSIVE_KEY, bool(recursive))


def load_size() -> str:
    """Return the saved embedded-image pixel size as text.

    Returns:
        One of ``parameters.RESOLUTION_STOPS``, or ``"800"`` when missing or
        unusable.  A saved display label (``"800×800"``) is read as its stop.
    """
    stored = suite_config.load_shared_preference(
        parameters.RESOLUTION_KEY, parameters.RESOLUTION_DEFAULT
    )
    if isinstance(stored, bool) or stored is None:
        return parameters.RESOLUTION_DEFAULT
    stop = parameters.resolution_stored(str(stored).strip())
    return stop if stop is not None else parameters.RESOLUTION_DEFAULT


def save_size(size: str | int) -> None:
    """Persist the embedded-image pixel size.

    Args:
        size: The chosen stop (``"800"``, ``800`` or ``"800×800"``); an
            unusable value falls back to the default stop.
    """
    stop = parameters.resolution_stored(str(size).strip())
    suite_config.save_value(
        parameters.RESOLUTION_KEY,
        stop if stop is not None else parameters.RESOLUTION_DEFAULT,
    )
