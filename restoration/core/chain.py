"""Ordered restoration chains, diagnosis and saved chain presets.

A chain is a non-empty ordered tuple of :class:`Stage` values.  Each stage is
one of :data:`MODES` plus the settings that mode already uses; the single-mode
entry points remain and behave like a one-stage chain.  Every stage runs its
DSP on the rendered output of the stage before it, and its report carries the
measurements taken from the audio that stage returned.

Changed in 3.6.0: new chain model, pure :func:`diagnose` and named chain
presets under ``restoration_chain_presets`` (WP-3).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar

import numpy as np
import numpy.typing as npt
from pydub import AudioSegment

from audio_suite_shared import suite_config as _suite_config
from audio_suite_shared.audio_conversion import segment_to_numpy
from audio_suite_shared.exceptions import AudioConfigurationError

from .declipper import (
    DEFAULT_MAX_RUN_MS,
    DEFAULT_THRESHOLD,
    DeclipMetrics,
    declip_segment,
)
from .decrackle import (
    DEFAULT_MAX_WIDTH_MS,
    DEFAULT_RATIO,
    decrackle_segment,
    find_impulses,
)
from .dereverb import (
    DEFAULT_DECAY_DB,
    DEFAULT_MIN_RATIO_DB,
    DEFAULT_RT60_S,
    _late_decay_db,
    dereverb_segment,
    measure_dereverb_metrics,
    onset_samples,
)
from .metrics import RepairMetrics
from .wow_flutter import (
    DEFAULT_DRIFT_CENTS,
    measure_wow_metrics,
    wow_flutter_segment,
)

#: Config key under which named chains are persisted.
CHAIN_PRESETS_KEY: str = "restoration_chain_presets"

#: Modes in the order a chain should normally apply them.  ``MODES`` itself is
#: unchanged; this order is only the default recommendation of :func:`diagnose`.
RECOMMENDATION_ORDER: tuple[str, ...] = (
    "decrackle",
    "declip",
    "wowflutter",
    "dereverb",
)

#: The modes a stage may name.
CHAIN_MODES: tuple[str, ...] = ("declip", "decrackle", "wowflutter", "dereverb")


def _finite_positive(value: float) -> bool:
    """Return whether *value* is a finite number greater than zero."""
    return math.isfinite(value) and value > 0.0


@dataclass(frozen=True)
class Stage:
    """One ordered repair in a chain: its mode and that mode's settings.

    All settings are kept on every stage so a chain preset round-trips without
    losing a value.  Only the fields belonging to :attr:`mode` take part in
    validation and in the DSP call, matching the single-mode behaviour.

    Attributes:
        mode: One of ``declip``, ``decrackle``, ``wowflutter`` or ``dereverb``.
        threshold: Declip clipping threshold in ``(0, 1]``.
        max_run_ms: Declip maximum plateau width in milliseconds.
        crackle_ratio: De-crackle ratio above the local median.
        crackle_max_ms: De-crackle maximum click width in milliseconds.
        wow_drift_cents: Wow/flutter minimum drift in cents.
        dereverb_rt60: De-reverb assumed reverberation time in seconds.
    """

    mode: str = "declip"
    threshold: float = DEFAULT_THRESHOLD
    max_run_ms: int = DEFAULT_MAX_RUN_MS
    crackle_ratio: float = DEFAULT_RATIO
    crackle_max_ms: float = DEFAULT_MAX_WIDTH_MS
    wow_drift_cents: float = DEFAULT_DRIFT_CENTS
    dereverb_rt60: float = DEFAULT_RT60_S

    def __post_init__(self) -> None:
        """Validate the stage as soon as it is built."""
        self.validate()

    def validate(self) -> None:
        """Raise :class:`AudioConfigurationError` when the stage is invalid.

        Raises:
            AudioConfigurationError: If the mode is unknown or a setting the
                mode uses is outside its accepted range.
        """
        if self.mode not in CHAIN_MODES:
            raise AudioConfigurationError(f"unknown restoration mode {self.mode!r}")
        if self.mode == "declip":
            if not (math.isfinite(self.threshold) and 0.0 < self.threshold <= 1.0):
                raise AudioConfigurationError(
                    f"threshold must be in (0.0, 1.0], got {self.threshold}"
                )
            if isinstance(self.max_run_ms, bool) or not isinstance(
                self.max_run_ms, int
            ):
                raise AudioConfigurationError(
                    f"max_run_ms must be an integer, got {self.max_run_ms!r}"
                )
            if self.max_run_ms < 1:
                raise AudioConfigurationError(
                    f"max_run_ms must be >= 1, got {self.max_run_ms}"
                )
        elif self.mode == "decrackle":
            if not (math.isfinite(self.crackle_ratio) and self.crackle_ratio > 1.0):
                raise AudioConfigurationError(
                    f"crackle_ratio must be > 1.0, got {self.crackle_ratio}"
                )
            if not _finite_positive(self.crackle_max_ms):
                raise AudioConfigurationError(
                    f"crackle_max_ms must be > 0, got {self.crackle_max_ms}"
                )
        elif self.mode == "wowflutter":
            if not _finite_positive(self.wow_drift_cents):
                raise AudioConfigurationError(
                    f"wow_drift_cents must be > 0, got {self.wow_drift_cents}"
                )
        elif not _finite_positive(self.dereverb_rt60):
            raise AudioConfigurationError(
                f"dereverb_rt60 must be > 0, got {self.dereverb_rt60}"
            )

    @property
    def label(self) -> str:
        """Return a short one-line description for lists and reports."""
        if self.mode == "declip":
            return (
                f"declip (threshold {self.threshold:.2f}, width {self.max_run_ms} ms)"
            )
        if self.mode == "decrackle":
            return (
                f"decrackle (ratio {self.crackle_ratio:.1f}, "
                f"width {self.crackle_max_ms:.1f} ms)"
            )
        if self.mode == "wowflutter":
            return f"wowflutter (drift {self.wow_drift_cents:.1f} cents)"
        return f"dereverb (rt60 {self.dereverb_rt60:.1f} s)"

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable mapping of the stage."""
        return {
            "mode": self.mode,
            "threshold": self.threshold,
            "max_run_ms": self.max_run_ms,
            "crackle_ratio": self.crackle_ratio,
            "crackle_max_ms": self.crackle_max_ms,
            "wow_drift_cents": self.wow_drift_cents,
            "dereverb_rt60": self.dereverb_rt60,
        }


