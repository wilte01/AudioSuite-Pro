"""The restoration batch: the shared in-place workflow with a mode's DSP plugged in.

The discover/temp-file/write/undo/cleanup sequence is
``BaseFileProcessor.run_inplace_dsp_batch`` and
``process_audio_file_inplace``; this module supplies only the DSP adapter and
its report wording.  That is what gives the tool the suite's guarantees for
free: the source is never opened for writing until the final copy-back, tags are
preserved, a live write records a byte-level undo snapshot, and — the one this
repair depends on — **a file with nothing to repair is skipped and never
rewritten**, so a clean file's bytes are untouched.

Changed in 3.2.0: every mode forwards the caller's ``recursive`` scope to
shared discovery, so a batch can repair a library's sub-folders.

Changed in 2.3.0: new declip tool (backlog F-08a): peak reconstruction over the shared
in-place workflow.
Changed in 2.9.0: the run's processor is ``DeclipProcessor``, a named default-
constructible subclass rather than a bare ``BaseFileProcessor``, so the window's
worker grid and the processor it drives are checked against one class (D34).

Changed in 3.0.0: the tool gains ``--mode decrackle``: ``run_decrackling`` and
``run_restoration`` drive the click repair through the same workflow, and the
per-file line quotes the impulse metrics measured on the audio it wrote
(F-M4 order #6).
Changed in 3.0.0: the tool gains ``--mode wowflutter``: ``run_wow_correction``
drives the pitch-drift repair the same way and quotes the drift measured on
the audio it wrote (F-M4 order #7).
Changed in 3.0.0: the tool gains ``--mode dereverb``: ``run_dereverb`` drives
the decay-ratio repair the same way and quotes the late/early ratio, tilt and
pre-echo measured on the audio it wrote (F-M4 order #8).
Changed in 3.6.0: ordered chains run through the same shared in-place workflow,
``run_restoration`` treats a single mode as a one-stage chain, and
``diagnose_directory`` reads a folder without writing (WP-3).
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from queue import Queue
from typing import Any

from pydub import AudioSegment

from audio_suite_shared.exceptions import handle_audio_errors
from audio_suite_shared.file_processor_base import (
    BaseFileProcessor,
    InplaceDspResult,
)
from audio_suite_shared.inplace_workflow import report_substage
from audio_suite_shared.tag_helper import SUPPORTED_EXTENSIONS

from .chain import (
    Diagnosis,
    Stage,
    apply_chain,
    diagnose,
    stages_from_names,
    validate_chain,
)
from .declipper import DEFAULT_MAX_RUN_MS, DEFAULT_THRESHOLD, declip_segment
from .decrackle import DEFAULT_MAX_WIDTH_MS, DEFAULT_RATIO, decrackle_segment
from .dereverb import DEFAULT_RT60_S, dereverb_segment
from .wow_flutter import DEFAULT_DRIFT_CENTS, wow_flutter_segment

logger = logging.getLogger(__name__)

#: Progress label shown while the DSP runs.
DSP_LABEL = "Reconstructing peaks"

#: Undo operation recorded for a live write.
TAG_OPERATION = "declip_edit"

#: Progress label and undo tag for the de-crackle mode.
DECRACKLE_DSP_LABEL = "Removing clicks"
DECRACKLE_OPERATION = "decrackle_edit"

#: Progress label and undo tag for the wow/flutter mode.
WOW_DSP_LABEL = "Correcting wow"
WOW_OPERATION = "wowflutter_edit"

#: Progress label and undo tag for the de-reverb mode.
DEREVERB_DSP_LABEL = "Removing reverb"
DEREVERB_OPERATION = "dereverb_edit"

#: Progress label and undo tag for a multi-stage chain.
CHAIN_DSP_LABEL = "Restoring chain"
CHAIN_OPERATION = "restoration_chain_edit"

#: Undo operation recorded for each single-stage mode.
_OPERATION_BY_MODE: dict[str, str] = {
    "declip": TAG_OPERATION,
    "decrackle": DECRACKLE_OPERATION,
    "wowflutter": WOW_OPERATION,
    "dereverb": DEREVERB_OPERATION,
}

#: The modes ``--mode`` accepts.
MODES: tuple[str, ...] = ("declip", "decrackle", "wowflutter", "dereverb")


def operation_for_stages(stages: Sequence[Stage]) -> str:
    """Return the undo operation tag for a one-stage or multi-stage run."""
    if len(stages) == 1:
        return _OPERATION_BY_MODE.get(stages[0].mode, TAG_OPERATION)
    return CHAIN_OPERATION


class _HeadlessSlot:
    """Stand-in for a worker-slot label when no window is drawing one.

    The in-place workflow writes progress into a per-worker ``StringVar``; a
    CLI or programmatic run has no widget to write, and the workflow only needs
    an object with ``set``/``get``.
    """

    def set(self, value: str) -> None:
        """Discard the label.

        Args:
            value: The label the workflow would have shown.
        """
        del value

    def get(self) -> str:
        """Return an empty label.

        Returns:
            The empty string.
        """
        return ""


class DeclipProcessor(BaseFileProcessor):
    """The shared in-place workflow configured for declipping.

    Restoration is the one suite tool that runs ``BaseFileProcessor`` itself
    rather than a subclass of it; naming the configuration gives the window's
    worker grid and the processor it drives one class to agree on, which is
    what ``tests/test_slot_grid_consistency.py`` reads for a tool-owned grid.
    """

    def __init__(self, max_workers: int | None = None) -> None:
        """Build the processor the declip batch runs on.

        Args:
            max_workers: Worker count; ``None`` resolves the suite's default.
        """
        super().__init__(max_workers=max_workers, operation_type="declip")


class DecrackleProcessor(BaseFileProcessor):
    """The shared in-place workflow configured for de-crackle."""

    def __init__(self, max_workers: int | None = None) -> None:
        """Build the processor the de-crackle batch runs on.

        Args:
            max_workers: Worker count; ``None`` resolves the suite's default.
        """
        super().__init__(max_workers=max_workers, operation_type="decrackle")


def _build_processor() -> BaseFileProcessor:
    return DeclipProcessor()


def _build_decrackle_processor() -> BaseFileProcessor:
    return DecrackleProcessor()


class WowFlutterProcessor(BaseFileProcessor):
    """The shared in-place workflow configured for wow/flutter correction."""

    def __init__(self, max_workers: int | None = None) -> None:
        """Build the processor the wow/flutter batch runs on.

        Args:
            max_workers: Worker count; ``None`` resolves the suite's default.
        """
        super().__init__(max_workers=max_workers, operation_type="wowflutter")


def _build_wow_processor() -> BaseFileProcessor:
    return WowFlutterProcessor()


class DereverbProcessor(BaseFileProcessor):
    """The shared in-place workflow configured for de-reverb."""

    def __init__(self, max_workers: int | None = None) -> None:
        """Build the processor the de-reverb batch runs on.

        Args:
            max_workers: Worker count; ``None`` resolves the suite's default.
        """
        super().__init__(max_workers=max_workers, operation_type="dereverb")


def _build_dereverb_processor() -> BaseFileProcessor:
    return DereverbProcessor()


def _resolve_pool(
    processor: BaseFileProcessor,
    slot_vars: list[Any] | None,
    slot_queue: Queue[int] | None,
) -> tuple[list[Any], Queue[int]]:
    """Return a usable slot pool for *processor*.

    A worker takes its index from ``slot_queue`` and blocks until one is free,
    so an empty queue deadlocks the batch instead of failing it -- which is
    exactly what happened the first time this ran without a window.  The pool
    is therefore built here whenever the caller supplies neither, sized to the
    processor's worker count (the number of indices ``process_batch`` hands
    out).

    Args:
        processor: The processor whose ``max_workers`` sizes the pool.
        slot_vars: Per-worker status labels, or ``None`` for headless stubs.
        slot_queue: Preloaded slot indices, or ``None`` to derive them.

    Returns:
        ``(slot_vars, slot_queue)``, both non-empty.
    """
    pool: list[Any] = (
        list(slot_vars)
        if slot_vars is not None
        else [_HeadlessSlot() for _ in range(processor.max_workers)]
    )
    queue: Queue[int] = slot_queue if slot_queue is not None else Queue()
    if slot_queue is None:
        for index in range(len(pool)):
            queue.put(index)
    return pool, queue


def _make_dsp(
    threshold: float, max_run_ms: int
) -> Callable[[AudioSegment], InplaceDspResult]:
    """Adapt the declip DSP to the shared in-place workflow.

    Args:
        threshold: Fraction of the file's own peak a sample must reach to be a
            clipping candidate.
        max_run_ms: Longest plateau the repair may reconstruct.

    Returns:
        The callable the shared workflow invokes with the decoded segment.
    """

    def _run_dsp(audio: AudioSegment) -> InplaceDspResult:
        result = declip_segment(audio, threshold=threshold, max_run_ms=max_run_ms)
        if not result.was_modified:
            if result.runs_skipped:
                action = (
                    f"Clean - {result.runs_skipped} plateau(s) need more headroom "
                    "than the file scale allows"
                )
            else:
                action = "Clean - no clipping found"
            return InplaceDspResult(
                audio=result.audio, was_modified=False, action=action
            )
        return InplaceDspResult(
            audio=result.audio,
            was_modified=True,
            action=(
                f"Restored {result.runs_found} clipped peak(s) - peak now "
                f"{result.restored_peak_db:.1f} dBFS"
            ),
            repaired_suffix=" - Repaired",
        )

    return _run_dsp


def _make_decrackle_dsp(
    ratio: float, max_width_ms: float
) -> Callable[[AudioSegment], InplaceDspResult]:
    """Adapt the de-crackle DSP to the shared in-place workflow.

    The action line quotes :meth:`ImpulseMetrics.describe`, measured on the
    segment the DSP returns; a file whose repair did not beat its source is
    reported as clean with the count that survived, so the batch never claims a
    repair it cannot show.

    Args:
        ratio: How far above the local median a sample must sit, as a ratio.
        max_width_ms: Longest run that is still a click, in milliseconds.

    Returns:
        The callable the shared workflow invokes with the decoded segment.
    """

    def _run_dsp(audio: AudioSegment) -> InplaceDspResult:
        result = decrackle_segment(audio, ratio=ratio, max_width_ms=max_width_ms)
        metrics = result.metrics
        if not result.was_modified:
            if metrics is not None and metrics.impulses_before:
                action = (
                    f"Clean - {metrics.impulses_before} click(s) survived the "
                    f"repair ({metrics.describe()})"
                )
            else:
                action = "Clean - no click impulses found"
            return InplaceDspResult(
                audio=result.audio, was_modified=False, action=action
            )
        described = metrics.describe() if metrics is not None else "measured"
        return InplaceDspResult(
            audio=result.audio,
            was_modified=True,
            action=f"Removed clicks - {described}",
            repaired_suffix=" - Repaired",
        )

    return _run_dsp


def process_single_decrackle_file(
    name: str,
    dir_path: str,
    is_dry_run: bool,
    ratio: float,
    max_width_ms: float,
    temp_dir: str,
    slot_vars: list[Any],
    slot_queue: Queue[int],
    lock: threading.Lock,
    on_progress: Callable[..., None],
) -> None:
    """Process one file through the shared in-place workflow, de-crackling it.

    Args:
        name: Filename (basename only) of the audio file.
        dir_path: Directory containing *name*.
        is_dry_run: When True, measure the repair but never write audio back.
        ratio: How far above the local median a sample must sit, as a ratio.
        max_width_ms: Longest run that is still a click, in milliseconds.
        temp_dir: Shared temporary directory for this batch.
        slot_vars: Per-worker status label variables.
        slot_queue: Pool of available slot indices.
        lock: Serialises writes to shared counters and *on_progress*.
        on_progress: Inner progress callback ``(status, display_text, log_text)``.
    """
    _build_decrackle_processor().process_audio_file_inplace(
        name,
        dir_path,
        temp_dir,
        slot_vars,
        slot_queue,
        lock,
        on_progress,
        run_dsp=_make_decrackle_dsp(ratio, max_width_ms),
        dsp_label=DECRACKLE_DSP_LABEL,
        tag_operation=DECRACKLE_OPERATION,
        is_dry_run=is_dry_run,
    )


def _make_wow_dsp(
    drift_cents: float,
) -> Callable[[AudioSegment], InplaceDspResult]:
    """Adapt the wow/flutter DSP to the shared in-place workflow.

    The action line quotes :meth:`WowFlutterMetrics.describe`, measured on the
    segment the DSP returns; a file whose correction did not reduce its drift is
    reported as clean with the drift it measured, so the batch never claims a
    repair it cannot show.

    Args:
        drift_cents: Drift below which a file is left untouched, in cents.

    Returns:
        The callable the shared workflow invokes with the decoded segment.
    """

    def _run_dsp(audio: AudioSegment) -> InplaceDspResult:
        result = wow_flutter_segment(audio, drift_cents)
        metrics = result.metrics
        if not result.was_modified:
            if metrics is not None and metrics.drift_cents_before >= drift_cents:
                action = (
                    f"Clean - drift {metrics.drift_cents_before:.1f} cents "
                    f"survived the correction ({metrics.describe()})"
                )
            else:
                action = "Clean - no pitch drift above the threshold"
            return InplaceDspResult(
                audio=result.audio, was_modified=False, action=action
            )
        described = metrics.describe() if metrics is not None else "measured"
        return InplaceDspResult(
            audio=result.audio,
            was_modified=True,
            action=f"Corrected wow - {described}",
            repaired_suffix=" - Repaired",
        )

    return _run_dsp


def process_single_wow_file(
    name: str,
    dir_path: str,
    is_dry_run: bool,
    drift_cents: float,
    temp_dir: str,
    slot_vars: list[Any],
    slot_queue: Queue[int],
    lock: threading.Lock,
    on_progress: Callable[..., None],
) -> None:
    """Process one file through the shared in-place workflow, correcting wow.

    Args:
        name: Filename (basename only) of the audio file.
        dir_path: Directory containing *name*.
        is_dry_run: When True, measure the correction but never write audio back.
        drift_cents: Drift below which a file is left untouched, in cents.
        temp_dir: Shared temporary directory for this batch.
        slot_vars: Per-worker status label variables.
        slot_queue: Pool of available slot indices.
        lock: Serialises writes to shared counters and *on_progress*.
        on_progress: Inner progress callback ``(status, display_text, log_text)``.
    """
    _build_wow_processor().process_audio_file_inplace(
        name,
        dir_path,
        temp_dir,
        slot_vars,
        slot_queue,
        lock,
        on_progress,
        run_dsp=_make_wow_dsp(drift_cents),
        dsp_label=WOW_DSP_LABEL,
        tag_operation=WOW_OPERATION,
        is_dry_run=is_dry_run,
    )


def _make_dereverb_dsp(
    rt60_s: float,
) -> Callable[[AudioSegment], InplaceDspResult]:
    """Adapt the de-reverb DSP to the shared in-place workflow.

    The action line quotes :meth:`DereverbMetrics.describe`, measured on the
    segment the DSP returns; a file the mode left alone is reported as clean
    with the ratio it measured, so the batch never claims a repair it cannot
    show.

    Args:
        rt60_s: The reverberation time the correction assumes, in seconds.

    Returns:
        The callable the shared workflow invokes with the decoded segment.
    """

    def _run_dsp(audio: AudioSegment) -> InplaceDspResult:
        result = dereverb_segment(audio, rt60_s=rt60_s)
        metrics = result.metrics
        if not result.was_modified:
            if metrics is not None:
                action = f"Clean - {metrics.describe()}"
            else:
                action = "Clean - nothing to measure"
            return InplaceDspResult(
                audio=result.audio, was_modified=False, action=action
            )
        described = metrics.describe() if metrics is not None else "measured"
        return InplaceDspResult(
            audio=result.audio,
            was_modified=True,
            action=f"Reduced reverb - {described}",
            repaired_suffix=" - Repaired",
        )

    return _run_dsp


def process_single_dereverb_file(
    name: str,
    dir_path: str,
    is_dry_run: bool,
    rt60_s: float,
    temp_dir: str,
    slot_vars: list[Any],
    slot_queue: Queue[int],
    lock: threading.Lock,
    on_progress: Callable[..., None],
) -> None:
    """Process one file through the shared in-place workflow, reducing reverb.

    Args:
        name: Filename (basename only) of the audio file.
        dir_path: Directory containing *name*.
        is_dry_run: When True, measure the repair but never write audio back.
        rt60_s: The reverberation time the correction assumes, in seconds.
        temp_dir: Shared temporary directory for this batch.
        slot_vars: Per-worker status label variables.
        slot_queue: Pool of available slot indices.
        lock: Serialises writes to shared counters and *on_progress*.
        on_progress: Inner progress callback ``(status, display_text, log_text)``.
    """
    _build_dereverb_processor().process_audio_file_inplace(
        name,
        dir_path,
        temp_dir,
        slot_vars,
        slot_queue,
        lock,
        on_progress,
        run_dsp=_make_dereverb_dsp(rt60_s),
        dsp_label=DEREVERB_DSP_LABEL,
        tag_operation=DEREVERB_OPERATION,
        is_dry_run=is_dry_run,
    )


def process_single_file(
    name: str,
    dir_path: str,
    is_dry_run: bool,
    threshold: float,
    max_run_ms: int,
    temp_dir: str,
    slot_vars: list[Any],
    slot_queue: Queue[int],
    lock: threading.Lock,
    on_progress: Callable[..., None],
) -> None:
    """Process one file through the shared in-place workflow.

    Args:
        name: Filename (basename only) of the audio file.
        dir_path: Directory containing *name*.
        is_dry_run: When True, detect clipping but never write audio back.
        threshold: Clipping-detection threshold for this run.
        max_run_ms: Longest reconstructible plateau, in milliseconds.
        temp_dir: Shared temporary directory for this batch.
        slot_vars: Per-worker status label variables.
        slot_queue: Pool of available slot indices.
        lock: Serialises writes to shared counters and *on_progress*.
        on_progress: Inner progress callback ``(status, display_text, log_text)``.
    """
    _build_processor().process_audio_file_inplace(
        name,
        dir_path,
        temp_dir,
        slot_vars,
        slot_queue,
        lock,
        on_progress,
        run_dsp=_make_dsp(threshold, max_run_ms),
        dsp_label=DSP_LABEL,
        tag_operation=TAG_OPERATION,
        is_dry_run=is_dry_run,
    )


@handle_audio_errors(reraise=False, context="restoration_run_declipping")
def run_declipping(
    dir_path: str,
    is_dry_run: bool,
    threshold: float = DEFAULT_THRESHOLD,
    max_run_ms: int = DEFAULT_MAX_RUN_MS,
    slot_vars: list[Any] | None = None,
    slot_queue: Queue[int] | None = None,
    on_progress: Callable[..., None] | None = None,
    on_complete: Callable[..., None] | None = None,
    on_error: Callable[[str], None] | None = None,
    recursive: bool | None = None,
) -> None:
    """Scan *dir_path* and reconstruct clipped peaks in its audio files.

    Args:
        dir_path: Directory of audio files to process.
        is_dry_run: When True, detect clipping but do not write repaired audio.
        threshold: Fraction of a file's own peak at or above which a sample is
            a clipping candidate.
        max_run_ms: Longest plateau to reconstruct, in milliseconds.
        slot_vars: Per-worker status label variables managed by the window;
            ``None`` builds headless stand-ins, so a CLI or test caller needs
            no widgets.
        slot_queue: Pool of available worker-slot indices; ``None`` preloads
            one per slot, because an empty pool blocks the first worker.
        on_progress: ``(processed, total, succeeded, skipped, errors,
            display_text)`` per finished file.
        on_complete: ``(total, succeeded, skipped, errors, duration_secs,
            log_entries)`` once, after every file finished.
        on_error: Fatal-error callback taking one message.

    Raises:
        Nothing: a per-file failure is counted, and a fatal one is reported
        through *on_error*.
    """
    processor = _build_processor()
    safe_slots, queue = _resolve_pool(processor, slot_vars, slot_queue)
    report: Callable[..., None] = on_progress or (lambda **_kwargs: None)
    complete: Callable[..., None] = on_complete or (lambda **_kwargs: None)
    error: Callable[[str], None] = on_error or (lambda _message: None)

    def _make_worker(
        temp_dir: str, batch_lock: threading.Lock, reporter: Callable[..., None]
    ) -> Callable[[str], None]:
        def _worker(name: str) -> None:
            process_single_file(
                name,
                dir_path,
                is_dry_run,
                threshold,
                max_run_ms,
                temp_dir,
                safe_slots,
                queue,
                batch_lock,
                reporter,
            )

        return _worker

    processor.run_inplace_dsp_batch(
        dir_path,
        make_worker=_make_worker,
        on_progress=report,
        on_complete=complete,
        on_error=error,
        extensions=SUPPORTED_EXTENSIONS,
        recursive=recursive,
    )


@handle_audio_errors(reraise=False, context="restoration_run_decrackling")
def run_decrackling(
    dir_path: str,
    is_dry_run: bool,
    ratio: float = DEFAULT_RATIO,
    max_width_ms: float = DEFAULT_MAX_WIDTH_MS,
    slot_vars: list[Any] | None = None,
    slot_queue: Queue[int] | None = None,
    on_progress: Callable[..., None] | None = None,
    on_complete: Callable[..., None] | None = None,
    on_error: Callable[[str], None] | None = None,
    recursive: bool | None = None,
) -> None:
    """Scan *dir_path* and remove click impulses from its audio files.

    Args:
        dir_path: Directory of audio files to process.
        is_dry_run: When True, measure the repair but write nothing back.
        ratio: How far above the local median a sample must sit to be a click.
        max_width_ms: Longest run still treated as a click, in milliseconds.
        slot_vars: Per-worker status labels; ``None`` builds headless stand-ins.
        slot_queue: Pool of worker-slot indices; ``None`` preloads one per slot.
        on_progress: ``(processed, total, succeeded, skipped, errors,
            display_text)`` per finished file.
        on_complete: ``(total, succeeded, skipped, errors, duration_secs,
            log_entries)`` once, after every file finished.
        on_error: Fatal-error callback taking one message.

    Raises:
        Nothing: a per-file failure is counted, and a fatal one is reported
        through *on_error*.
    """
    processor = _build_decrackle_processor()
    safe_slots, queue = _resolve_pool(processor, slot_vars, slot_queue)
    report: Callable[..., None] = on_progress or (lambda **_kwargs: None)
    complete: Callable[..., None] = on_complete or (lambda **_kwargs: None)
    error: Callable[[str], None] = on_error or (lambda _message: None)

    def _make_worker(
        temp_dir: str, batch_lock: threading.Lock, reporter: Callable[..., None]
    ) -> Callable[[str], None]:
        def _worker(name: str) -> None:
            process_single_decrackle_file(
                name,
                dir_path,
                is_dry_run,
                ratio,
                max_width_ms,
                temp_dir,
                safe_slots,
                queue,
                batch_lock,
                reporter,
            )

        return _worker

    processor.run_inplace_dsp_batch(
        dir_path,
        make_worker=_make_worker,
        on_progress=report,
        on_complete=complete,
        on_error=error,
        extensions=SUPPORTED_EXTENSIONS,
        recursive=recursive,
    )


@handle_audio_errors(reraise=False, context="restoration_run_wow_correction")
def run_wow_correction(
    dir_path: str,
    is_dry_run: bool,
    drift_cents: float = DEFAULT_DRIFT_CENTS,
    slot_vars: list[Any] | None = None,
    slot_queue: Queue[int] | None = None,
    on_progress: Callable[..., None] | None = None,
    on_complete: Callable[..., None] | None = None,
    on_error: Callable[[str], None] | None = None,
    recursive: bool | None = None,
) -> None:
    """Scan *dir_path* and correct the pitch drift in its audio files.

    Args:
        dir_path: Directory of audio files to process.
        is_dry_run: When True, measure the correction but write nothing back.
        drift_cents: Drift below which a file is left untouched, in cents.
        slot_vars: Per-worker status labels; ``None`` builds headless stand-ins.
        slot_queue: Pool of worker-slot indices; ``None`` preloads one per slot.
        on_progress: ``(processed, total, succeeded, skipped, errors,
            display_text)`` per finished file.
        on_complete: ``(total, succeeded, skipped, errors, duration_secs,
            log_entries)`` once, after every file finished.
        on_error: Fatal-error callback taking one message.

    Raises:
        Nothing: a per-file failure is counted, and a fatal one is reported
        through *on_error*.
    """
    processor = _build_wow_processor()
    safe_slots, queue = _resolve_pool(processor, slot_vars, slot_queue)
    report: Callable[..., None] = on_progress or (lambda **_kwargs: None)
    complete: Callable[..., None] = on_complete or (lambda **_kwargs: None)
    error: Callable[[str], None] = on_error or (lambda _message: None)

    def _make_worker(
        temp_dir: str, batch_lock: threading.Lock, reporter: Callable[..., None]
    ) -> Callable[[str], None]:
        def _worker(name: str) -> None:
            process_single_wow_file(
                name,
                dir_path,
                is_dry_run,
                drift_cents,
                temp_dir,
                safe_slots,
                queue,
                batch_lock,
                reporter,
            )

        return _worker

    processor.run_inplace_dsp_batch(
        dir_path,
        make_worker=_make_worker,
        on_progress=report,
        on_complete=complete,
        on_error=error,
        extensions=SUPPORTED_EXTENSIONS,
        recursive=recursive,
    )


@handle_audio_errors(reraise=False, context="restoration_run_dereverb")
def run_dereverb(
    dir_path: str,
    is_dry_run: bool,
    rt60_s: float = DEFAULT_RT60_S,
    slot_vars: list[Any] | None = None,
    slot_queue: Queue[int] | None = None,
    on_progress: Callable[..., None] | None = None,
    on_complete: Callable[..., None] | None = None,
    on_error: Callable[[str], None] | None = None,
    recursive: bool | None = None,
) -> None:
    """Scan *dir_path* and reduce the reverb in its audio files.

    Args:
        dir_path: Directory of audio files to process.
        is_dry_run: When True, measure the repair but write nothing back.
        rt60_s: The reverberation time the correction assumes, in seconds.
        slot_vars: Per-worker status labels; ``None`` builds headless stand-ins.
        slot_queue: Pool of worker-slot indices; ``None`` preloads one per slot.
        on_progress: ``(processed, total, succeeded, skipped, errors,
            display_text)`` per finished file.
        on_complete: ``(total, succeeded, skipped, errors, duration_secs,
            log_entries)`` once, after every file finished.
        on_error: Fatal-error callback taking one message.

    Raises:
        Nothing: a per-file failure is counted, and a fatal one is reported
        through *on_error*.
    """
    processor = _build_dereverb_processor()
    safe_slots, queue = _resolve_pool(processor, slot_vars, slot_queue)
    report: Callable[..., None] = on_progress or (lambda **_kwargs: None)
    complete: Callable[..., None] = on_complete or (lambda **_kwargs: None)
    error: Callable[[str], None] = on_error or (lambda _message: None)

    def _make_worker(
        temp_dir: str, batch_lock: threading.Lock, reporter: Callable[..., None]
    ) -> Callable[[str], None]:
        def _worker(name: str) -> None:
            process_single_dereverb_file(
                name,
                dir_path,
                is_dry_run,
                rt60_s,
                temp_dir,
                safe_slots,
                queue,
                batch_lock,
                reporter,
            )

        return _worker

    processor.run_inplace_dsp_batch(
        dir_path,
        make_worker=_make_worker,
        on_progress=report,
        on_complete=complete,
        on_error=error,
        extensions=SUPPORTED_EXTENSIONS,
        recursive=recursive,
    )


def _make_chain_dsp(
    stages: tuple[Stage, ...],
) -> Callable[[AudioSegment], InplaceDspResult]:
    """Adapt an ordered restoration chain to the shared in-place workflow."""

    def _run_dsp(audio: AudioSegment) -> InplaceDspResult:
        def _on_stage(position: int, total: int, stage: Stage) -> None:
            report_substage(f"Stage {position} of {total}: {stage.mode}")

        rendered, report = apply_chain(audio, stages, on_stage=_on_stage)
        modified = report.was_modified
        return InplaceDspResult(
            audio=rendered,
            was_modified=modified,
            action=report.action_text(),
            repaired_suffix=" - Repaired" if modified else "",
        )

    return _run_dsp


def process_single_chain_file(
    name: str,
    dir_path: str,
    is_dry_run: bool,
    stages: tuple[Stage, ...],
    temp_dir: str,
    slot_vars: list[Any],
    slot_queue: Queue[int],
    lock: threading.Lock,
    on_progress: Callable[..., None],
) -> None:
    """Process one file through the shared in-place workflow with a chain."""
    _build_processor().process_audio_file_inplace(
        name,
        dir_path,
        temp_dir,
        slot_vars,
        slot_queue,
        lock,
        on_progress,
        run_dsp=_make_chain_dsp(stages),
        dsp_label=CHAIN_DSP_LABEL,
        tag_operation=operation_for_stages(stages),
        is_dry_run=is_dry_run,
    )


@handle_audio_errors(reraise=False, context="restoration_run_chain")
def _run_chain_batch(
    dir_path: str,
    is_dry_run: bool,
    stages: tuple[Stage, ...],
    *,
    slot_vars: list[Any] | None = None,
    slot_queue: Queue[int] | None = None,
    on_progress: Callable[..., None] | None = None,
    on_complete: Callable[..., None] | None = None,
    on_error: Callable[[str], None] | None = None,
    recursive: bool | None = None,
) -> None:
    """Run a validated chain over *dir_path* through the shared workflow."""
    processor = _build_processor()
    safe_slots, queue = _resolve_pool(processor, slot_vars, slot_queue)
    report: Callable[..., None] = on_progress or (lambda **_kwargs: None)
    complete: Callable[..., None] = on_complete or (lambda **_kwargs: None)
    error: Callable[[str], None] = on_error or (lambda _message: None)

    def _make_worker(
        temp_dir: str, batch_lock: threading.Lock, reporter: Callable[..., None]
    ) -> Callable[[str], None]:
        def _worker(name: str) -> None:
            process_single_chain_file(
                name,
                dir_path,
                is_dry_run,
                stages,
                temp_dir,
                safe_slots,
                queue,
                batch_lock,
                reporter,
            )

        return _worker

    processor.run_inplace_dsp_batch(
        dir_path,
        make_worker=_make_worker,
        on_progress=report,
        on_complete=complete,
        on_error=error,
        extensions=SUPPORTED_EXTENSIONS,
        recursive=recursive,
    )


def run_chain(
    dir_path: str,
    is_dry_run: bool,
    stages: Sequence[Stage],
    *,
    slot_vars: list[Any] | None = None,
    slot_queue: Queue[int] | None = None,
    on_progress: Callable[..., None] | None = None,
    on_complete: Callable[..., None] | None = None,
    on_error: Callable[[str], None] | None = None,
    recursive: bool | None = None,
) -> None:
    """Run an ordered chain over *dir_path*'s audio files.

    Args:
        dir_path: Directory of audio files to process.
        is_dry_run: When True, measure every stage but write nothing back.
        stages: The ordered chain; must be non-empty and valid.
        slot_vars: Per-worker status labels; ``None`` builds headless stand-ins.
        slot_queue: Pool of worker-slot indices; ``None`` preloads one per slot.
        on_progress: Per-file progress callback.
        on_complete: Completion callback.
        on_error: Fatal-error callback.
        recursive: Whether discovery walks sub-folders.

    Raises:
        AudioConfigurationError: If *stages* is empty or any stage is invalid.
    """
    validated = validate_chain(stages)
    _run_chain_batch(
        dir_path,
        is_dry_run,
        validated,
        slot_vars=slot_vars,
        slot_queue=slot_queue,
        on_progress=on_progress,
        on_complete=on_complete,
        on_error=on_error,
        recursive=recursive,
    )


@dataclass(frozen=True)
class FileDiagnosis:
    """Diagnosis of one file, or the reason it could not be read."""

    name: str
    diagnosis: Diagnosis | None = None
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-serialisable entry for this file."""
        payload: dict[str, Any] = {"file": self.name}
        if self.diagnosis is not None:
            payload.update(self.diagnosis.to_dict())
        if self.error:
            payload["error"] = self.error
        return payload


