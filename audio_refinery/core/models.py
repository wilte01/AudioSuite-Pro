"""
core/models.py
Data classes for the Audio Refinery pipeline.

Each stage carries its own parameter dataclass so the pipeline can pass
exactly the right settings to each tool's processing function without any
coupling to the individual tools' internal models.

Changed in 1.1.0: extended EnhanceParams with the five Sprint 1
effect toggles plus karaoke_strength (kept field-parity with the
shared and enhancer classes).

Changed in 2.6.0 (U-04): ``NormaliseParams`` carries the standalone Audio
Normalizer's whole delivery set — true-peak ceiling, LRA target and the
lossless MP3 path — and defaults to the tool's -14 LUFS target, because the
standalone window that used to hold the -16 default is gone.

Changed in 2.3.1: carries this window's change for its module (see
CHANGELOG.md and TECHNICAL_CHANGELOG.md).

Changed in 2.5.0: ``NormaliseParams.album_mode`` (F-E1) selects album
loudness: one gain measured across the whole folder instead of a per-file
measurement.  ``TrimParams`` gains its exact-range fields (F-E3): a millisecond
span to keep, and the choice between a sample-accurate re-encode and a
frame-accurate stream copy.

Changed in 2.6.0 (F-E2): ``NormaliseParams.target_mode`` and
``target_peak_dbtp`` add a true-peak target beside the LUFS one.  ``mode`` is a
different question - *how* the gain is applied - and is left untouched.

Changed in 2.7.0 (F-S1): ``StageConfig`` gains the parametric EQ stage - an
``eq`` enable flag and an ``eq_params`` :class:`EqSettings` rack - so a run can
shape tone with bands the fixed enhancement shelves cannot express.

Changed in 3.0.0: ``StageConfig.plugins`` carries the run's VST3/AU chain (F-M1).
``None`` and an empty chain both mean no plugin stage, so every run, preset and
argument list written before 3.0.0 describes exactly the pipeline it did.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from audio_suite_shared.dsp_dynamics import (
    CompressorSettings,
    LimiterSettings,
)
from audio_suite_shared.dsp_eq import EqSettings
from audio_suite_shared.plugin_host.chain import PluginChain
from noise_reduction.core.models import NoiseReductionParams

logger = logging.getLogger(__name__)

# ── Stage enable/disable + per-stage params ───────────────────────────────────


@dataclass
class DeclickParams:
    """Parameters for declick processing stage."""

    sensitivity: float = 0.31  # (0.0, 0.40] — lower = more aggressive
    # NOTE: default changed from 0.1 to 0.31 to match pop_click_remover's
    # corrected default after a threshold-direction bug was fixed there.
    # 0.31 reproduces the effective detection behaviour of the old 0.1
    # default; it was not independently re-tuned.
    max_width_ms: int = 2  # maximum defect width to repair


#: The two things the Trim stage can cut by: detected silence, or a range the
#: user names in milliseconds.  Kept here so the CLI, the GUI, the settings
#: loader and the stage engine all validate against one list.
TRIM_MODES: tuple[str, ...] = ("silence", "exact")

#: The mode that reads ``start_ms``/``end_ms``/``duration_ms``.
EXACT_TRIM_MODE = "exact"


@dataclass
class TrimParams:
    """Parameters for the trimming stage.

    ``mode == "silence"`` (the default) trims detected leading/trailing
    silence and ignores the range fields, which is the stage's behaviour before
    F-E3.  ``mode == "exact"`` keeps the configured millisecond span instead:
    ``start_ms`` defaults to 0, and exactly one of ``end_ms``/``duration_ms``
    must be set.  ``copy_mode`` copies the source's frames rather than
    re-encoding them (frame-accurate, not sample-accurate).
    """

    threshold: int = -50  # silence threshold dBFS
    apply_fade: bool = False
    fade_in_ms: int = 500
    fade_out_ms: int = 1000
    mode: str = "silence"
    start_ms: int | None = None
    end_ms: int | None = None
    duration_ms: int | None = None
    copy_mode: bool = False


@dataclass
class EnhanceParams:
    """Parameters for audio enhancement stage."""

    preset: str = "Moderate"  # Mild | Moderate | Aggressive | Custom
    noise_gate_threshold_db: float = -65.0
    compressor_threshold_db: float = -22.0
    compressor_ratio: float = 3.5
    compressor_attack_ms: float = 8.0
    compressor_release_ms: float = 120.0
    low_shelf_gain_db: float = 2.5
    low_shelf_freq_hz: float = 100.0
    presence_gain_db: float = 2.5
    presence_freq_hz: float = 3500.0
    high_shelf_gain_db: float = 4.0
    high_shelf_freq_hz: float = 7000.0
    output_gain_db: float = 0.0
    limiter_threshold_db: float = -0.5
    # Effects (Sprint 1, Item 1.2). All default off so presets and the
    # existing chain output are unchanged unless a caller opts in.
    reverse: bool = False
    karaoke: bool = False
    karaoke_strength: float = 1.0
    phaser: bool = False
    flanger: bool = False
    chorus: bool = False


#: The two normalisation strategies: an FFmpeg loudnorm re-encode, or the
#: lossless MP3 path that rewrites the frame ``global_gain`` in place.  Kept
#: here rather than in a tool package so the CLI, the settings loader and the
#: stage validator cannot drift apart.
NORMALISATION_MODES: tuple[str, ...] = ("normalise", "lossless")

#: What the Normalise stage targets: integrated loudness in LUFS, or the true
#: peak in dBTP (F-E2).  Declared once so the CLI, the settings loader and the
#: setup panel cannot disagree about the vocabulary.  This is a different
#: question from :data:`NORMALISATION_MODES`, which says *how* a gain is
#: applied.
NORMALISATION_TARGET_MODES: tuple[str, ...] = ("lufs", "peak")


@dataclass
class NormaliseParams:
    """Parameters for loudness normalisation stage.

    ``true_peak`` and ``lra`` are the loudnorm delivery targets the standalone
    Audio Normalizer carried (U-04); without a window to open, they have to be
    settable here or a file normalised by the pipeline could never honour a
    ceiling.  ``mode`` selects the strategy: ``"lossless"`` rewrites an MP3's
    ``global_gain`` in place instead of re-encoding it, and falls back to the
    re-encode for every other format.
    """

    target_lufs: float = -14.0
    tolerance: float = 0.5
    true_peak: float = -1.5
    lra: float = 11.0
    mode: str = "normalise"
    #: Album mode (F-E1): measure the folder as one signal and apply that single
    #: gain to every track.  Off by default, which keeps per-file normalisation
    #: exactly as it was for anyone who does not ask for it.
    album_mode: bool = False
    #: How far, in LU, a track may end up from the album target before the run
    #: names it (F-S5).  An album is not meant to be flat, so the window flags
    #: the outlier rather than the spread; it decides the caveat only, never a
    #: track's gain.
    album_deviation_lu: float = 3.0
    #: Peak target mode (F-E2): ``"peak"`` measures the file's true peak and
    #: applies a static gain that lands it on ``target_peak_dbtp``, instead of
    #: measuring integrated loudness.  ``"lufs"`` is every existing run.
    target_mode: str = "lufs"
    target_peak_dbtp: float = -1.0


@dataclass
class StageConfig:
    """Which stages are active and their parameters."""

    declick: bool = True
    trim: bool = True
    enhance: bool = True
    normalise: bool = True
    reduce_noise: bool = False
    # Changed in 2.7.0: the parametric EQ rack is its own stage (F-S1); it is
    # off by default so every existing preset and run is unchanged.
    eq: bool = False
    # Changed in 2.7.0: the dynamics stage (F-S2), off by default for the
    # same reason.
    dynamics: bool = False
    dry_run: bool = False

    declick_params: DeclickParams = field(default_factory=DeclickParams)
    trim_params: TrimParams = field(default_factory=TrimParams)
    enhance_params: EnhanceParams = field(default_factory=EnhanceParams)
    normalise_params: NormaliseParams = field(default_factory=NormaliseParams)
    noise_reduction_params: NoiseReductionParams = field(
        default_factory=NoiseReductionParams
    )
    eq_params: EqSettings = field(default_factory=EqSettings)
    compressor_params: CompressorSettings = field(default_factory=CompressorSettings)
    limiter_params: LimiterSettings = field(default_factory=LimiterSettings)
    #: Changed in 2.9.0: the stages whose parameters Best Audio measures per
    #: file.  Empty by default, so every run, preset, argument list and output
    #: byte is unchanged for a user who does not ask for the automation.  This
    #: is the one stored representation: the bulk control and ``--best-audio``
    #: both resolve to it (D-02).
    auto_stages: tuple[str, ...] = ()
    #: Changed in 3.0.0: the plugin chain the run renders through (F-M1).  The
    #: stage is on when the chain holds at least one slot; a slot's own bypass
    #: switch decides whether that plugin runs.  ``None`` is the default, so a
    #: preset written before 3.0.0 keeps describing a plugin-free run.
    plugins: PluginChain | None = None

    def __post_init__(self) -> None:
        """Keep ``auto_stages`` valid whatever built the config."""
        self.auto_stages = normalise_auto_stages(self.auto_stages)


#: (``StageConfig`` field, ``--stages`` name) pairs for the pipeline's toggles.
#:
#: One declaration: ``master_driver.runner.arg_builder.build_refinery_args``
#: emits this list, both windows' "at least one stage" guard asks
#: :func:`has_active_stage`, and the Master Driver's Refine-tab select-all
#: iterates it. Before the F-S1 follow-up each guard carried its own copy of the
#: five original fields, so an EQ-only selection was refused as "no stages".
REFINERY_STAGES: tuple[tuple[str, str], ...] = (
    ("declick", "declick"),
    ("trim", "trim"),
    ("enhance", "enhance"),
    ("normalise", "normalise"),
    ("reduce_noise", "reduce_noise"),
    ("eq", "eq"),
    ("dynamics", "dynamics"),
)


#: The stages whose parameters Best Audio may measure (2.9.0).  Declared once,
#: so the settings loader, both CLIs, the Driver and the setup panel cannot
#: disagree about which stages auto can be ticked on.
#:
#: ``normalise`` is deliberately absent: its numbers are delivery choices (a
#: LUFS target, a true-peak ceiling), not measurements of the file.
AUTO_STAGES: tuple[str, ...] = (
    "declick",
    "trim",
    "reduce_noise",
    "eq",
    "dynamics",
    "enhance",
)


def normalise_auto_stages(names: Any) -> tuple[str, ...]:
    """Validate and order a Best Audio stage selection.

    Args:
        names: Any iterable of stage names; ``None`` reads as empty.

    Returns:
        The known names, de-duplicated, in :data:`AUTO_STAGES` order.  An
        unknown name is logged at WARNING and dropped - a settings file from a
        later build must not make the whole document unreadable.
    """
    if names is None:
        return ()
    if isinstance(names, str):
        names = [names]
    requested = {str(name).strip().lower() for name in names}
    unknown = requested - set(AUTO_STAGES)
    for name in sorted(unknown):
        logger.warning("Unknown Best Audio stage %r - ignoring it", name)
    return tuple(stage for stage in AUTO_STAGES if stage in requested)


def resolve_auto_stages(
    names: Iterable[str] | None, best_audio: bool
) -> tuple[str, ...]:
    """Resolve the two Best Audio flags to the one list a run reads.

    Both CLIs ask this one function, so ``--best-audio`` and ``--auto-stage``
    cannot mean different things on the GUI launch path and the command line.

    Args:
        names: The ``--auto-stage`` names, when the command gave any.
        best_audio: The ``--best-audio`` switch.

    Returns:
        The explicit list when there is one - it is the narrower statement and
        wins - otherwise all six stages when the bulk flag asked for them,
        otherwise an empty tuple, which is a manual run.
    """
    if names:
        return normalise_auto_stages(names)
    return tuple(AUTO_STAGES) if best_audio else ()


def has_active_stage(config: StageConfig) -> bool:
    """Return whether *config* enables at least one stage the pipeline runs.

    Args:
        config: The stage toggles a run would use.

    Returns:
        ``True`` when any field named in :data:`REFINERY_STAGES` is set, or the
        config carries a non-empty plugin chain.  The chain is deliberately not
        in :data:`REFINERY_STAGES`: it is not a boolean toggle (a preset-driven
        stage), and every surface that enumerates the toggles expects one.
    """
    return any(getattr(config, field) for field, _ in REFINERY_STAGES) or bool(
        getattr(config, "plugins", None)
    )


# ── Job status ────────────────────────────────────────────────────────────────


class FileStatus(str, Enum):
    """File processing status values."""

    PENDING = "Pending"
    PROCESSING = "Processing"
    DONE = "Done"
    SKIPPED = "Skipped"  # already in completion registry
    ERROR = "Error"


@dataclass(frozen=True)
class StageMetrics:
    """Detailed before/after measurements for a pipeline stage."""

    stage: str
    before_values: dict[str, Any] = field(default_factory=dict)
    after_values: dict[str, Any] = field(default_factory=dict)
    processing_time: float = 0.0
    modifications_made: int = 0

    def get_change(self, metric: str) -> Optional[float]:
        """Calculate the change in a metric (after - before)."""
        if metric in self.before_values and metric in self.after_values:
            before = self.before_values[metric]
            after = self.after_values[metric]
            if isinstance(before, (int, float)) and isinstance(after, (int, float)):
                return float(after) - float(before)
        return None


@dataclass(frozen=True)
class StageResult:
    """Outcome of a single stage for one file."""

    stage: str
    status: FileStatus = FileStatus.DONE
    message: str = ""
    metrics: Optional[StageMetrics] = None


@dataclass
class FileResult:
    """Full pipeline outcome for one file."""

    path: Path
    status: FileStatus = FileStatus.PENDING
    stages: list[StageResult] = field(default_factory=list)
    error: Optional[str] = None
    was_modified: bool = False
    total_processing_time: float = 0.0
    #: Changed in 2.9.0: this file's Best Audio plan, when the run asked for
    #: one.  Typed loosely to keep the models module free of a decision-layer
    #: import; it is a ``best_audio.BestAudioPlan`` at run time.  The batch
    #: runner reads it for the decisions CSV.
    best_audio: Any = None

    def add_stage(
        self,
        stage: str,
        status: FileStatus,
        message: str = "",
        metrics: Optional[StageMetrics] = None,
    ) -> None:
        """Add a stage result with optional metrics."""
        self.stages.append(
            StageResult(stage=stage, status=status, message=message, metrics=metrics)
        )

    def get_stage_metrics(self, stage: str) -> Optional[StageMetrics]:
        """Get metrics for a specific stage."""
        for stage_result in self.stages:
            if stage_result.stage == stage:
                return stage_result.metrics
        return None
