"""
utils/cli_args.py
Command-line argument parser for Audio Refinery.

All individual stage arguments mirror the argument names used by the
standalone tools so that existing scripts and suite launchers can be
adapted with minimal changes.

Unknown arguments are silently discarded (parse_known_args) so that
GUI launcher injection does not cause errors.

Display-only flags: --clear-logs|--no-clear-logs,
                    --parallel-run|--no-parallel-run

Changed in 2.3.1: carries this window's change for its module (see
CHANGELOG.md and TECHNICAL_CHANGELOG.md).

Changed in 2.5.0: ``--album-mode`` (F-E1) reaches the GUI launch path, so a
Master Driver run and a typed command configure album mode the same way.

Changed in 2.5.0: ``--trim-mode``/``--trim-start``/``--trim-end``/
``--trim-duration``/``--trim-copy`` reach the same path for an exact trim
(F-E3).

Changed in 2.6.0: ``--target-mode``/``--target-peak`` (F-E2) reach the GUI
launch path with the same validation a typed command gets, and the pair is
refused beside album mode.

Changed in 2.9.0: ``--best-audio`` and ``--auto-stage`` reach the GUI launch
path, resolved to the one ``auto_stages`` list a run reads.

Changed in 3.2.0: ``--recursive``/``--no-recursive`` reach the same path, and
``recursive`` defaults to ``None`` so a launch that names no scope keeps the
choice the window saved instead of a parser default (REC-3).

Changed in 3.6.0: follows the explicit broadband engine picker and DPDFNet,
and records which options were actually named so a GUI launch overrides only
those settings and keeps the rest of the restored settings.  Long-option
abbreviations are not accepted, so the recorded set is the full parsed set.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

from audio_suite_shared.cli_dataclasses import validate_target_lufs
from audio_suite_shared.cli_helpers import (
    was_launched_from_driver as was_launched_from_driver,
)
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.dsp_dynamics import (
    CompressorSettings,
    LimiterSettings,
)
from audio_suite_shared.dsp_eq import EqSettings, parse_band
from audio_suite_shared.exceptions import AudioConfigValueError
from noise_reduction.core.models import BROADBAND_ENGINES, SPECTRAL_ENGINE

from ..core.models import (
    AUTO_STAGES,
    NORMALISATION_MODES,
    NORMALISATION_TARGET_MODES,
    TRIM_MODES,
    resolve_auto_stages,
)


@dataclass(frozen=True)
class RefineryArgs:
    """CLI arguments for Audio Refinery."""

    # Paths
    source: str = ""
    output: str = ""

    # Automation
    auto_start: bool = False
    auto_end: bool = False

    # Processing mode
    dry_run: bool = False

    #: Changed in 3.2.0: the scan scope.  A launch that names no flag reads
    #: the shared default; the window applies the value only when the Master
    #: Driver launched it, so a standalone run keeps its saved choice.
    recursive: bool = DEFAULT_RECURSIVE_SCAN

    # Automation (2.9.0): the stages whose parameters Best Audio measures.
    # Empty by default: a run that does not ask for the automation is unchanged.
    auto_stages: tuple[str, ...] = ()

    # Display-only driver orchestration flags
    clear_logs: bool = False
    parallel_run: bool = False

    # Stage toggles
    stages: str = "declick,trim,enhance,normalise"  # comma-separated

    # Declick
    sensitivity: float = 0.31
    width: int = 2

    # Trim
    threshold: int = -50
    fade: bool = False
    fade_in: int = 500
    fade_out: int = 1000
    trim_mode: str = "silence"
    trim_start: int | None = None
    trim_end: int | None = None
    trim_duration: int | None = None
    trim_copy: bool = False

    # Noise Reduction
    reduce_hum: bool = False
    #: Changed in 2.8.0: the detected mains frequency is the default, and an
    #: explicit ``--hum-frequency`` is the override.
    hum_auto: bool = True
    hum_frequency: int = 60
    hum_harmonics: int = 8
    hum_quality: float = 30.0
    reduce_broadband: bool = False
    #: Changed in 2.8.0: the profile window is measured per file unless a run
    #: names its own region with ``--noise-start``/``--noise-end``.
    profile_auto: bool = True
    noise_start_ms: int = 0
    noise_end_ms: int = 500
    gate_threshold_db: float = 3.0
    broadband_engine: str = "spectral"
    denoise_amount: float = 100.0
    allow_16bit_output: bool = False

    # Enhance
    preset: str = "Moderate"

    # EQ (F-S1): the band strings as typed, validated when the run is built.
    eq_bands: tuple[str, ...] = ()

    # Dynamics (F-S2). ``dynamics`` records that a dynamics flag was given,
    # so the stage can be implied without guessing from default values.
    dynamics: bool = False
    comp_threshold: float = -18.0
    comp_ratio: float = 4.0
    comp_attack: float = 10.0
    comp_release: float = 100.0
    comp_makeup: float = 0.0
    limiter_ceiling: float = -1.0
    limiter_lookahead: float = 5.0
    limiter_release: float = 100.0

    # Normalise
    target_lufs: float = -14.0
    tolerance: float = 0.5
    true_peak: float = -1.5
    lra: float = 11.0
    normalise_mode: str = "normalise"
    album_mode: bool = False
    target_mode: str = "lufs"
    target_peak: float = -1.0

    #: argparse destinations the command line actually named.  An empty set
    #: means a bare launch, which must keep every restored setting.
    explicit: frozenset[str] = frozenset()


def parse(argv: list[str] | None = None) -> RefineryArgs:
    """Parse command-line arguments into a RefineryArgs instance.

    Args:
        argv: Argument list to parse. Defaults to sys.argv when None.

    Returns:
        Populated RefineryArgs.

    Raises:
        SystemExit: If --target-lufs is not one of the permitted presets.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Audio Refinery — single-pass four-stage audio processing pipeline."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
        epilog=(
            "Examples:\n"
            "  Audio_Refinery.pyw\n"
            "  Audio_Refinery.pyw --source D:/Music"
            " --output D:/Refined"
            " --auto-start --auto-end\n"
            "  Audio_Refinery.pyw --source D:/Music"
            " --stages declick,enhance --preset Mild\n"
            "  Audio_Refinery.pyw --source D:/Music"
            " --target-lufs -14 --tolerance 0.3\n"
        ),
    )

    # Paths
    parser.add_argument(
        "--source", default="", metavar="PATH", help="Source file or folder."
    )
    parser.add_argument(
        "--output",
        default="",
        metavar="PATH",
        help="Output folder (blank = in-place replacement).",
    )

    # Automation
    parser.add_argument(
        "--auto-start",
        action="store_true",
        help="Begin processing automatically after launch.",
    )
    parser.add_argument(
        "--auto-end",
        action="store_true",
        help="Close automatically when processing completes.",
    )

    # Processing mode
    parser.add_argument(
        "--dry",
        action="store_true",
        help="Run in dry run mode (simulate operations without writing files).",
    )

    # Best Audio (2.9.0).  Both flags resolve to one stored list; an explicit
    # --auto-stage list wins over the bulk flag because it is the narrower,
    # more explicit statement (D-02).
    parser.add_argument(
        "--best-audio",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Measure each file and let the six stages choose their own "
            "parameters (default: off)."
        ),
    )
    parser.add_argument(
        "--auto-stage",
        dest="auto_stages",
        action="append",
        default=None,
        choices=list(AUTO_STAGES),
        metavar="STAGE",
        help=(
            f"Let one stage choose its own parameters (repeatable; "
            f"one of {', '.join(AUTO_STAGES)})."
        ),
    )

    # Stages
    parser.add_argument(
        "--stages",
        default="declick,trim,enhance,normalise",
        metavar="LIST",
        help="Comma-separated list of stages to run (default: all four).",
    )
    # Changed in 2.7.0: the parametric EQ rack reaches the GUI launch path, so
    # a Master Driver run and a typed command configure the same bands (F-S1).
    parser.add_argument(
        "--eq-band",
        dest="eq_bands",
        action="append",
        default=None,
        metavar="BAND",
        help=(
            "Parametric EQ band 'kind,freq,gain,q' (repeatable, up to 8); "
            "implies the eq stage."
        ),
    )

    # Dynamics (F-S2). Every flag defaults to None so the stage can be
    # implied by the presence of a flag rather than by a value that might
    # equal the default. Each value is validated by the engine below.
    parser.add_argument(
        "--comp-threshold",
        type=float,
        default=None,
        metavar="DB",
        help="Compressor threshold in dBFS, -60 to 0 (default -18); "
        "implies the dynamics stage.",
    )
    parser.add_argument(
        "--comp-ratio",
        type=float,
        default=None,
        metavar="RATIO",
        help="Compressor ratio, 1 to 20 (default 4).",
    )
    parser.add_argument(
        "--comp-attack",
        type=float,
        default=None,
        metavar="MS",
        help="Compressor attack in ms, 0.1 to 200 (default 10).",
    )
    parser.add_argument(
        "--comp-release",
        type=float,
        default=None,
        metavar="MS",
        help="Compressor release in ms, 1 to 2000 (default 100).",
    )
    parser.add_argument(
        "--comp-makeup",
        type=float,
        default=None,
        metavar="DB",
        help="Makeup gain after compression, -24 to 24 dB (default 0).",
    )
    parser.add_argument(
        "--limiter-ceiling",
        type=float,
        default=None,
        metavar="DBTP",
        help="True-peak ceiling in dBTP, -24 to 0 (default -1.0).",
    )
    parser.add_argument(
        "--limiter-lookahead",
        type=float,
        default=None,
        metavar="MS",
        help="Limiter lookahead in ms, 0 to 20 (default 5).",
    )
    parser.add_argument(
        "--limiter-release",
        type=float,
        default=None,
        metavar="MS",
        help="Limiter release in ms, 1 to 2000 (default 100).",
    )

    # Declick params
    parser.add_argument(
        "--sensitivity",
        type=float,
        default=0.31,
        metavar="FLOAT",
        help="Click detection sensitivity (0.01–0.40, default 0.31).",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=2,
        metavar="MS",
        help="Max click width to repair in ms (default 2).",
    )

    # Trim params
    parser.add_argument(
        "--threshold",
        type=int,
        default=-50,
        metavar="DB",
        help="Silence threshold in dBFS (default -50).",
    )
    parser.add_argument(
        "--fade", action="store_true", help="Apply fade-in/out after trimming."
    )
    parser.add_argument(
        "--fade-in",
        type=int,
        default=500,
        metavar="MS",
        help="Fade-in duration in ms (default 500).",
    )
    parser.add_argument(
        "--fade-out",
        type=int,
        default=1000,
        metavar="MS",
        help="Fade-out duration in ms (default 1000).",
    )
    parser.add_argument(
        "--trim-mode",
        default="silence",
        choices=list(TRIM_MODES),
        help=(
            "silence trims detected leading/trailing silence; exact keeps a "
            "millisecond range (default: silence)."
        ),
    )
    parser.add_argument(
        "--trim-start",
        type=int,
        default=None,
        metavar="MS",
        help="Exact trim start in ms (default 0).",
    )
    parser.add_argument(
        "--trim-end",
        type=int,
        default=None,
        metavar="MS",
        help="Exact trim end in ms.",
    )
    parser.add_argument(
        "--trim-duration",
        type=int,
        default=None,
        metavar="MS",
        help="Exact trim length in ms; use instead of --trim-end.",
    )
    parser.add_argument(
        "--trim-copy",
        action="store_true",
        dest="trim_copy",
        default=False,
        help=(
            "Cut the exact range with a stream copy instead of a re-encode "
            "(frame-accurate, and it cannot run beside another stage)."
        ),
    )
    parser.add_argument(
        "--no-trim-copy",
        action="store_false",
        dest="trim_copy",
        help=argparse.SUPPRESS,
    )

    # Noise Reduction params
    parser.add_argument(
        "--reduce-hum",
        action="store_true",
        dest="reduce_hum",
        default=False,
        help="Enable hum removal.",
    )
    parser.add_argument(
        "--hum-frequency",
        type=int,
        default=None,
        choices=[50, 60],
        help=(
            "Mains frequency override (50 or 60 Hz). Omit it and each file's own"
            " hum is measured, so only the partials it carries are notched."
        ),
    )
    parser.add_argument(
        "--hum-auto",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Detect the mains frequency and its live harmonics (the default); "
            "--no-hum-auto notches the fixed cascade at --hum-frequency."
        ),
    )
    parser.add_argument(
        "--hum-harmonics",
        type=int,
        default=8,
        metavar="N",
        help="Number of harmonics to filter (1-20). Default: 8.",
    )
    parser.add_argument(
        "--hum-quality",
        type=float,
        default=30.0,
        metavar="Q",
        help="Q factor for notch filters (1.0-100.0). Default: 30.0.",
    )
    parser.add_argument(
        "--reduce-broadband",
        action="store_true",
        dest="reduce_broadband",
        default=False,
        help="Enable broadband noise reduction.",
    )
    # Changed in 2.8.0: the profile window comes from the file unless a region is
    # named, so giving either bound is the manual override.
    parser.add_argument(
        "--noise-start",
        type=int,
        default=None,
        dest="noise_start_ms",
        metavar="MS",
        help="Manual noise-profile start (ms); giving it turns detection off.",
    )
    parser.add_argument(
        "--noise-end",
        type=int,
        default=None,
        dest="noise_end_ms",
        metavar="MS",
        help="Manual noise-profile end (ms); giving it turns detection off.",
    )
    parser.add_argument(
        "--profile-auto",
        action=argparse.BooleanOptionalAction,
        default=None,
        dest="profile_auto",
        help=(
            "Measure each file's quietest, flattest stretch as the noise profile "
            "(the default); --no-profile-auto uses --noise-start/--noise-end."
        ),
    )
    parser.add_argument(
        "--gate-threshold",
        type=float,
        default=3.0,
        dest="gate_threshold_db",
        metavar="DB",
        help="Gate threshold above noise floor (dB). Default: 3.0.",
    )
    # Changed in 2.8.0: the broadband engine and its blend reach the GUI launch
    # path, so a Driver run and a typed command configure one stage the same way.
    parser.add_argument(
        "--broadband-engine",
        choices=list(BROADBAND_ENGINES),
        default=SPECTRAL_ENGINE,
        dest="broadband_engine",
        help=(
            "Broadband engine: spectral (profile gate), rnnoise (RNNoise) or "
            "dpdfnet (DPDFNet)."
        ),
    )
    parser.add_argument(
        "--denoise-amount",
        type=float,
        default=100.0,
        dest="denoise_amount",
        metavar="PERCENT",
        help="How much of a neural engine's output to keep (1-100 percent).",
    )
    # Changed in 2.8.0: the explicit opt-in for a wider source's 16-bit output
    # reaches a GUI launch too, so the Driver's child narrows what its card shows
    # as allowed instead of refusing every file.
    parser.add_argument(
        "--allow-16bit-output",
        action="store_true",
        dest="allow_16bit_output",
        help=(
            "Allow RNNoise to narrow a source wider than 16-bit to its own "
            "16-bit output (DPDFNet keeps the source's bit depth)."
        ),
    )

    # Enhance params
    parser.add_argument(
        "--preset",
        default="Moderate",
        choices=["Mild", "Moderate", "Aggressive", "Custom"],
        help="Enhancement preset (default: Moderate).",
    )

    # Display-only driver orchestration flags
    parser.add_argument(
        "--clear-logs",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--no-clear-logs",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--parallel-run",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--no-parallel-run",
        action="store_true",
        help=argparse.SUPPRESS,
    )

    # Normalise params
    parser.add_argument(
        "--target-lufs",
        type=float,
        default=-14.0,
        metavar="LUFS",
        help=(
            "Normalisation target in LUFS. Must be one of: -12, -14, -16, -18, -23 "
            "(default -14.0)."
        ),
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=0.5,
        metavar="DB",
        help="Skip normalisation if within this tolerance (default 0.5).",
    )
    parser.add_argument(
        "--true-peak",
        type=float,
        default=-1.5,
        metavar="DBTP",
        help="loudnorm true-peak ceiling in dBTP, -9.0..0.0 (default -1.5).",
    )
    parser.add_argument(
        "--lra",
        type=float,
        default=11.0,
        metavar="LU",
        help="loudnorm loudness-range target in LU, 1..20 (default 11).",
    )
    parser.add_argument(
        "--normalise-mode",
        default="normalise",
        choices=list(NORMALISATION_MODES),
        help=(
            "normalise re-encodes through loudnorm; lossless rewrites an MP3's "
            "global gain instead (default normalise)."
        ),
    )
    parser.add_argument(
        "--album-mode",
        action="store_true",
        dest="album_mode",
        default=False,
        help=(
            "Measure the whole folder as one album and apply that single gain "
            "to every track."
        ),
    )
    parser.add_argument(
        "--no-album-mode",
        action="store_false",
        dest="album_mode",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        dest="recursive",
        default=DEFAULT_RECURSIVE_SCAN,
        help=(
            "Include audio files in sub-folders (default: the choice this "
            "window saved)."
        ),
    )
    parser.add_argument(
        "--no-recursive",
        action="store_false",
        dest="recursive",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--target-mode",
        default="lufs",
        choices=list(NORMALISATION_TARGET_MODES),
        help=(
            "lufs targets integrated loudness; peak targets the true peak "
            "with one static gain (default lufs)."
        ),
    )
    parser.add_argument(
        "--target-peak",
        type=float,
        default=None,
        metavar="DBTP",
        help="True-peak target for --target-mode peak (default -1.0 dBTP).",
    )

    tokens = list(sys.argv[1:] if argv is None else argv)
    args, _ = parser.parse_known_args(args=tokens)

    # argparse fills every omitted option with its parser default, so the
    # parsed values alone cannot tell a saved setting from an omitted flag.
    # Record the destinations named in argv; a bare launch names none.
    named_options: list[str] = []
    for token in tokens:
        if token == "--":
            break
        named_options.append(token.split("=", 1)[0])
    explicit = frozenset(
        action.dest
        for action in parser._actions
        if action.option_strings
        and any(option in action.option_strings for option in named_options)
    )

    # Validate target LUFS against permitted presets.
    lufs_errors = validate_target_lufs(args.target_lufs)
    if lufs_errors:
        parser.error(lufs_errors[0])

    # The delivery targets are bounded the same way the standalone normalizer's
    # CLI bounded them, so an impossible ceiling is refused before a run.
    if not -9.0 <= args.true_peak <= 0.0:
        parser.error(
            f"--true-peak must be between -9.0 and 0.0 dBTP, got {args.true_peak}"
        )
    if not 1.0 <= args.lra <= 20.0:
        parser.error(f"--lra must be between 1 and 20 LU, got {args.lra}")

    # The peak target has one meaning or none, exactly like the exact-trim
    # range: a target without its mode would be silently ignored, and a target
    # beside album mode would make the run depend on which one the code reads
    # first.  A peak target is per file; album mode is one gain for a folder.
    if args.target_peak is not None and not -9.0 <= args.target_peak <= 0.0:
        parser.error(
            f"--target-peak must be between -9.0 and 0.0 dBTP, got {args.target_peak}"
        )
    if args.target_mode != "peak" and args.target_peak is not None:
        parser.error("--target-peak needs --target-mode peak")
    if args.target_mode == "peak" and args.album_mode:
        parser.error(
            "--album-mode cannot be combined with --target-mode peak; "
            "a peak target is per file"
        )

    # An exact range has one meaning or none: a range flag without the mode
    # would be silently ignored, and both an end and a duration would make the
    # cut depend on which the code happens to read first.
    if args.trim_mode != "exact":
        given = [
            name
            for name, value in (
                ("--trim-start", args.trim_start),
                ("--trim-end", args.trim_end),
                ("--trim-duration", args.trim_duration),
                ("--trim-copy", args.trim_copy or None),
            )
            if value is not None
        ]
        if given:
            parser.error(f"{', '.join(given)} needs --trim-mode exact")
    else:
        if args.trim_start is not None and args.trim_start < 0:
            parser.error("--trim-start must be zero or later")
        if args.trim_end is not None and args.trim_duration is not None:
            parser.error("use either --trim-end or --trim-duration, not both")
        if args.trim_end is None and args.trim_duration is None:
            parser.error("--trim-mode exact needs --trim-end or --trim-duration")

    dynamics_given = any(
        value is not None
        for value in (
            args.comp_threshold,
            args.comp_ratio,
            args.comp_attack,
            args.comp_release,
            args.comp_makeup,
            args.limiter_ceiling,
            args.limiter_lookahead,
            args.limiter_release,
        )
    )
    compressor_defaults = CompressorSettings()
    limiter_defaults = LimiterSettings()
    try:
        compressor = CompressorSettings(
            threshold_db=(
                compressor_defaults.threshold_db
                if args.comp_threshold is None
                else args.comp_threshold
            ),
            ratio=(
                compressor_defaults.ratio
                if args.comp_ratio is None
                else args.comp_ratio
            ),
            attack_ms=(
                compressor_defaults.attack_ms
                if args.comp_attack is None
                else args.comp_attack
            ),
            release_ms=(
                compressor_defaults.release_ms
                if args.comp_release is None
                else args.comp_release
            ),
            makeup_db=(
                compressor_defaults.makeup_db
                if args.comp_makeup is None
                else args.comp_makeup
            ),
        )
        limiter = LimiterSettings(
            ceiling_dbtp=(
                limiter_defaults.ceiling_dbtp
                if args.limiter_ceiling is None
                else args.limiter_ceiling
            ),
            lookahead_ms=(
                limiter_defaults.lookahead_ms
                if args.limiter_lookahead is None
                else args.limiter_lookahead
            ),
            release_ms=(
                limiter_defaults.release_ms
                if args.limiter_release is None
                else args.limiter_release
            ),
        )
    except AudioConfigValueError as exc:
        parser.error(exc.message)

    eq_bands = tuple(args.eq_bands or ())
    try:
        EqSettings(bands=tuple(parse_band(text) for text in eq_bands))
    except AudioConfigValueError as exc:
        parser.error(exc.message)

    # Changed in 2.9.0: one resolved list, whatever the flags said; models
    # owns the precedence rule this CLI shares with the command line.
    auto_stages = resolve_auto_stages(args.auto_stages, args.best_audio)

    return RefineryArgs(
        source=args.source,
        output=args.output,
        auto_start=args.auto_start,
        auto_end=args.auto_end,
        dry_run=args.dry,
        recursive=args.recursive,
        auto_stages=auto_stages,
        stages=args.stages,
        sensitivity=args.sensitivity,
        width=args.width,
        threshold=args.threshold,
        fade=args.fade,
        fade_in=args.fade_in,
        fade_out=args.fade_out,
        trim_mode=args.trim_mode,
        trim_start=args.trim_start,
        trim_end=args.trim_end,
        trim_duration=args.trim_duration,
        trim_copy=args.trim_copy,
        reduce_hum=args.reduce_hum,
        hum_auto=(
            args.hum_auto if args.hum_auto is not None else args.hum_frequency is None
        ),
        hum_frequency=60 if args.hum_frequency is None else args.hum_frequency,
        hum_harmonics=args.hum_harmonics,
        hum_quality=args.hum_quality,
        reduce_broadband=args.reduce_broadband,
        # Changed in 2.8.0: an explicit region is the override; a run that names
        # neither bound gets the measured window.
        profile_auto=(
            args.profile_auto
            if args.profile_auto is not None
            else args.noise_start_ms is None and args.noise_end_ms is None
        ),
        noise_start_ms=0 if args.noise_start_ms is None else args.noise_start_ms,
        noise_end_ms=500 if args.noise_end_ms is None else args.noise_end_ms,
        gate_threshold_db=args.gate_threshold_db,
        broadband_engine=args.broadband_engine,
        denoise_amount=args.denoise_amount,
        allow_16bit_output=args.allow_16bit_output,
        preset=args.preset,
        eq_bands=eq_bands,
        dynamics=dynamics_given,
        comp_threshold=compressor.threshold_db,
        comp_ratio=compressor.ratio,
        comp_attack=compressor.attack_ms,
        comp_release=compressor.release_ms,
        comp_makeup=compressor.makeup_db,
        limiter_ceiling=limiter.ceiling_dbtp,
        limiter_lookahead=limiter.lookahead_ms,
        limiter_release=limiter.release_ms,
        target_lufs=args.target_lufs,
        tolerance=args.tolerance,
        true_peak=args.true_peak,
        lra=args.lra,
        normalise_mode=args.normalise_mode,
        album_mode=args.album_mode,
        target_mode=args.target_mode,
        target_peak=args.target_peak if args.target_peak is not None else -1.0,
        clear_logs=args.clear_logs and not args.no_clear_logs,
        parallel_run=args.parallel_run and not args.no_parallel_run,
        explicit=explicit,
    )
