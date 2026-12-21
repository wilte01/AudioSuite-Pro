"""
utils/settings.py
Persists the user's last-used pipeline configuration to a JSON file.

Location
--------
The live file is **outside the checkout**: ``~/.audiosuite/refinery_settings.json``
(the same directory Library Statistics keeps its cache in).  It used to live
beside the tool (``<suite_root>/audio_refinery/refinery_settings.json``), which
made a tracked file change during ordinary use, so every GUI session left
``git status`` dirty and a real change hid among the noise (PLAN D101/S5-7).

Load order, first readable source wins:

1. the live file — what the last run saved;
2. the old in-checkout file — read once so an existing install keeps its
   settings, logged at INFO, never written again;
3. ``refinery_settings.default.json``, committed and generated from
   ``StageConfig()`` (a test asserts byte equality);
4. ``StageConfig()`` itself, when even the shipped default is unreadable.

``save()`` writes the live file only, creating ``~/.audiosuite`` if needed.  A
corrupt source is logged and skipped rather than fatal: the next source in the
chain still gives the user something sensible.

On first run no file exists above the committed default, so the shipped
defaults apply, and nothing is written until the user runs a pipeline.

Changed in 1.1.0: persist the six Sprint 1 effect fields (reverse,
karaoke, karaoke_strength, phaser, flanger, chorus) so GUI effect toggles
survive a restart.
Changed in 1.4.1: live settings move out of the checkout, with a read-only
legacy fallback and a committed default (PLAN D101).

Changed in 2.3.1: carries this window's change for its module (see
CHANGELOG.md and TECHNICAL_CHANGELOG.md).

Changed in 2.5.0: album mode round-trips (F-E1).  A missing key reads as off,
so a settings file written before 2.5.0 keeps the per-file behaviour it
describes.

Changed in 2.5.0: the Trim stage's exact-range fields round-trip (F-E3).  A
missing mode reads as ``silence`` and a missing range as unset, so a file
written before it keeps trimming detected silence.

Changed in 2.6.0: the normalise target mode and its dBTP target round-trip
(F-E2).  A missing key reads as LUFS at -1.0 dBTP, so a settings file written
before it keeps the loudness behaviour it describes.

Changed in 2.7.0: the parametric EQ stage's rack round-trips (F-S1).  A missing
key reads as an empty rack and the stage off, so a settings file written before
it keeps the pipeline it describes; a stored band the engine refuses is logged
and dropped rather than making the whole file unreadable.

Changed in 2.9.0: Best Audio's per-stage selection round-trips as
``auto_stages``.  A missing key reads as empty, so a settings file written
before 2.9.0 describes the manual run it always did.

Changed in 3.0.0: the plugin chain round-trips as ``plugins`` (F-M1), in
``PluginChain.to_preset()``'s shape - slots, bypass bits, parameter overrides
and each slot's saved state blob.  A missing key reads as no chain, so a
settings file written before 3.0.0 describes the plugin-free run it always did;
an unreadable or invalid chain is logged and dropped rather than making the
whole file unreadable.
"""
# Changed in 2.1.7: ASCII-only status output (R-14) - typography stays in
# comments and docs; a cp1252 console cannot encode these glyphs.

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from audio_suite_shared.cli_dataclasses import (
    VALID_TARGET_LUFS_VALUES,
    validate_target_lufs,
)
from audio_suite_shared.dsp_dynamics import (
    CompressorSettings,
    LimiterSettings,
)
from audio_suite_shared.dsp_eq import (
    MAX_EQ_BANDS,
    EqBand,
    EqSettings,
)
from audio_suite_shared.exceptions import AudioConfigValueError
from audio_suite_shared.plugin_host.chain import (
    ChainPresetError,
    PluginChain,
)
from audio_suite_shared.suite_paths import suite_path
from noise_reduction.core.models import (
    SPECTRAL_ENGINE,
    NoiseReductionParams,
    normalise_broadband_engine,
)

from ..core.models import (
    NORMALISATION_MODES,
    NORMALISATION_TARGET_MODES,
    TRIM_MODES,
    DeclickParams,
    EnhanceParams,
    NormaliseParams,
    StageConfig,
    TrimParams,
    normalise_auto_stages,
)

logger = logging.getLogger(__name__)

#: Directory the suite keeps per-user state in (LibraryCache uses it too).
_SETTINGS_DIR = ".audiosuite"
_SETTINGS_NAME = "refinery_settings.json"

