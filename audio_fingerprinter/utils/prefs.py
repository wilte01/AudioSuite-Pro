"""prefs.py — Audio Fingerprinter's saved preferences.

Changed in 3.1.0: new file. The release region (``mbid_region``) resolves here for the
Setup tab and for ``audiosuite fingerprint``, so one key has one reader.

Changed in 4.1.0: the Master Driver card reads and writes the same shared
preferences as the window: the release region (``mbid_region``, with the old
nested ``fingerprinter_mbid_region`` card copy as its fallback), the scan
scope (``fingerprinter_recursive``, with the old window key
``fingerprint_recursive`` as its fallback) and the maximum analysis length
(``fingerprinter_max_length``), so both surfaces open on one saved value
(PLAN_2026-12-26_parameter_consistency.md D3, W2-6).  The old card's step-5
slider rounded the default 120 to 121; when the nested card copy holds that
old rounded value, the reader and migration restore the 120 default.

Changed in 4.1.0: all twelve non-credential settings persisted by either
surface resolve through this module, with legacy nested fallbacks and
canonical threshold/step text (PLAN_2026-12-26_parameter_consistency.md audit).
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

from audio_fingerprinter.core import parameters
from audio_suite_shared import suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import ParameterSpec

#: Shared-config key holding the two-letter ISO 3166-1 region, upper case.
_MBID_REGION_KEY = parameters.MBID_REGION.saved_key

#: Shared-config key holding whether discovery reads sub-folders.
_RECURSIVE_KEY = parameters.RECURSIVE.saved_key

#: Older window-only key that held the scan scope before the shared move.
_LEGACY_RECURSIVE_KEY = "fingerprint_recursive"

#: Older nested card_settings name of the shared region preference.
_LEGACY_REGION_CARD_KEY = "fingerprinter_mbid_region"

#: Shared-config key holding the maximum fpcalc analysis length in seconds.
_MAX_LENGTH_KEY = parameters.MAX_LENGTH.saved_key

#: Older nested card_settings name of the maximum analysis length.
_LEGACY_MAX_LENGTH_CARD_KEY = "fingerprinter_max_length"

#: The old card's step-5 slider rounded the 120-second default to this value.
_LEGACY_ROUNDED_MAX_LENGTH = "121"

#: Sentinel returned when the old nested card has no max-length copy.
_NO_LEGACY_MAX_LENGTH = object()

#: Card state variable names for the legacy nested card_settings copy.
_LEGACY_CARD_NAMES: dict[str, str] = dict(parameters.STATE_VARIABLES)


def _legacy_card_name(spec: ParameterSpec) -> str:
    """Return the old nested ``card_settings`` name for *spec*."""
    return _LEGACY_CARD_NAMES.get(spec.key, spec.saved_key)


def _load_bool(spec: ParameterSpec) -> bool:
    """Return a saved switch value from the shared or legacy store."""
    stored = suite_config.load_shared_preference(
        spec.saved_key, None, legacy_key=_legacy_card_name(spec)
    )
    if isinstance(stored, bool):
        return stored
    return bool(spec.default)


def _save_bool(spec: ParameterSpec, value: object) -> None:
    """Persist a switch value as a real boolean."""
    suite_config.save_value(spec.saved_key, bool(value))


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


def load_fpcalc() -> str:
    """Return the saved fpcalc binary path, or empty text."""
    stored = suite_config.load_shared_preference(
        parameters.FPCALC.saved_key, "", legacy_key=_legacy_card_name(parameters.FPCALC)
    )
    if isinstance(stored, str):
        return stored
    return str(parameters.FPCALC.default)


def save_fpcalc(path: object) -> None:
    """Persist the fpcalc binary path."""
    suite_config.save_value(parameters.FPCALC.saved_key, str(path))


def load_lookup() -> bool:
    """Return the saved AcoustID lookup switch."""
    return _load_bool(parameters.LOOKUP)


def save_lookup(value: object) -> None:
    """Persist the AcoustID lookup switch."""
    _save_bool(parameters.LOOKUP, value)


def load_write_tags() -> bool:
    """Return the saved tag-writing switch."""
    return _load_bool(parameters.WRITE_TAGS)


def save_write_tags(value: object) -> None:
    """Persist the tag-writing switch."""
    _save_bool(parameters.WRITE_TAGS, value)


def load_write_mbids() -> bool:
    """Return the saved MusicBrainz identifier switch."""
    return _load_bool(parameters.WRITE_MBIDS)


def save_write_mbids(value: object) -> None:
    """Persist the MusicBrainz identifier switch."""
    _save_bool(parameters.WRITE_MBIDS, value)


def load_musicbrainz() -> bool:
    """Return the saved direct MusicBrainz lookup switch."""
    return _load_bool(parameters.MUSICBRAINZ)


def save_musicbrainz(value: object) -> None:
    """Persist the direct MusicBrainz lookup switch."""
    _save_bool(parameters.MUSICBRAINZ, value)


def load_write_isrc() -> bool:
    """Return the saved retrieved-ISRC writing switch."""
    return _load_bool(parameters.WRITE_ISRC)


def save_write_isrc(value: object) -> None:
    """Persist the retrieved-ISRC writing switch."""
    _save_bool(parameters.WRITE_ISRC, value)


def load_submit_isrc() -> bool:
    """Return the saved ISRC submission switch."""
    return _load_bool(parameters.SUBMIT_ISRC)


def save_submit_isrc(value: object) -> None:
    """Persist the ISRC submission switch."""
    _save_bool(parameters.SUBMIT_ISRC, value)


def load_album_mode() -> bool:
    """Return the saved album-match switch."""
    return _load_bool(parameters.ALBUM_MATCH)


def save_album_mode(value: object) -> None:
    """Persist the album-match switch."""
    _save_bool(parameters.ALBUM_MATCH, value)


def normalize_threshold(value: object) -> str:
    """Return a minimum match score on its 0.05 step as canonical text."""
    spec = parameters.MIN_SCORE
    default = Decimal(str(spec.default))
    if isinstance(value, bool) or value is None:
        result = default
    else:
        try:
            amount = Decimal(str(value).strip())
        except InvalidOperation:
            amount = default
        if not amount.is_finite():
            amount = default
        low = Decimal(str(spec.minimum))
        high = Decimal(str(spec.maximum))
        amount = min(high, max(low, amount))
        step = Decimal(str(spec.step or 1))
        stops = ((amount - low) / step).to_integral_value(rounding=ROUND_HALF_EVEN)
        result = min(high, max(low, low + stops * step))
    return format(result.normalize(), "f")


def load_threshold() -> str:
    """Return the saved minimum match score as canonical text."""
    stored = suite_config.load_shared_preference(
        parameters.MIN_SCORE.saved_key,
        parameters.MIN_SCORE.default,
        legacy_key=_legacy_card_name(parameters.MIN_SCORE),
    )
    return normalize_threshold(stored)


def save_threshold(value: object) -> None:
    """Persist the minimum match score as canonical step text."""
    suite_config.save_value(parameters.MIN_SCORE.saved_key, normalize_threshold(value))


def normalize_max_length(value: object) -> str:
    """Return a whole-second length in 1 to 600 seconds as text.

    Args:
        value: A stored or typed length, possibly with decimals from the
            slider's value box.

    Returns:
        The clamped whole number as text, or the parameter default when the
        text is not a number.
    """
    try:
        number = float(str(value).strip())
        length = int(round(number))
    except (TypeError, ValueError, OverflowError):
        return str(parameters.MAX_LENGTH.default)
    minimum = int(parameters.MAX_LENGTH.minimum or 1)
    maximum = int(parameters.MAX_LENGTH.maximum or 600)
    return str(max(minimum, min(length, maximum)))


def _legacy_max_length_value(value: object) -> str:
    """Return a legacy card length, correcting the old rounded default."""
    if str(value).strip() == _LEGACY_ROUNDED_MAX_LENGTH:
        return str(parameters.MAX_LENGTH.default)
    return normalize_max_length(value)


def _legacy_card_max_length() -> object:
    """Return the old nested card length, or the no-copy sentinel."""
    cards = suite_config.load_value("card_settings", None)
    if isinstance(cards, dict) and _LEGACY_MAX_LENGTH_CARD_KEY in cards:
        return cards[_LEGACY_MAX_LENGTH_CARD_KEY]
    return _NO_LEGACY_MAX_LENGTH


def adopt_legacy_card_max_length() -> bool:
    """Move an old nested card max length into the shared key once.

    Copying the old value into the shared key keeps
    ``suite_config.save_card_settings`` from copying a raw nested value later.
    A nested 121 becomes 120 because the old card's step-5 slider could not
    hold the default 120 at all.

    Returns:
        Whether a legacy nested value was found and copied.
    """
    if suite_config.load_value(_MAX_LENGTH_KEY, None) is not None:
        return False
    legacy = _legacy_card_max_length()
    if legacy is _NO_LEGACY_MAX_LENGTH:
        return False
    suite_config.save_value(_MAX_LENGTH_KEY, _legacy_max_length_value(legacy))
    return True


def load_max_length() -> str:
    """Return the saved maximum analysis length, or the 120-second default.

    Returns:
        The shared value, an old nested card copy, or the parameter default.
    """
    shared = suite_config.load_value(_MAX_LENGTH_KEY, None)
    if shared is not None:
        return normalize_max_length(shared)
    legacy = _legacy_card_max_length()
    if legacy is not _NO_LEGACY_MAX_LENGTH:
        return _legacy_max_length_value(legacy)
    return str(parameters.MAX_LENGTH.default)


def save_max_length(value: object) -> None:
    """Persist the maximum analysis length in whole seconds.

    Args:
        value: The length in seconds; it is clamped to 1 to 600 seconds.
    """
    suite_config.save_value(_MAX_LENGTH_KEY, normalize_max_length(value))