def stage_from_dict(raw: object) -> Stage:
    """Build and validate a :class:`Stage` from a stored mapping.

    Args:
        raw: Mapping with a ``mode`` and optional setting values.

    Returns:
        The validated stage.

    Raises:
        AudioConfigurationError: If the mapping is malformed or a value is not
            of the expected type or range.
    """
    if not isinstance(raw, dict):
        raise AudioConfigurationError("a stored chain stage must be an object")
    mode = raw.get("mode")
    if not isinstance(mode, str):
        raise AudioConfigurationError("a stored chain stage needs a string mode")
    numeric_keys: tuple[tuple[str, float], ...] = (
        ("threshold", DEFAULT_THRESHOLD),
        ("crackle_ratio", DEFAULT_RATIO),
        ("crackle_max_ms", DEFAULT_MAX_WIDTH_MS),
        ("wow_drift_cents", DEFAULT_DRIFT_CENTS),
        ("dereverb_rt60", DEFAULT_RT60_S),
    )
    values: dict[str, float] = {}
    for key, default in numeric_keys:
        value = raw.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise AudioConfigurationError(
                f"a stored chain stage setting {key!r} must be a number, got {value!r}"
            )
        number = float(value)
        if not math.isfinite(number):
            raise AudioConfigurationError(
                f"a stored chain stage setting {key!r} must be finite, got {value!r}"
            )
        values[key] = number
    max_run_raw = raw.get("max_run_ms", DEFAULT_MAX_RUN_MS)
    if isinstance(max_run_raw, bool) or not isinstance(max_run_raw, int):
        raise AudioConfigurationError(
            "a stored chain stage setting 'max_run_ms' must be an integer, "
            f"got {max_run_raw!r}"
        )
    return Stage(
        mode=mode,
        threshold=values["threshold"],
        max_run_ms=max_run_raw,
        crackle_ratio=values["crackle_ratio"],
        crackle_max_ms=values["crackle_max_ms"],
        wow_drift_cents=values["wow_drift_cents"],
        dereverb_rt60=values["dereverb_rt60"],
    )


