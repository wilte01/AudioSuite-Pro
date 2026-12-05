"""config.py — Lyrics Manager's saved preferences.

The Setup tab persists the lyric source, its timeout and the two write rules
in the shared ``audio_suite_config.json``.  The window and ``audiosuite lyrics``
both resolve them here, so omitting a flag means "what the window last used"
rather than a second, independently-written default.

Changed in 3.2.0: the scan scope joins the saved preferences (REC-2), so a
restart keeps it and an omitted command flag means the window's choice.

Changed in 3.1.0: new file. The four Setup-tab keys resolve here for the window and
``audiosuite lyrics``, each with a typed fallback, so a hand-edited config degrades to
the default instead of stopping a run.
"""

from __future__ import annotations

from audio_suite_shared import suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

#: Shared-config keys, one per Setup-tab preference.
PROVIDER_KEY = "lyrics_provider"
REQUEST_TIMEOUT_KEY = "lyrics_request_timeout"
SKIP_EXISTING_KEY = "lyrics_skip_existing"
PLAIN_FALLBACK_KEY = "lyrics_plain_fallback"
RECURSIVE_KEY = "lyrics_recursive"

DEFAULT_PROVIDER = "lrclib"
DEFAULT_REQUEST_TIMEOUT = 10.0
DEFAULT_SKIP_EXISTING = True
DEFAULT_PLAIN_FALLBACK = True


def load_provider() -> str:
    """Return the saved lyric-source name, or ``DEFAULT_PROVIDER``."""
    stored = suite_config.load_value(PROVIDER_KEY, DEFAULT_PROVIDER)
    if isinstance(stored, str) and stored.strip():
        return stored.strip()
    return DEFAULT_PROVIDER


def load_request_timeout() -> float:
    """Return the saved per-request timeout in seconds.

    A stored value that is not a number (a hand-edited config) degrades to
    ``DEFAULT_REQUEST_TIMEOUT`` rather than raising: a preference must never
    stop a run.
    """
    stored = suite_config.load_value(REQUEST_TIMEOUT_KEY, DEFAULT_REQUEST_TIMEOUT)
    if isinstance(stored, bool) or not isinstance(stored, (int, float)):
        return DEFAULT_REQUEST_TIMEOUT
    return float(stored)


def load_skip_existing() -> bool:
    """Return whether files that already carry lyrics are skipped."""
    stored = suite_config.load_value(SKIP_EXISTING_KEY, DEFAULT_SKIP_EXISTING)
    return stored if isinstance(stored, bool) else DEFAULT_SKIP_EXISTING


def load_plain_fallback() -> bool:
    """Return whether unsynced lyrics are stored when no synced set exists."""
    stored = suite_config.load_value(PLAIN_FALLBACK_KEY, DEFAULT_PLAIN_FALLBACK)
    return stored if isinstance(stored, bool) else DEFAULT_PLAIN_FALLBACK


def load_recursive() -> bool:
    """Return whether the scan reads sub-folders, or the shared default."""
    stored = suite_config.load_value(RECURSIVE_KEY, DEFAULT_RECURSIVE_SCAN)
    return stored if isinstance(stored, bool) else DEFAULT_RECURSIVE_SCAN
