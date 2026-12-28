"""prefs.py — Audio Fingerprinter's saved preferences.

Changed in 3.1.0: new file. The release region (``mbid_region``) resolves here for the
Setup tab and for ``audiosuite fingerprint``, so one key has one reader.

Changed in 4.1.0: the Master Driver card reads and writes the same two shared
preferences as the window: the release region (``mbid_region``, with the old
nested ``fingerprinter_mbid_region`` card copy as its fallback) and the scan
scope (``fingerprinter_recursive``, with the old window key
``fingerprint_recursive`` as its fallback), so both surfaces open on one saved
value (PLAN_2026-12-26_parameter_consistency.md D3, W2-6).
"""

from __future__ import annotations

from audio_suite_shared import suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

#: Shared-config key holding the two-letter ISO 3166-1 region, upper case.
_MBID_REGION_KEY = "mbid_region"

#: Shared-config key holding whether discovery reads sub-folders.
_RECURSIVE_KEY = "fingerprinter_recursive"

#: Older window-only key that held the scan scope before the shared move.
_LEGACY_RECURSIVE_KEY = "fingerprint_recursive"

#: Older nested card_settings name of the shared region preference.
_LEGACY_REGION_CARD_KEY = "fingerprinter_mbid_region"


def normalize_mbid_region(region: object) -> str:
    """Return a two-letter region code in upper case, or ``""``.

    Args:
        region: The value a surface held or a caller supplied.

    Returns:
        The canonical upper-case code when *region* is two ASCII letters,
        otherwise an empty string.
    """
    if not isinstance(region, str):
        return ""
    text = region.strip()
    if len(text) != 2 or not text.isascii() or not text.isalpha():
        return ""
    return text.upper()


def load_mbid_region() -> str:
    """Return the saved region code, upper-cased, or an empty string.

    Returns:
        The shared value, an old nested card copy, or ``""``.
    """
    stored = suite_config.load_shared_preference(
        _MBID_REGION_KEY, "", legacy_key=_LEGACY_REGION_CARD_KEY
    )
    return normalize_mbid_region(stored)


def save_mbid_region(region: str) -> None:
    """Persist the region code a run resolved, or ``""`` to forget it.

    Args:
        region: A two-letter ISO 3166-1 code; an unusable value is stored as
            ``""`` so a stale preference cannot bias release selection.
    """
    suite_config.save_value(_MBID_REGION_KEY, normalize_mbid_region(region))


def load_recursive() -> bool:
    """Return whether the saved scan reads sub-folders.

    Returns:
        The shared value, an old nested card copy, the old window key, or
        ``DEFAULT_RECURSIVE_SCAN``.
    """
    stored = suite_config.load_shared_preference(_RECURSIVE_KEY, None)
    if isinstance(stored, bool):
        return stored
    legacy = suite_config.load_value(_LEGACY_RECURSIVE_KEY, None)
    if isinstance(legacy, bool):
        return legacy
    return bool(DEFAULT_RECURSIVE_SCAN)


def save_recursive(recursive: bool) -> None:
    """Persist the sub-folder scope.

    Args:
        recursive: Whether discovery also reads the folder's sub-folders.
    """
    suite_config.save_value(_RECURSIVE_KEY, bool(recursive))