#: The live file: written by every save, outside the checkout so a pipeline run
#: cannot dirty a tracked path (D101).
_SETTINGS_FILE = Path.home() / _SETTINGS_DIR / _SETTINGS_NAME

#: Where pre-1.4.1 versions kept the file. Read once on first upgrade, never
#: written, so the user's last-used pipeline survives the move.
#:
#: Changed in 2.5.0: both suite-owned JSON files resolve through
#: ``suite_paths.suite_path`` with the package named outright, instead of
#: counting directories up from this module (D-44).
_LEGACY_FILE = suite_path("audio_refinery", _SETTINGS_NAME)

#: The committed defaults, generated from ``StageConfig()``.
_DEFAULT_FILE = suite_path("audio_refinery", "refinery_settings.default.json")

# Fallback preset used when a stored LUFS value is no longer valid.
_DEFAULT_TARGET_LUFS: float = -14.0

#: Logged once per process when the legacy file is adopted, so a migrated
#: install says why its old settings are in effect without repeating it.
_legacy_notice_emitted = False


def _sanitise_target_lufs(raw: float) -> float:
    """Return *raw* if it is a permitted preset, otherwise the default.

    Args:
        raw: LUFS value read from the settings file.

    Returns:
        A validated preset value from VALID_TARGET_LUFS_VALUES.
    """
    if not validate_target_lufs(raw):
        return raw
    logger.warning(
        "Stored target_lufs %.1f is not a permitted preset %s - resetting to %.1f",
        raw,
        [f"{v:.1f}" for v in VALID_TARGET_LUFS_VALUES],
        _DEFAULT_TARGET_LUFS,
    )
    return _DEFAULT_TARGET_LUFS


def eq_settings_to_dict(settings: EqSettings) -> dict[str, Any]:
    """Serialise one EQ rack into the settings document's shape.

    Args:
        settings: The rack to store.

    Returns:
        A JSON-ready mapping :func:`eq_settings_from_dict` reads back, so the
        writer and the reader cannot drift.
    """
    return {
        "bands": [
            {
                "kind": band.kind,
                "freq_hz": band.freq_hz,
                "gain_db": band.gain_db,
                "q": band.q,
            }
            for band in settings.bands
        ],
        "bypass": settings.bypass,
    }


def eq_settings_from_dict(data: dict[str, Any]) -> EqSettings:
    """Rebuild the parametric EQ rack from a settings document.

    A stored band is validated by :class:`EqBand` itself, so a settings file
    can never inject a filter the renderer would refuse at run time.  An
    invalid band is logged and dropped - losing one band must not cost the
    user the other seven - and a rack longer than the engine's maximum is
    trimmed to it for the same reason.

    Args:
        data: The ``eq_params`` object (or an empty mapping when absent).

    Returns:
        The rack the file describes, or an empty one when nothing usable is
        stored.
    """
    raw_bands = data.get("bands", [])
    if not isinstance(raw_bands, list):
        logger.warning("Stored EQ bands are not a list - ignoring them")
        raw_bands = []

    bands: list[EqBand] = []
    for raw in raw_bands:
        if not isinstance(raw, dict):
            logger.warning("Ignoring a stored EQ band that is not an object")
            continue
        try:
            bands.append(EqBand(**raw))
        except (TypeError, AudioConfigValueError) as exc:
            logger.warning("Ignoring an invalid stored EQ band %r: %s", raw, exc)

    if len(bands) > MAX_EQ_BANDS:
        logger.warning(
            "Stored EQ rack has %d bands; keeping the first %d",
            len(bands),
            MAX_EQ_BANDS,
        )
        bands = bands[:MAX_EQ_BANDS]

    return EqSettings(bands=tuple(bands), bypass=bool(data.get("bypass", False)))


def compressor_settings_to_dict(settings: CompressorSettings) -> dict[str, Any]:
    """Serialise the dynamics stage's compressor.

    Args:
        settings: The compressor to store.

    Returns:
        A JSON-ready mapping :func:`compressor_settings_from_dict` reads back.
    """
    return {
        "threshold_db": settings.threshold_db,
        "ratio": settings.ratio,
        "attack_ms": settings.attack_ms,
        "release_ms": settings.release_ms,
        "makeup_db": settings.makeup_db,
        "knee_db": settings.knee_db,
        "bypass": settings.bypass,
    }


