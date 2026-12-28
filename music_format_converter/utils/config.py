"""Shared saved preferences for the Music Format Converter.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md audit).
All fourteen converter settings are saved in the shared
``audio_suite_config.json`` under the ``converter_*`` keys the parameter
definitions name.  The window, the Master Driver card and a fresh launch read
them here, so a surface opens on the value the other surface saved.

An old nested ``card_settings`` copy is read through
``suite_config.load_shared_preference`` until a shared key is saved.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters
from ..core.encoding_options import (
    BIT_DEPTH_PRESETS,
    GUI_OVERWRITE_RULES,
    QUALITY_PRESETS,
    RATE_MODES,
    RESAMPLERS,
    SAMPLE_RATE_PRESETS,
    parse_bitrate,
)
from ..core.formats import ALL_OUTPUT_FORMATS


def _load_choice(
    spec: ParameterSpec,
    choices: tuple[str, ...] | list[str],
) -> str:
    """Return a saved choice inside *choices*, or the spec's default."""
    stored = suite_config.load_shared_preference(spec.saved_key, spec.default)
    if isinstance(stored, str):
        text = stored.strip().lower()
        if text in choices:
            return text
    return str(spec.default)


def _save_choice(
    spec: ParameterSpec,
    value: object,
    choices: tuple[str, ...] | list[str],
) -> None:
    """Persist a choice, falling back to the spec's default."""
    text = str(value).strip().lower() if not isinstance(value, bool) else ""
    suite_config.save_value(
        spec.saved_key, text if text in choices else str(spec.default)
    )


def _load_bool(spec: ParameterSpec) -> bool:
    """Return a saved switch value, or the spec's default."""
    stored = suite_config.load_shared_preference(spec.saved_key, spec.default)
    if isinstance(stored, bool):
        return stored
    return bool(spec.default)


def _save_bool(spec: ParameterSpec, value: object) -> None:
    """Persist a switch value as a real boolean."""
    suite_config.save_value(spec.saved_key, bool(value))


def load_output_dir() -> str:
    """Return the saved output folder, or an empty string when unset."""
    stored = suite_config.load_shared_preference(parameters.OUTPUT_DIR.saved_key, "")
    if isinstance(stored, str):
        return stored
    return ""


def save_output_dir(output_dir: object) -> None:
    """Persist the output folder."""
    suite_config.save_value(parameters.OUTPUT_DIR.saved_key, str(output_dir))


def load_output_format() -> str:
    """Return the saved output format, or ``mp3`` when missing or unusable."""
    return _load_choice(parameters.OUTPUT_FORMAT, ALL_OUTPUT_FORMATS)


def save_output_format(value: object) -> None:
    """Persist the output format."""
    _save_choice(parameters.OUTPUT_FORMAT, value, ALL_OUTPUT_FORMATS)


def load_overwrite() -> str:
    """Return the saved overwrite rule, including the window's ``ask``."""
    return _load_choice(parameters.OVERWRITE, GUI_OVERWRITE_RULES)


def load_card_overwrite() -> str:
    """Return the card's overwrite rule: ``ask`` displays as ``replace``."""
    value = load_overwrite()
    if value == "ask":
        return str(parameters.CARD_OVERWRITE.default)
    return value


def save_overwrite(value: object) -> None:
    """Persist the overwrite rule, preserving the window's ``ask``."""
    _save_choice(parameters.OVERWRITE, value, GUI_OVERWRITE_RULES)


def load_copy_stream() -> bool:
    """Return the saved stream-copy switch."""
    return _load_bool(parameters.COPY_STREAM)


def save_copy_stream(value: object) -> None:
    """Persist the stream-copy switch."""
    _save_bool(parameters.COPY_STREAM, value)


def load_quality() -> str:
    """Return the saved quality preset."""
    return _load_choice(parameters.QUALITY, QUALITY_PRESETS)


def save_quality(value: object) -> None:
    """Persist the quality preset."""
    _save_choice(parameters.QUALITY, value, QUALITY_PRESETS)


def load_rate_mode() -> str:
    """Return the saved rate mode."""
    return _load_choice(parameters.RATE_MODE, RATE_MODES)