@dataclass(frozen=True)
class DiagnosisBatch:
    """Folder diagnosis result: one entry per discovered audio file."""

    entries: tuple[FileDiagnosis, ...]
    duration_secs: float
    error: str = ""

    @property
    def total(self) -> int:
        """Return the number of files examined."""
        return len(self.entries)

    @property
    def errors(self) -> int:
        """Return how many files failed or the fatal error count."""
        if self.error:
            return 1
        return sum(1 for entry in self.entries if entry.error)

    @property
    def recommended_count(self) -> int:
        """Return how many files have at least one recommended stage."""
        return sum(
            1
            for entry in self.entries
            if entry.diagnosis is not None and entry.diagnosis.recommended_stages
        )

    def payload_entries(self) -> list[dict[str, Any]]:
        """Return the per-file JSON records."""
        return [entry.to_dict() for entry in self.entries]

    def text_lines(self) -> list[str]:
        """Return the human-readable diagnosis report lines."""
        lines: list[str] = []
        for entry in self.entries:
            if entry.error:
                lines.append(f"[ERROR] {entry.name}: {entry.error}")
                continue
            assert entry.diagnosis is not None
            if entry.diagnosis.recommended_stages:
                names = ", ".join(entry.diagnosis.recommended_modes)
                lines.append(f"[DIAG] {entry.name} -> recommended: {names}")
            else:
                lines.append(f"[DIAG] {entry.name} -> no repairs recommended")
            for finding in entry.diagnosis.findings:
                lines.append(f"    {finding.describe()}")
        return lines