def compressor_settings_from_dict(data: dict[str, Any]) -> CompressorSettings:
    """Rebuild the compressor from a settings document.

    A stored value is validated by :class:`CompressorSettings` itself, so a
    settings file cannot inject a setting the renderer refuses at run time.  An
    invalid object is logged and replaced by the engine defaults: losing the
    dynamics settings must not cost the user the rest of the pipeline.

    Args:
        data: The ``compressor_params`` object (or an empty mapping).

    Returns:
        The compressor the file describes, or the defaults when unusable.
    """
    try:
        return CompressorSettings(
            threshold_db=float(data.get("threshold_db", -18.0)),
            ratio=float(data.get("ratio", 4.0)),
            attack_ms=float(data.get("attack_ms", 10.0)),
            release_ms=float(data.get("release_ms", 100.0)),
            makeup_db=float(data.get("makeup_db", 0.0)),
            knee_db=float(data.get("knee_db", 0.0)),
            bypass=bool(data.get("bypass", False)),
        )
    except (TypeError, ValueError, AudioConfigValueError) as exc:
        logger.warning("Ignoring an invalid stored compressor: %s", exc)
        return CompressorSettings()


def limiter_settings_to_dict(settings: LimiterSettings) -> dict[str, Any]:
    """Serialise the dynamics stage's limiter.

    Args:
        settings: The limiter to store.

    Returns:
        A JSON-ready mapping :func:`limiter_settings_from_dict` reads back.
    """
    return {
        "ceiling_dbtp": settings.ceiling_dbtp,
        "lookahead_ms": settings.lookahead_ms,
        "release_ms": settings.release_ms,
        "bypass": settings.bypass,
    }


def limiter_settings_from_dict(data: dict[str, Any]) -> LimiterSettings:
    """Rebuild the limiter from a settings document.

    Args:
        data: The ``limiter_params`` object (or an empty mapping).

    Returns:
        The limiter the file describes, or the defaults when unusable.
    """
    try:
        return LimiterSettings(
            ceiling_dbtp=float(data.get("ceiling_dbtp", -1.0)),
            lookahead_ms=float(data.get("lookahead_ms", 5.0)),
            release_ms=float(data.get("release_ms", 100.0)),
            bypass=bool(data.get("bypass", False)),
        )
    except (TypeError, ValueError, AudioConfigValueError) as exc:
        logger.warning("Ignoring an invalid stored limiter: %s", exc)
        return LimiterSettings()


def _plugin_chain_from(raw: Any) -> PluginChain | None:
    """Read the stored plugin chain, or nothing when it cannot be trusted.

    Args:
        raw: The ``plugins`` value from a settings document.

    Returns:
        The chain, or ``None`` when the run has no plugin stage.  A value that
        is not a valid chain preset is logged and dropped: one damaged chain
        must not make the rest of the settings unreadable (the rule the stored
        EQ rack follows).
    """
    if raw is None:
        return None
    if not isinstance(raw, dict):
        logger.warning("Stored plugin chain is not an object - ignoring it")
        return None
    try:
        chain = PluginChain.from_preset(raw)
    except (ChainPresetError, ValueError, TypeError) as exc:
        logger.warning("Stored plugin chain is invalid - ignoring it: %s", exc)
        return None
    return chain if len(chain) else None