def validate_chain(stages: Sequence[Stage]) -> tuple[Stage, ...]:
    """Validate an ordered chain and return it as an immutable tuple.

    Args:
        stages: The stages to validate.

    Returns:
        The validated tuple.

    Raises:
        AudioConfigurationError: If the chain is empty, holds anything other
            than a :class:`Stage`, or one stage is invalid.
    """
    chain = tuple(stages)
    if not chain:
        raise AudioConfigurationError("a restoration chain needs at least one stage")
    for index, stage in enumerate(chain, start=1):
        if not isinstance(stage, Stage):
            raise AudioConfigurationError(
                f"chain stage {index} is not a Stage: {stage!r}"
            )
        stage.validate()
    return chain


def parse_stage_names(raw: str | Sequence[str]) -> tuple[str, ...]:
    """Parse an ordered comma-separated stage name list.

    Args:
        raw: A string such as ``"declip,decrackle"``, or a sequence of names.

    Returns:
        The ordered mode names.

    Raises:
        AudioConfigurationError: If the list is empty, contains an empty name,
            or names an unknown mode.
    """
    if isinstance(raw, str):
        names = [part.strip() for part in raw.split(",")]
    else:
        names = [str(part).strip() for part in raw]
    if not names or any(not name for name in names):
        raise AudioConfigurationError("a restoration chain needs at least one stage")
    unknown = [name for name in names if name not in CHAIN_MODES]
    if unknown:
        raise AudioConfigurationError(
            f"unknown restoration mode {unknown[0]!r}; "
            f"expected one of {list(CHAIN_MODES)}"
        )
    return tuple(names)


def stages_from_names(
    raw: str | Sequence[str],
    *,
    threshold: float = DEFAULT_THRESHOLD,
    max_run_ms: int = DEFAULT_MAX_RUN_MS,
    crackle_ratio: float = DEFAULT_RATIO,
    crackle_max_ms: float = DEFAULT_MAX_WIDTH_MS,
    wow_drift_cents: float = DEFAULT_DRIFT_CENTS,
    dereverb_rt60: float = DEFAULT_RT60_S,
) -> tuple[Stage, ...]:
    """Build an ordered chain from mode names and the supplied settings.

    Each stage receives the settings for its own mode; the other modes'
    settings are kept on the stage for preset round-tripping but do not affect
    that stage's DSP call.

    Args:
        raw: Ordered mode names, as accepted by :func:`parse_stage_names`.
        threshold: Declip threshold for every declip stage.
        max_run_ms: Declip width for every declip stage.
        crackle_ratio: De-crackle ratio for every de-crackle stage.
        crackle_max_ms: De-crackle width for every de-crackle stage.
        wow_drift_cents: Wow/flutter threshold for every wow stage.
        dereverb_rt60: De-reverb time for every de-reverb stage.

    Returns:
        The validated stage tuple.
    """
    names = parse_stage_names(raw)
    stages = tuple(
        Stage(
            mode=name,
            threshold=threshold,
            max_run_ms=max_run_ms,
            crackle_ratio=crackle_ratio,
            crackle_max_ms=crackle_max_ms,
            wow_drift_cents=wow_drift_cents,
            dereverb_rt60=dereverb_rt60,
        )
        for name in names
    )
    return validate_chain(stages)


