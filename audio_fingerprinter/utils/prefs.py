"""prefs.py — Audio Fingerprinter's saved release-region preference.

The Setup tab remembers the preferred release country (``mbid_region``) used to
break a tie between otherwise identical releases when writing MBIDs.
``audiosuite fingerprint`` reads the same value here, so omitting
``--mbid-region`` means the region the window last used.

Changed in 3.1.0: new file. The release region (``mbid_region``) resolves here for the
Setup tab and for ``audiosuite fingerprint``, so one key has one reader.
"""

from __future__ import annotations

from audio_suite_shared import suite_config

#: Shared-config key holding the two-letter ISO 3166-1 region, upper case.
_MBID_REGION_KEY = "mbid_region"


def load_mbid_region() -> str:
    """Return the saved region code, upper-cased, or an empty string."""
    stored = suite_config.load_value(_MBID_REGION_KEY, "")
    if isinstance(stored, str):
        return stored.strip().upper()
    return ""


def save_mbid_region(region: str) -> None:
    """Persist the region code a run resolved, or ``""`` to forget it.

    Args:
        region: A two-letter ISO 3166-1 code, already normalised by the
            caller, or an empty string.
    """
    suite_config.save_value(_MBID_REGION_KEY, region)