def _read_json(path: Path) -> dict[str, Any] | None:
    """Read *path* as a JSON object, or return ``None`` with a warning.

    Args:
        path: The candidate settings file.

    Returns:
        The parsed object, or ``None`` when the file is unreadable, not JSON,
        or not an object.  A corrupt source must never stop the chain: the
        next candidate still has something to offer.
    """
    try:
        # utf-8-sig accepts both plain UTF-8 and UTF-8-with-BOM files (Notepad
        # and some Windows editors add the three BOM bytes).
        with open(path, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        logger.warning("Could not read settings from %s (%s) - skipping it", path, exc)
        return None
    if not isinstance(data, dict):
        logger.warning("Settings file %s is not a JSON object - skipping it", path)
        return None
    return data


def _from_dict(data: dict[str, Any]) -> StageConfig:
    """Build a :class:`StageConfig` from a settings document.

    Args:
        data: A parsed settings object; missing keys take their defaults.

    Returns:
        The populated config, with any invalid stored LUFS preset reset.
    """
    config = StageConfig()

    # Stage toggles
    config.declick = data.get("declick", True)
    config.trim = data.get("trim", True)
    config.enhance = data.get("enhance", True)
    config.normalise = data.get("normalise", True)
    config.reduce_noise = data.get("reduce_noise", False)
    config.eq = bool(data.get("eq", False))
    # Changed in 2.9.0: Best Audio's per-stage selection round-trips.  A missing
    # key reads as empty, so a settings file written before 2.9.0 keeps exactly
    # the pipeline it describes (contract rule A6).
    config.auto_stages = normalise_auto_stages(data.get("auto_stages", ()))
    # Changed in 3.0.0: the plugin chain round-trips as a preset document
    # (F-M1).  A missing key is no chain, which is what every earlier file
    # describes.
    config.plugins = _plugin_chain_from(data.get("plugins"))

    # Declick params
    d = data.get("declick_params", {})
    config.declick_params = DeclickParams(
        sensitivity=d.get("sensitivity", 0.31),
        max_width_ms=d.get("max_width_ms", 2),
    )

    # Trim params
    d = data.get("trim_params", {})
    stored_trim_mode = d.get("mode", "silence")
    config.trim_params = TrimParams(
        threshold=d.get("threshold", -50),
        apply_fade=d.get("apply_fade", False),
        fade_in_ms=d.get("fade_in_ms", 500),
        fade_out_ms=d.get("fade_out_ms", 1000),
        # An unknown mode falls back to silence detection rather than writing
        # a range no stage implements.
        mode=(stored_trim_mode if stored_trim_mode in TRIM_MODES else "silence"),
        start_ms=d.get("start_ms"),
        end_ms=d.get("end_ms"),
        duration_ms=d.get("duration_ms"),
        copy_mode=bool(d.get("copy_mode", False)),
    )

    # Noise Reduction params
    d = data.get("noise_reduction_params", {})
    # Changed in 3.6.0: the legacy value "neural" still means RNNoise, but an
    # unknown stored engine is kept as-is so the run refuses it by name instead
    # of silently falling back to the spectral gate.
    stored_engine = normalise_broadband_engine(
        d.get("broadband_engine", SPECTRAL_ENGINE)
    )
    config.noise_reduction_params = NoiseReductionParams(
        reduce_hum=d.get("reduce_hum", False),
        # Changed in 2.8.0: a missing key means the new default, auto detection,
        # so a settings file written before it still gets the measured cascade.
        hum_auto=d.get("hum_auto", True),
        hum_frequency=d.get("hum_frequency", 60),
        hum_harmonics=d.get("hum_harmonics", 8),
        hum_quality=d.get("hum_quality", 30.0),
        reduce_broadband=d.get("reduce_broadband", False),
        # Changed in 2.8.0: the profile window is measured per file by default;
        # a file written before that keeps detecting.
        profile_auto=d.get("profile_auto", True),
        noise_start_ms=d.get("noise_start_ms", 0),
        noise_end_ms=d.get("noise_end_ms", 500),
        gate_threshold_db=d.get("gate_threshold_db", 3.0),
        broadband_engine=stored_engine,
        neural_amount=float(d.get("neural_amount", NoiseReductionParams.neural_amount)),
        # Changed in 2.8.0: the explicit opt-in for a wider source's 16-bit
        # output round-trips, so a restored run neither refuses nor narrows
        # behind the user's back.
        allow_16bit_output=bool(d.get("allow_16bit_output", False)),
    )

    # Enhance params
    d = data.get("enhance_params", {})
    config.enhance_params = EnhanceParams(
        preset=d.get("preset", "Moderate"),
        noise_gate_threshold_db=d.get("noise_gate_threshold_db", -65.0),
        compressor_threshold_db=d.get("compressor_threshold_db", -22.0),
        compressor_ratio=d.get("compressor_ratio", 3.5),
        compressor_attack_ms=d.get("compressor_attack_ms", 8.0),
        compressor_release_ms=d.get("compressor_release_ms", 120.0),
        low_shelf_gain_db=d.get("low_shelf_gain_db", 2.5),
        low_shelf_freq_hz=d.get("low_shelf_freq_hz", 100.0),
        presence_gain_db=d.get("presence_gain_db", 2.5),
        presence_freq_hz=d.get("presence_freq_hz", 3500.0),
        high_shelf_gain_db=d.get("high_shelf_gain_db", 4.0),
        high_shelf_freq_hz=d.get("high_shelf_freq_hz", 7000.0),
        output_gain_db=d.get("output_gain_db", 0.0),
        limiter_threshold_db=d.get("limiter_threshold_db", -0.5),
        reverse=d.get("reverse", False),
        karaoke=d.get("karaoke", False),
        karaoke_strength=d.get("karaoke_strength", 1.0),
        phaser=d.get("phaser", False),
        flanger=d.get("flanger", False),
        chorus=d.get("chorus", False),
    )

    # Parametric EQ rack (F-S1)
    config.eq_params = eq_settings_from_dict(data.get("eq_params", {}))

    # Dynamics stage (F-S2)
    config.dynamics = bool(data.get("dynamics", False))
    config.compressor_params = compressor_settings_from_dict(
        data.get("compressor_params", {})
    )
    config.limiter_params = limiter_settings_from_dict(data.get("limiter_params", {}))

    # Normalise params — validate stored LUFS against permitted presets.
    d = data.get("normalise_params", {})
    raw_lufs = d.get("target_lufs", _DEFAULT_TARGET_LUFS)
    stored_mode = d.get("mode", "normalise")
    stored_target = d.get("target_mode", "lufs")
    config.normalise_params = NormaliseParams(
        target_lufs=_sanitise_target_lufs(raw_lufs),
        tolerance=d.get("tolerance", 0.5),
        true_peak=d.get("true_peak", -1.5),
        lra=d.get("lra", 11.0),
        # An unknown strategy falls back to the re-encode rather than writing
        # a file with a mode no stage implements.
        mode=stored_mode if stored_mode in NORMALISATION_MODES else "normalise",
        album_mode=bool(d.get("album_mode", False)),
        # F-S5's report window is stored with the rest of the album setting; a
        # file written before it existed reads as the documented default.
        album_deviation_lu=float(d.get("album_deviation_lu", 3.0)),
        # Likewise an unknown target mode falls back to LUFS, which is what
        # every run before F-E2 did.
        target_mode=(
            stored_target if stored_target in NORMALISATION_TARGET_MODES else "lufs"
        ),
        target_peak_dbtp=float(d.get("target_peak_dbtp", -1.0)),
    )
    return config


def load() -> StageConfig:
    """
    Load persisted settings and return a populated StageConfig.

    Tries the live file, then the legacy in-checkout file (read once, logged),
    then the committed default, then :class:`StageConfig` defaults.  A source
    that exists but cannot be read is logged and skipped.

    Returns:
        The first readable source's configuration, or defaults when no source
        is usable.  Any stored target_lufs value that is not one of the
        permitted presets is reset to the default (-14.0) with a warning.
    """
    global _legacy_notice_emitted

    for candidate in (_SETTINGS_FILE, _LEGACY_FILE, _DEFAULT_FILE):
        if not candidate.exists():
            continue
        data = _read_json(candidate)
        if data is None:
            continue
        if candidate == _LEGACY_FILE and not _legacy_notice_emitted:
            logger.info(
                "Adopted pipeline settings from the old checkout file %s; "
                "future saves go to %s",
                candidate,
                _SETTINGS_FILE,
            )
            _legacy_notice_emitted = True
        else:
            logger.info("Settings loaded from %s", candidate)
        try:
            return _from_dict(data)
        except (TypeError, ValueError, AttributeError) as exc:
            # A value of the wrong type (a string where a number belongs) must
            # fall through to the next source, not crash the pipeline.
            logger.warning(
                "Settings in %s are invalid (%s) - skipping it", candidate, exc
            )

    return StageConfig()


def _to_dict(config: StageConfig) -> dict[str, Any]:
    """Serialise *config* into the on-disk document.

    Args:
        config: The pipeline configuration to persist.

    Returns:
        The JSON-ready mapping :func:`save` writes.
    """
    p = config.enhance_params
    n = config.normalise_params
    d = config.declick_params
    t = config.trim_params
    nr = config.noise_reduction_params
    e = config.eq_params

    return {
        # Stage toggles
        "declick": config.declick,
        "trim": config.trim,
        "enhance": config.enhance,
        "normalise": config.normalise,
        "reduce_noise": config.reduce_noise,
        "eq": config.eq,
        # Changed in 2.9.0: the one stored representation of the Best Audio
        # decision, written in AUTO_STAGES order so the file is diffable.
        "auto_stages": list(config.auto_stages),
        # Changed in 3.0.0: the plugin chain, in the shape the preset codec
        # reads back (F-M1).  ``None`` is no plugin stage.
        "plugins": None if config.plugins is None else config.plugins.to_preset(),
        # Per-stage params
        "declick_params": {
            "sensitivity": d.sensitivity,
            "max_width_ms": d.max_width_ms,
        },
        "trim_params": {
            "threshold": t.threshold,
            "apply_fade": t.apply_fade,
            "fade_in_ms": t.fade_in_ms,
            "fade_out_ms": t.fade_out_ms,
            "mode": t.mode,
            "start_ms": t.start_ms,
            "end_ms": t.end_ms,
            "duration_ms": t.duration_ms,
            "copy_mode": t.copy_mode,
        },
        "noise_reduction_params": {
            "reduce_hum": nr.reduce_hum,
            "hum_auto": nr.hum_auto,
            "hum_frequency": nr.hum_frequency,
            "hum_harmonics": nr.hum_harmonics,
            "hum_quality": nr.hum_quality,
            "reduce_broadband": nr.reduce_broadband,
            "profile_auto": nr.profile_auto,
            "noise_start_ms": nr.noise_start_ms,
            "noise_end_ms": nr.noise_end_ms,
            "gate_threshold_db": nr.gate_threshold_db,
            # Changed in 2.8.0: which broadband engine ran, and its settings.
            "broadband_engine": normalise_broadband_engine(nr.broadband_engine),
            "neural_amount": nr.neural_amount,
            # Changed in 2.8.0: the opt-in is part of the stored stage.
            "allow_16bit_output": nr.allow_16bit_output,
        },
        "enhance_params": {
            "preset": p.preset,
            "noise_gate_threshold_db": p.noise_gate_threshold_db,
            "compressor_threshold_db": p.compressor_threshold_db,
            "compressor_ratio": p.compressor_ratio,
            "compressor_attack_ms": p.compressor_attack_ms,
            "compressor_release_ms": p.compressor_release_ms,
            "low_shelf_gain_db": p.low_shelf_gain_db,
            "low_shelf_freq_hz": p.low_shelf_freq_hz,
            "presence_gain_db": p.presence_gain_db,
            "presence_freq_hz": p.presence_freq_hz,
            "high_shelf_gain_db": p.high_shelf_gain_db,
            "high_shelf_freq_hz": p.high_shelf_freq_hz,
            "output_gain_db": p.output_gain_db,
            "limiter_threshold_db": p.limiter_threshold_db,
            "reverse": p.reverse,
            "karaoke": p.karaoke,
            "karaoke_strength": p.karaoke_strength,
            "phaser": p.phaser,
            "flanger": p.flanger,
            "chorus": p.chorus,
        },
        # One object per band, in rack order: the same shape :class:`EqBand`
        # validates on the way back in.
        "eq_params": eq_settings_to_dict(e),
        # Changed in 2.7.0: the dynamics stage and its pair (F-S2).
        "dynamics": config.dynamics,
        "compressor_params": compressor_settings_to_dict(config.compressor_params),
        "limiter_params": limiter_settings_to_dict(config.limiter_params),
        "normalise_params": {
            "target_lufs": n.target_lufs,
            "tolerance": n.tolerance,
            "true_peak": n.true_peak,
            "lra": n.lra,
            "mode": n.mode,
            "album_mode": n.album_mode,
            "album_deviation_lu": n.album_deviation_lu,
            "target_mode": n.target_mode,
            "target_peak_dbtp": n.target_peak_dbtp,
        },
    }


def settings_text(config: StageConfig) -> str:
    """Return the exact text :func:`save` writes for *config*.

    Args:
        config: The configuration to serialise.

    Returns:
        UTF-8 JSON text (no BOM, no trailing newline).  Exposed so the test
        that compares the committed default with ``StageConfig()`` uses the
        writer itself rather than a second serialiser that could drift.
    """
    return json.dumps(_to_dict(config), indent=2)


def save(config: StageConfig) -> None:
    """
    Persist the current StageConfig to the live settings file.

    Writes ``~/.audiosuite/refinery_settings.json`` (creating the directory),
    plain UTF-8 without a BOM so the file is portable and can be read back by
    both ``utf-8`` and ``utf-8-sig`` decoders.  A write error is logged rather
    than raised: losing the remembered pipeline must not fail a run.
    """
    try:
        _SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        _SETTINGS_FILE.write_text(settings_text(config), encoding="utf-8")
        logger.info("Settings saved to %s", _SETTINGS_FILE)
    except (OSError, TypeError) as exc:
        logger.warning("Could not save settings: %s", exc)