@dataclass(frozen=True)
class StageReport:
    """What one chain stage measured on the audio it returned.

    Attributes:
        position: One-based position of the stage in the chain.
        mode: The stage's mode.
        modified: Whether this stage changed the audio.
        action: Existing mode wording for a single stage, or the stage line.
        metrics: The measurements taken from the rendered audio, when the mode
            reports them.
    """

    position: int
    mode: str
    modified: bool
    action: str
    metrics: RepairMetrics | None = None

    def describe(self) -> str:
        """Return the stage's line with its position and mode."""
        return f"Stage {self.position} ({self.mode}): {self.action}"


@dataclass(frozen=True)
class ChainReport:
    """The total report for a chain, keeping each stage's measurements.

    Attributes:
        stages: One :class:`StageReport` per stage, in order.
    """

    stages: tuple[StageReport, ...]

    @property
    def was_modified(self) -> bool:
        """Return whether any stage modified the audio."""
        return any(stage.modified for stage in self.stages)

    @property
    def metrics(self) -> tuple[RepairMetrics, ...]:
        """Return every non-null stage measurement, in stage order."""
        return tuple(
            stage.metrics for stage in self.stages if stage.metrics is not None
        )

    def action_text(self) -> str:
        """Return the report line shown for a file.

        A one-stage chain keeps the single-mode wording exactly; a longer
        chain names each stage and its position so the report shows what ran
        and in what order.
        """
        if len(self.stages) == 1:
            return self.stages[0].action
        total = len(self.stages)
        return "; ".join(
            f"Stage {stage.position} of {total} ({stage.mode}): {stage.action}"
            for stage in self.stages
        )

    def stage_payloads(self) -> list[dict[str, Any]]:
        """Return a JSON-serialisable summary of every stage."""
        payloads: list[dict[str, Any]] = []
        for stage in self.stages:
            entry: dict[str, Any] = {
                "position": stage.position,
                "mode": stage.mode,
                "modified": stage.modified,
                "action": stage.action,
            }
            if stage.metrics is not None:
                entry["measured"] = stage.metrics.describe()
            payloads.append(entry)
        return payloads


StageCallback = Callable[[int, int, Stage], None]


def _run_stage(
    audio: AudioSegment, stage: Stage
) -> tuple[AudioSegment, bool, str, RepairMetrics | None]:
    """Run one stage and return its rendered audio, verdict, wording and metrics."""
    if stage.mode == "declip":
        declip_result = declip_segment(
            audio, threshold=stage.threshold, max_run_ms=stage.max_run_ms
        )
        declip_metrics = DeclipMetrics(
            runs_found=declip_result.runs_found,
            runs_skipped=declip_result.runs_skipped,
            restored_peak_db=declip_result.restored_peak_db,
        )
        if not declip_result.was_modified:
            if declip_result.runs_skipped:
                action = (
                    f"Clean - {declip_result.runs_skipped} plateau(s) need more "
                    "headroom than the file scale allows"
                )
            else:
                action = "Clean - no clipping found"
            return declip_result.audio, False, action, declip_metrics
        action = (
            f"Restored {declip_result.runs_found} clipped peak(s) - peak now "
            f"{declip_result.restored_peak_db:.1f} dBFS"
        )
        return declip_result.audio, True, action, declip_metrics

    if stage.mode == "decrackle":
        crackle_result = decrackle_segment(
            audio, ratio=stage.crackle_ratio, max_width_ms=stage.crackle_max_ms
        )
        crackle_metrics = crackle_result.metrics
        if not crackle_result.was_modified:
            if crackle_metrics is not None and crackle_metrics.impulses_before:
                action = (
                    f"Clean - {crackle_metrics.impulses_before} click(s) survived "
                    f"the repair ({crackle_metrics.describe()})"
                )
            else:
                action = "Clean - no click impulses found"
            return crackle_result.audio, False, action, crackle_metrics
        described = (
            crackle_metrics.describe() if crackle_metrics is not None else "measured"
        )
        return (
            crackle_result.audio,
            True,
            f"Removed clicks - {described}",
            crackle_metrics,
        )

    if stage.mode == "wowflutter":
        wow_result = wow_flutter_segment(audio, stage.wow_drift_cents)
        wow_metrics = wow_result.metrics
        if not wow_result.was_modified:
            if (
                wow_metrics is not None
                and wow_metrics.drift_cents_before >= stage.wow_drift_cents
            ):
                action = (
                    f"Clean - drift {wow_metrics.drift_cents_before:.1f} cents "
                    f"survived the correction ({wow_metrics.describe()})"
                )
            else:
                action = "Clean - no pitch drift above the threshold"
            return wow_result.audio, False, action, wow_metrics
        described = wow_metrics.describe() if wow_metrics is not None else "measured"
        return wow_result.audio, True, f"Corrected wow - {described}", wow_metrics

    reverb_result = dereverb_segment(audio, rt60_s=stage.dereverb_rt60)
    reverb_metrics = reverb_result.metrics
    if not reverb_result.was_modified:
        if reverb_metrics is not None:
            action = f"Clean - {reverb_metrics.describe()}"
        else:
            action = "Clean - nothing to measure"
        return reverb_result.audio, False, action, reverb_metrics
    described = reverb_metrics.describe() if reverb_metrics is not None else "measured"
    return reverb_result.audio, True, f"Reduced reverb - {described}", reverb_metrics


