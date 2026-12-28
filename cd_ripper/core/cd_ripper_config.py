"""
cd_ripper/core/cd_ripper_config.py
Persists CD Ripper user preferences in the shared ``audio_suite_config.json``.

Changed in 2.5.0: the log file and the legacy prefs file resolve through
``suite_paths.suite_path``, so a packaged build finds both (D-44).

Changed in 4.1.0: every saved CD Ripper setting is read and written through
the shared ``cd_ripper_*`` keys the parameter definitions name, with the old
nested ``card_settings`` copy as a read fallback, so the window and the card
open on one saved value (PLAN_2026-12-26_parameter_consistency.md W2-3).
Changed in 4.1.0: the read-attempts normalizer is public so both surfaces
commit the same canonical integer text to their variables (audit).
"""

import json
import logging
from pathlib import Path
from typing import Any

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec
from audio_suite_shared.suite_paths import suite_path

from . import parameters
from .metadata_resolver import CD_RIPPER_FORMATS, READ_MODES, VERIFY_MODES

logger = logging.getLogger(__name__)

# Shared-config key holding the last-used output directory.
_KEY_OUTPUT_DIR = parameters.OUTPUT_DIR.saved_key
_KEY_QUALITY = parameters.QUALITY_KEY

_LEGACY_CONFIG_NAME = "cd_ripper_prefs.json"

# Plain-text log file in the cd_ripper package folder, distinct from
# audio_suite_shared's centralized RotatingFileHandler logging -- this one
# specifically captures log_cb output from rip/diagnostic runs so it's easy
# to find without digging through the suite-wide log.
_LOG_PATH = str(suite_path("cd_ripper", "cd_ripper.log"))


def get_log_path() -> str:
    """Return the path to the CD Ripper's plain-text log_cb output file."""
    return _LOG_PATH


def _legacy_config_path(legacy_path: str = "") -> Path:
    """Return the legacy config path, honouring an explicit override."""
    if legacy_path:
        return Path(legacy_path)
    return suite_path("cd_ripper", _LEGACY_CONFIG_NAME)


def migrate_legacy(legacy_path: str = "") -> None:
    """One-time migration of the tool-local config into the shared config.

    Reads the deprecated ``cd_ripper_prefs.json`` (if present) and copies
    the saved ``output_dir`` into the shared config, but only when the
    shared key is not already stored there -- a fresh shared value always
    wins over a stale legacy file.  The legacy file is deleted after a
    successful read.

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
    if isinstance(data.get("output_dir"), str) and data["output_dir"]:
        if suite_config.load_value(_KEY_OUTPUT_DIR) is None:
            suite_config.save_value(_KEY_OUTPUT_DIR, data["output_dir"])
    try:
        path.unlink()
    except OSError as exc:
        logger.warning(
            "Could not delete legacy config %s: %s", path, exc, exc_info=True
        )


def _load_text(spec: ParameterSpec, *, allowed: tuple[str, ...] = ()) -> str:
    """Return a saved string preference in *allowed*, or the spec default."""
    default = str(spec.default)
    value = suite_config.load_shared_preference(spec.saved_key, default)
    if isinstance(value, str) and (not allowed or value in allowed):
        return value
    return default


def _load_bool(spec: ParameterSpec) -> bool:
    """Return a saved switch preference, or the spec default."""
    value = suite_config.load_shared_preference(spec.saved_key, spec.default)
    if isinstance(value, bool):
        return value
    return bool(spec.default)


def load() -> dict[str, Any]:
    """Return saved prefs, or {} if none exist yet."""
    migrate_legacy()
    output_dir = get_output_dir()
    if output_dir:
        return {"output_dir": output_dir}
    return {}


def save(prefs: dict[str, Any]) -> None:
    """Persist pref keys into the shared config, preserving other keys."""
    migrate_legacy()
    for key, value in prefs.items():
        if key == "output_dir" and isinstance(value, str):
            suite_config.save_value(_KEY_OUTPUT_DIR, value)


def get_output_dir() -> str:
    """Return the saved output directory, or ``""``."""
    migrate_legacy()
    output_dir = suite_config.load_shared_preference(_KEY_OUTPUT_DIR, "")
    return output_dir if isinstance(output_dir, str) else ""


def set_output_dir(path: str) -> None:
    """Persist the output directory in the shared suite config."""
    save({"output_dir": path})


def load_format() -> str:
    """Return the saved output format id (``flac``, ``mp3``, ...)."""
    return _load_text(parameters.OUTPUT_FORMAT, allowed=CD_RIPPER_FORMATS)


def save_format(fmt: str) -> None:
    """Persist the output format id (``flac``, ``mp3``, ...)."""
    suite_config.save_value(parameters.OUTPUT_FORMAT.saved_key, fmt)


def load_quality() -> str:
    """Return the saved quality label, or ``""`` when none is stored."""
    value = suite_config.load_shared_preference(_KEY_QUALITY, "")
    return value if isinstance(value, str) else ""


def save_quality(quality: str) -> None:
    """Persist the format's chosen quality label."""
    suite_config.save_value(_KEY_QUALITY, quality)


def load_verify() -> str:
    """Return the saved verification mode id."""
    return _load_text(parameters.VERIFY, allowed=VERIFY_MODES)


def save_verify(mode: str) -> None:
    """Persist the verification mode id (``twice``, ``accuraterip``, ``off``)."""
    suite_config.save_value(parameters.VERIFY.saved_key, mode)


def load_read_mode() -> str:
    """Return the saved low-level read mode id."""
    return _load_text(parameters.READ_MODE, allowed=READ_MODES)


def save_read_mode(mode: str) -> None:
    """Persist the read mode id (``burst``, ``secure``, ``paranoid``)."""
    suite_config.save_value(parameters.READ_MODE.saved_key, mode)


def normalize_read_attempts(value: object) -> str:
    """Return a valid paranoid attempt count as text, else the default 4."""
    default = str(parameters.READ_ATTEMPTS.default)
    if isinstance(value, str):
        text = value.strip()
        if text.isdigit() and int(text) >= 3:
            return str(int(text))
    return default


def load_read_attempts() -> str:
    """Return the saved paranoid read-attempt count, minimum 3, default 4."""
    stored = suite_config.load_shared_preference(
        parameters.READ_ATTEMPTS.saved_key, str(parameters.READ_ATTEMPTS.default)
    )
    return normalize_read_attempts(stored)


def save_read_attempts(attempts: str) -> None:
    """Persist the count, storing the default when it is below 3."""
    suite_config.save_value(
        parameters.READ_ATTEMPTS.saved_key, normalize_read_attempts(attempts)
    )


def load_test_and_copy() -> bool:
    """Return whether the saved run verifies every track first."""
    return _load_bool(parameters.TEST_AND_COPY)


def save_test_and_copy(enabled: bool) -> None:
    """Persist whether the run verifies every track first."""
    suite_config.save_value(parameters.TEST_AND_COPY.saved_key, bool(enabled))


def load_tracks() -> str:
    """Return the saved comma-separated track filter, or ``""``."""
    value = suite_config.load_shared_preference(parameters.TRACKS.saved_key, "")
    return value if isinstance(value, str) else ""


def save_tracks(tracks: str) -> None:
    """Persist the comma-separated track filter."""
    suite_config.save_value(parameters.TRACKS.saved_key, tracks)


def load_cue() -> bool:
    """Return whether the saved run writes a CUE sheet."""
    return _load_bool(parameters.CUE)


def save_cue(cue: bool) -> None:
    """Persist whether the run writes a CUE sheet."""
    suite_config.save_value(parameters.CUE.saved_key, bool(cue))