def diagnose_directory(
    dir_path: str,
    *,
    recursive: bool | None = None,
    threshold: float = DEFAULT_THRESHOLD,
    max_run_ms: int = DEFAULT_MAX_RUN_MS,
    ratio: float = DEFAULT_RATIO,
    max_width_ms: float = DEFAULT_MAX_WIDTH_MS,
    drift_cents: float = DEFAULT_DRIFT_CENTS,
    rt60_s: float = DEFAULT_RT60_S,
) -> DiagnosisBatch:
    """Measure every supported audio file in *dir_path* without writing.

    Args:
        dir_path: Folder to scan.
        recursive: Whether to walk sub-folders.
        threshold: Declip threshold used to count clipped plateaus.
        max_run_ms: Declip width limit used to count plateaus.
        ratio: De-crackle ratio used to count impulses.
        max_width_ms: De-crackle width limit used to count impulses.
        drift_cents: Wow/flutter threshold.
        rt60_s: De-reverb assumed reverberation time.

    Returns:
        The per-file diagnosis batch.  A directory error is reported in
        ``error`` rather than raised, matching the batch entry points.
    """
    start = time.monotonic()
    processor = _build_processor()
    try:
        files = processor.discover_audio_files(
            dir_path, SUPPORTED_EXTENSIONS, recursive=recursive
        )
    except Exception as exc:  # noqa: BLE001 - discovery errors become the batch error
        from audio_suite_shared.exceptions import map_to_audio_error, user_message_for

        mapped = map_to_audio_error(exc)
        return DiagnosisBatch(
            entries=(),
            duration_secs=time.monotonic() - start,
            error=user_message_for(mapped),
        )
    if not files:
        return DiagnosisBatch(
            entries=(),
            duration_secs=time.monotonic() - start,
            error="No supported audio files found in the selected directory.",
        )

    entries: list[FileDiagnosis] = []
    for name in files:
        full_path = os.path.join(dir_path, name)
        try:
            audio = AudioSegment.from_file(full_path)
            result = diagnose(
                audio,
                threshold=threshold,
                max_run_ms=max_run_ms,
                ratio=ratio,
                max_width_ms=max_width_ms,
                drift_cents=drift_cents,
                rt60_s=rt60_s,
            )
        except Exception as exc:  # noqa: BLE001 - one unreadable file is a counted outcome
            from audio_suite_shared.exceptions import (
                map_to_audio_error,
                user_message_for,
            )

            entries.append(
                FileDiagnosis(
                    name=name,
                    error=user_message_for(map_to_audio_error(exc)),
                )
            )
            continue
        entries.append(FileDiagnosis(name=name, diagnosis=result))
    return DiagnosisBatch(
        entries=tuple(entries), duration_secs=time.monotonic() - start
    )