def apply_chain(
    audio: AudioSegment,
    stages: Sequence[Stage],
    *,
    on_stage: StageCallback | None = None,
) -> tuple[AudioSegment, ChainReport]:
    """Run *stages* in order on *audio* and measure every stage.

    The stages work on the audio returned by the previous stage, so changing
    the order changes the result.  A stage failure propagates before any
    caller writes the audio back.

    Args:
        audio: The decoded source audio.
        stages: The ordered chain to apply.
        on_stage: Optional callback ``(position, total, stage)`` called before
            each stage starts, used for progress labels.

    Returns:
        ``(rendered_audio, report)``.  When no stage modified the audio, the
        original segment is returned unchanged.
    """
    chain = validate_chain(stages)
    total = len(chain)
    current = audio
    reports: list[StageReport] = []
    for position, stage in enumerate(chain, start=1):
        if on_stage is not None:
            on_stage(position, total, stage)
        rendered, modified, action, metrics = _run_stage(current, stage)
        reports.append(
            StageReport(
                position=position,
                mode=stage.mode,
                modified=modified,
                action=action,
                metrics=metrics,
            )
        )
        current = rendered
    report = ChainReport(stages=tuple(reports))
    if not report.was_modified:
        return audio, report
    return current, report


def _round(value: float) -> float:
    """Round a measurement for a readable, JSON-safe report."""
    return round(float(value), 3)


@dataclass(frozen=True)
class DiagnosisFinding:
    """One measured indicator and whether its mode is recommended.

    Attributes:
        mode: The mode this finding is about.
        recommended: Whether this mode should be added to the chain.
        measured: The values measured on the audio, e.g. click count or drift.
    """

    mode: str
    recommended: bool
    measured: dict[str, float | int | bool]
    summary: str

    def describe(self) -> str:
        """Return one line with the measured values beside the verdict."""
        verdict = "recommended" if self.recommended else "not recommended"
        return f"{self.mode}: {verdict} - {self.summary}"