def save_rate_mode(value: object) -> None:
    """Persist the rate mode."""
    _save_choice(parameters.RATE_MODE, value, RATE_MODES)


def load_bitrate() -> str:
    """Return the saved bitrate as whole-number text, or empty text."""
    stored = suite_config.load_shared_preference(parameters.BITRATE.saved_key, "")
    try:
        parsed = parse_bitrate(stored)
    except ValueError:
        return str(parameters.BITRATE.default)
    return "" if parsed is None else str(parsed)


def save_bitrate(value: object) -> None:
    """Persist the bitrate as whole-number text, or empty text."""
    try:
        parsed = parse_bitrate(value)
    except ValueError:
        parsed = None
    suite_config.save_value(
        parameters.BITRATE.saved_key, "" if parsed is None else str(parsed)
    )


def load_sample_rate() -> str:
    """Return the saved sample rate preset."""
    return _load_choice(parameters.SAMPLE_RATE, SAMPLE_RATE_PRESETS)


def save_sample_rate(value: object) -> None:
    """Persist the sample rate preset."""
    _save_choice(parameters.SAMPLE_RATE, value, SAMPLE_RATE_PRESETS)


def load_resampler() -> str:
    """Return the saved resampler engine."""
    return _load_choice(parameters.RESAMPLER, RESAMPLERS)


def save_resampler(value: object) -> None:
    """Persist the resampler engine."""
    _save_choice(parameters.RESAMPLER, value, RESAMPLERS)


def load_bit_depth() -> str:
    """Return the saved bit depth preset."""
    return _load_choice(parameters.BIT_DEPTH, BIT_DEPTH_PRESETS)


def save_bit_depth(value: object) -> None:
    """Persist the bit depth preset."""
    _save_choice(parameters.BIT_DEPTH, value, BIT_DEPTH_PRESETS)


def load_delete_originals() -> bool:
    """Return the saved delete-originals switch."""
    return _load_bool(parameters.DELETE_ORIGINALS)


def save_delete_originals(value: object) -> None:
    """Persist the delete-originals switch."""
    _save_bool(parameters.DELETE_ORIGINALS, value)


def load_normalize_mp3() -> bool:
    """Return the saved MP3 loudness-normalisation switch."""
    return _load_bool(parameters.NORMALIZE_MP3)


def save_normalize_mp3(value: object) -> None:
    """Persist the MP3 loudness-normalisation switch."""
    _save_bool(parameters.NORMALIZE_MP3, value)


def _normalize_target_lufs(value: object) -> Decimal:
    """Return a finite loudness value clamped to the slider and on its step."""
    spec = parameters.TARGET_LUFS
    default = Decimal(str(spec.default))
    if isinstance(value, bool) or value is None:
        return default
    try:
        amount = Decimal(str(value).strip())
    except InvalidOperation:
        return default
    if not amount.is_finite():
        return default
    low = Decimal(str(spec.minimum))
    high = Decimal(str(spec.maximum))
    amount = min(high, max(low, amount))
    step = Decimal(str(spec.step or 1))
    stops = ((amount - low) / step).to_integral_value(rounding=ROUND_HALF_EVEN)
    return min(high, max(low, low + stops * step))


def load_target_lufs() -> float:
    """Return the saved target loudness as a float."""
    stored = suite_config.load_shared_preference(
        parameters.TARGET_LUFS.saved_key, parameters.TARGET_LUFS.default
    )
    return float(_normalize_target_lufs(stored))


def load_target_lufs_text() -> str:
    """Return the saved target loudness as canonical one-decimal text."""
    return f"{load_target_lufs():.1f}"


def save_target_lufs(value: object) -> None:
    """Persist the target loudness at its canonical numeric value."""
    suite_config.save_value(
        parameters.TARGET_LUFS.saved_key, float(_normalize_target_lufs(value))
    )


def load_dither() -> bool:
    """Return the saved dither switch."""
    return _load_bool(parameters.DITHER)


def save_dither(value: object) -> None:
    """Persist the dither switch."""
    _save_bool(parameters.DITHER, value)