def run_restoration(
    dir_path: str,
    is_dry_run: bool,
    *,
    mode: str = "declip",
    stages: Sequence[Stage] | None = None,
    threshold: float = DEFAULT_THRESHOLD,
    max_run_ms: int = DEFAULT_MAX_RUN_MS,
    crackle_ratio: float = DEFAULT_RATIO,
    crackle_max_ms: float = DEFAULT_MAX_WIDTH_MS,
    wow_drift_cents: float = DEFAULT_DRIFT_CENTS,
    dereverb_rt60: float = DEFAULT_RT60_S,
    slot_vars: list[Any] | None = None,
    slot_queue: Queue[int] | None = None,
    on_progress: Callable[..., None] | None = None,
    on_complete: Callable[..., None] | None = None,
    on_error: Callable[[str], None] | None = None,
    recursive: bool | None = None,
) -> None:
    """Run the chosen mode or ordered chain over *dir_path*'s audio files.

    A single mode is treated as a one-stage chain.  When *stages* is given it
    takes precedence over *mode* and its settings, so an ordered CLI or GUI
    chain runs through the same in-place workflow and produces one undo batch.

    Args:
        dir_path: Directory of audio files to process.
        is_dry_run: When True, measure the repair but write nothing back.
        mode: ``"declip"``, ``"decrackle"``, ``"wowflutter"`` or ``"dereverb"``.
        stages: Optional ordered chain; takes precedence over *mode*.
        threshold: Declip's clipping threshold.
        max_run_ms: Declip's longest reconstructible plateau.
        crackle_ratio: De-crackle's impulse ratio over the local median.
        crackle_max_ms: De-crackle's longest run still treated as a click.
        wow_drift_cents: Wow/flutter's drift below which a file is left alone.
        dereverb_rt60: De-reverb's assumed reverberation time, in seconds.
        slot_vars: Per-worker status labels; ``None`` builds headless stand-ins.
        slot_queue: Pool of worker-slot indices; ``None`` preloads one per slot.
        on_progress: Per-file progress callback.
        on_complete: Completion callback.
        on_error: Fatal-error callback.
        recursive: Whether discovery walks sub-folders.

    Raises:
        AudioConfigurationError: If *mode* is unknown or a stage is invalid.
    """
    if stages is None:
        chain = stages_from_names(
            (mode,),
            threshold=threshold,
            max_run_ms=max_run_ms,
            crackle_ratio=crackle_ratio,
            crackle_max_ms=crackle_max_ms,
            wow_drift_cents=wow_drift_cents,
            dereverb_rt60=dereverb_rt60,
        )
    else:
        chain = validate_chain(stages)
    run_chain(
        dir_path,
        is_dry_run,
        chain,
        slot_vars=slot_vars,
        slot_queue=slot_queue,
        on_progress=on_progress,
        on_complete=on_complete,
        on_error=on_error,
        recursive=recursive,
    )