@dataclass(frozen=True)
class Diagnosis:
    """Pure diagnosis of one audio segment.

    Attributes:
        findings: One :class:`DiagnosisFinding` per mode, in recommendation
            order.
        recommended_stages: The stages to offer to the user, in the order
            :func:`diagnose` recommends them.
    """

    findings: tuple[DiagnosisFinding, ...]
    recommended_stages: tuple[Stage, ...]

    MODES: ClassVar[tuple[str, ...]] = RECOMMENDATION_ORDER

    def finding(self, mode: str) -> DiagnosisFinding:
        """Return the finding for *mode*.

        Args:
            mode: A restoration mode name.

        Returns:
            The matching finding.

        Raises:
            KeyError: If the diagnosis has no such finding.
        """
        for finding in self.findings:
            if finding.mode == mode:
                return finding
        raise KeyError(mode)

    @property
    def recommended_modes(self) -> tuple[str, ...]:
        """Return the recommended mode names in chain order."""
        return tuple(stage.mode for stage in self.recommended_stages)

    def describe(self) -> str:
        """Return a multi-line report with every measured value."""
        lines = ["Restoration diagnosis:"]
        lines.extend(f"  {finding.describe()}" for finding in self.findings)
        if self.recommended_stages:
            names = ", ".join(self.recommended_modes)
            lines.append(f"  Recommended chain: {names}")
        else:
            lines.append("  Recommended chain: none (no repair indicator found)")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable document for this diagnosis."""
        return {
            "recommended_stages": list(self.recommended_modes),
            "findings": {
                finding.mode: {
                    "recommended": finding.recommended,
                    "measured": dict(finding.measured),
                    "summary": finding.summary,
                }
                for finding in self.findings
            },
        }


def diagnose(
    audio: AudioSegment,
    *,
    threshold: float = DEFAULT_THRESHOLD,
    max_run_ms: int = DEFAULT_MAX_RUN_MS,
    ratio: float = DEFAULT_RATIO,
    max_width_ms: float = DEFAULT_MAX_WIDTH_MS,
    drift_cents: float = DEFAULT_DRIFT_CENTS,
    rt60_s: float = DEFAULT_RT60_S,
) -> Diagnosis:
    """Measure the indicators the modes gate on and recommend stages.

    The function is pure: it reads the decoded audio and calls the modes'
    measurement code in memory.  It writes nothing and never applies a stage
    to a file; the caller decides whether to accept the recommendations.

    Args:
        audio: The audio to diagnose.
        threshold: Declip threshold used to count clipped plateaus.
        max_run_ms: Declip width limit used to count restorable plateaus.
        ratio: De-crackle ratio used to count impulses.
        max_width_ms: De-crackle width limit used to count impulses.
        drift_cents: Wow/flutter threshold below which drift is left alone.
        rt60_s: De-reverb time carried by a recommended de-reverb stage.

    Returns:
        The findings and the recommended stages, with measured values.
    """
    decoded, sample_rate = segment_to_numpy(audio)
    samples: npt.NDArray[np.float64] = np.asarray(decoded, dtype=np.float64)
    if samples.ndim == 1:
        samples = samples[np.newaxis, :]

    findings_by_mode: dict[str, DiagnosisFinding] = {}

    declip_result = declip_segment(audio, threshold=threshold, max_run_ms=max_run_ms)
    clipped_total = declip_result.runs_found + declip_result.runs_skipped
    declip_recommended = declip_result.runs_found > 0
    findings_by_mode["declip"] = DiagnosisFinding(
        mode="declip",
        recommended=declip_recommended,
        measured={
            "clipped_plateaus": int(clipped_total),
            "restorable_plateaus": int(declip_result.runs_found),
            "skipped_plateaus": int(declip_result.runs_skipped),
            "restored_peak_dbfs": _round(declip_result.restored_peak_db),
        },
        summary=(
            f"{clipped_total} clipped plateau(s), {declip_result.runs_found} "
            f"restorable, peak {declip_result.restored_peak_db:.1f} dBFS"
        ),
    )

    impulse_positions = find_impulses(
        samples, sample_rate, ratio=ratio, max_width_ms=max_width_ms
    )
    impulse_count = len(impulse_positions)
    findings_by_mode["decrackle"] = DiagnosisFinding(
        mode="decrackle",
        recommended=impulse_count > 0,
        measured={"impulses": int(impulse_count)},
        summary=f"{impulse_count} impulse click(s)",
    )

    wow_metrics = measure_wow_metrics(samples, samples, sample_rate)
    drift_before = wow_metrics.drift_cents_before if wow_metrics is not None else 0.0
    findings_by_mode["wowflutter"] = DiagnosisFinding(
        mode="wowflutter",
        recommended=bool(wow_metrics is not None and drift_before >= drift_cents),
        measured={
            "drift_cents": _round(drift_before),
            "mean_hz": _round(
                wow_metrics.mean_hz_before if wow_metrics is not None else 0.0
            ),
            "threshold_cents": _round(drift_cents),
        },
        summary=(
            f"pitch drift {drift_before:.1f} cents (threshold {drift_cents:.1f} cents)"
        ),
    )

    mono = samples.mean(axis=0)
    onsets = onset_samples(mono, sample_rate)
    if onsets:
        reverb_metrics = measure_dereverb_metrics(mono, mono, sample_rate)
        late_early = reverb_metrics.late_early_before_db
        tilt = reverb_metrics.tilt_before_db
        decay = _late_decay_db(mono, onsets, sample_rate)
        reverb_recommended = (
            late_early >= DEFAULT_MIN_RATIO_DB and decay <= DEFAULT_DECAY_DB
        )
        reverb_measured: dict[str, float | int | bool] = {
            "onsets": int(len(onsets)),
            "late_early_db": _round(late_early),
            "decay_db": _round(decay),
            "tilt_db_per_octave": _round(tilt),
        }
        reverb_summary = (
            f"late/early {late_early:.1f} dB, decay {decay:.1f} dB, "
            f"tilt {tilt:.2f} dB/oct"
        )
    else:
        reverb_recommended = False
        reverb_measured = {
            "onsets": 0,
            "late_early_db": _round(-120.0),
            "decay_db": _round(0.0),
            "tilt_db_per_octave": _round(0.0),
        }
        reverb_summary = "no attacks to measure; late/early -120.0 dB"
    findings_by_mode["dereverb"] = DiagnosisFinding(
        mode="dereverb",
        recommended=bool(reverb_recommended),
        measured=reverb_measured,
        summary=reverb_summary,
    )

    findings = tuple(findings_by_mode[mode] for mode in RECOMMENDATION_ORDER)
    recommended = tuple(
        Stage(
            mode=finding.mode,
            threshold=threshold,
            max_run_ms=max_run_ms,
            crackle_ratio=ratio,
            crackle_max_ms=max_width_ms,
            wow_drift_cents=drift_cents,
            dereverb_rt60=rt60_s,
        )
        for finding in findings
        if finding.recommended
    )
    return Diagnosis(findings=findings, recommended_stages=recommended)


def _chain_presets() -> dict[str, Any]:
    """Return the stored chain presets mapping, tolerating a bad shape."""
    raw = _suite_config.load_value(CHAIN_PRESETS_KEY, {})
    return dict(raw) if isinstance(raw, dict) else {}


def list_chain_presets() -> list[str]:
    """Return the saved chain preset names, sorted."""
    return sorted(str(name) for name in _chain_presets())


def load_chain_preset(name: str) -> tuple[Stage, ...] | None:
    """Load and validate a named chain preset.

    Args:
        name: The saved preset name.

    Returns:
        The validated chain, or ``None`` when the name is unknown.

    Raises:
        AudioConfigurationError: If the stored preset is malformed.
    """
    preset = _chain_presets().get(name)
    if preset is None:
        return None
    if not isinstance(preset, list):
        raise AudioConfigurationError(
            f"stored chain preset {name!r} is not a list of stages"
        )
    return validate_chain(tuple(stage_from_dict(item) for item in preset))


def save_chain_preset(name: str, stages: Sequence[Stage]) -> None:
    """Persist an ordered chain under *name* in ``restoration_chain_presets``.

    Args:
        name: Non-empty preset name.
        stages: The chain to save; validated before writing.

    Raises:
        AudioConfigurationError: If the name is blank or the chain is invalid.
    """
    cleaned = name.strip()
    if not cleaned:
        raise AudioConfigurationError("a chain preset needs a name")
    chain = validate_chain(stages)
    presets = _chain_presets()
    presets[cleaned] = [stage.to_dict() for stage in chain]
    _suite_config.save_value(CHAIN_PRESETS_KEY, presets)


def delete_chain_preset(name: str) -> None:
    """Delete a saved chain preset by name, ignoring an unknown name."""
    presets = _chain_presets()
    if presets.pop(name, None) is not None:
        _suite_config.save_value(CHAIN_PRESETS_KEY, presets)
