"""config.py — Tempo Analyzer's saved preferences.

Changed in 4.1.0: W3-9 moves the naming scheme and scan scope to one shared
store in ``audio_suite_config.json`` under the keys the parameter definitions
name.  The window, the Master Driver card and a fresh launch read them here, so
a surface opens on the value the other surface saved.  An old nested
``card_settings`` copy is read through ``suite_config.load_shared_preference``
until a shared key is saved.

Now delegates to ``audio_suite_shared.suite_config`` so that the
preference is stored in the shared ``audio_suite_config.json`` at
the suite root, alongside all other tool preferences.

Changed in 2.4.3: C-I7 dropped the accepted-but-ignored ``config_path``
parameter, so a caller can no longer pass a path that quietly does nothing.

Changed in 2.7.0: the blind-``except`` boundary is named for the BLE001 triage
(WP-7 of ``PLAN_2026-11-03_2.4.1_stop_the_drift.md``, section 10).

"""

from __future__ import annotations

import logging
from collections.abc import Callable

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters

logger = logging.getLogger(__name__)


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
    try:
        suite_config.save_value(spec.saved_key, bool(value))
    except Exception as exc:  # noqa: BLE001 - a failed preference write is harmless
        logger.warning("Could not save %s config: %s", spec.key, exc, exc_info=True)


def load_recursive() -> bool:
    """Return whether the saved scan reads sub-folders.

    Returns:
        The saved boolean, or ``DEFAULT_RECURSIVE_SCAN`` when unusable.
    """
    return _load_switch(parameters.RECURSIVE)


def save_recursive(value: object) -> None:
    """Persist the scan scope.

    Args:
        value: Whether discovery also reads the folder's sub-folders.
    """
    _save_switch(parameters.RECURSIVE, value)


def load_scheme() -> str:
    """Return the saved tempo naming scheme, or the default ``"Italian"``.

    Returns:
        A scheme name from ``TEMPO_SCHEMES``; a missing or unusable saved
        value falls back to the default.  Never raises.
    """
    stored = suite_config.load_shared_preference(
        parameters.SCHEME.saved_key,
        None,
        legacy_key=_legacy_card_name(parameters.SCHEME),
    )
    return parameters.normalize_scheme(stored)


def save_scheme(scheme_name: object) -> None:
    """Persist the tempo naming scheme.

    Args:
        scheme_name: Scheme name from a combobox, a preset or a saved file.
            An unknown value is normalised to the default.
    """
    try:
        suite_config.save_value(
            parameters.SCHEME.saved_key, parameters.normalize_scheme(scheme_name)
        )
    except Exception as exc:  # noqa: BLE001 - a failed preference write is harmless
        logger.warning("Could not save scheme config: %s", exc, exc_info=True)


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RECURSIVE.key: save_recursive,
    parameters.SCHEME.key: save_scheme,
}
