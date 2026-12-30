"""config.py — Lyrics Manager's saved preferences.

Changed in 4.1.0: new file shape (PLAN_2026-12-26_parameter_consistency.md
W3-8).  All seven Setup-tab settings are saved in the shared
``audio_suite_config.json`` under the keys the parameter definitions name.
The window, the Master Driver card and a fresh launch read them here, so a
surface opens on the value the other surface saved.  An old nested
``card_settings`` copy is read through ``suite_config.load_shared_preference``
until a shared key is saved.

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

from collections.abc import Callable

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters

#: Shared-config keys, one per Setup-tab preference.
PROVIDER_KEY = parameters.PROVIDER_KEY
REQUEST_TIMEOUT_KEY = parameters.REQUEST_TIMEOUT_KEY
SKIP_EXISTING_KEY = parameters.SKIP_EXISTING_KEY
PLAIN_FALLBACK_KEY = parameters.PLAIN_FALLBACK_KEY
RECURSIVE_KEY = parameters.RECURSIVE_KEY
PARALLEL_KEY = parameters.PARALLEL_KEY
WORKERS_KEY = parameters.WORKERS_KEY

DEFAULT_PROVIDER = str(parameters.PROVIDER.default)
DEFAULT_REQUEST_TIMEOUT = float(parameters.TIMEOUT.default)
DEFAULT_SKIP_EXISTING = bool(parameters.SKIP_EXISTING.default)
DEFAULT_PLAIN_FALLBACK = bool(parameters.PLAIN_FALLBACK.default)
DEFAULT_RECURSIVE = bool(parameters.RECURSIVE.default)
DEFAULT_PARALLEL = bool(parameters.PARALLEL.default)


def _legacy_card_name(spec: ParameterSpec) -> str:
    """Return the old nested ``card_settings`` name for *spec*."""
    return parameters.STATE_VARIABLES[spec.key]


def _load_switch(spec: ParameterSpec) -> bool:
    """Return a saved switch value from the shared or legacy store."""
    stored = suite_config.load_shared_preference(
        spec.saved_key, None, legacy_key=_legacy_card_name(spec)
    )
    if isinstance(stored, bool):
        return stored
    return bool(spec.default)


def _save_switch(spec: ParameterSpec, value: object) -> None:
    """Persist a switch value as a real boolean."""
    suite_config.save_value(spec.saved_key, bool(value))


def _load_number(spec: ParameterSpec, normalizer: Callable[[object], str]) -> str:
    """Return a saved slider value in canonical text."""
    stored = suite_config.load_shared_preference(
        spec.saved_key,
        None,
        legacy_key=_legacy_card_name(spec),
    )
    return normalizer(stored)


def load_provider() -> str:
    """Return the saved lyric-source name, or ``"lrclib"``."""
    stored = suite_config.load_shared_preference(
        parameters.PROVIDER.saved_key,
        None,
        legacy_key=_legacy_card_name(parameters.PROVIDER),
    )
    return parameters.normalize_provider(stored)


def save_provider(value: object) -> None:
    """Persist the lyric-source name."""
    suite_config.save_value(
        parameters.PROVIDER.saved_key, parameters.normalize_provider(value)
    )


def load_request_timeout() -> str:
    """Return the saved per-request timeout as canonical seconds text.

    Returns:
        Canonical whole seconds from 1 to 60; an unusable saved value falls
        back to the default ``"10"``.
    """
    return _load_number(parameters.TIMEOUT, parameters.normalize_timeout)


def save_request_timeout(value: object) -> None:
    """Persist the per-request timeout."""
    suite_config.save_value(
        parameters.TIMEOUT.saved_key, parameters.normalize_timeout(value)
    )


def load_skip_existing() -> bool:
    """Return whether files that already carry lyrics are skipped."""
    return _load_switch(parameters.SKIP_EXISTING)


def save_skip_existing(value: object) -> None:
    """Persist the skip-existing rule."""
    _save_switch(parameters.SKIP_EXISTING, value)


def load_plain_fallback() -> bool:
    """Return whether unsynced lyrics are stored when no synced set exists."""
    return _load_switch(parameters.PLAIN_FALLBACK)


def save_plain_fallback(value: object) -> None:
    """Persist the unsynced-lyrics fallback."""
    _save_switch(parameters.PLAIN_FALLBACK, value)


def load_recursive() -> bool:
    """Return whether the scan reads sub-folders, or the shared default."""
    return _load_switch(parameters.RECURSIVE)


def save_recursive(value: object) -> None:
    """Persist the scan scope."""
    _save_switch(parameters.RECURSIVE, value)


def load_parallel() -> bool:
    """Return whether the saved run uses parallel network lookups."""
    return _load_switch(parameters.PARALLEL)


def save_parallel(value: object) -> None:
    """Persist the parallel-processing switch."""
    _save_switch(parameters.PARALLEL, value)


def load_workers() -> str:
    """Return the saved worker count as canonical text.

    Returns:
        A whole worker count from 1 to 8; an unusable saved value falls back
        to the default.
    """
    return _load_number(parameters.WORKERS, parameters.normalize_workers)


def save_workers(value: object) -> None:
    """Persist the worker count."""
    suite_config.save_value(
        parameters.WORKERS.saved_key, parameters.normalize_workers(value)
    )


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.PROVIDER.key: save_provider,
    parameters.TIMEOUT.key: save_request_timeout,
    parameters.SKIP_EXISTING.key: save_skip_existing,
    parameters.PLAIN_FALLBACK.key: save_plain_fallback,
    parameters.PARALLEL.key: save_parallel,
    parameters.WORKERS.key: save_workers,
}
