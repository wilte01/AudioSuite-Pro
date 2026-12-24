"""
file_processor.py
Per-file processing worker and ThreadPoolExecutor orchestration
for Key Detector & Tagger.

All UI interaction via injected callbacks — no tkinter imports.

Bug fixed vs original: the original released the worker slot manually
inside the skip branch, meaning a crash there would leak the slot
permanently.  Here the finally block is always responsible for release.

Supports: MP3, FLAC, OGG, M4A, MP4, Opus, WAV, AIFF

Changed in 1.1.0: uses librosa_load_with_fallback() so the new formats are analysed via
an ffmpeg transcode.
Changed in 1.4.0: the worker count resolves from ``default_max_workers()``
when not supplied (PLAN D56).
Changed in 1.4.0: a failed file reports the reason in plain language and logs
one line; the stack trace goes to the DEBUG log instead of the console.

Changed in 1.4.1: ``run_analysis`` warms librosa's kernels before the worker
pool starts, so a thread batch no longer pays one compile per thread
(backlog P6).

Changed in 2.6.0: both decode sites pin the shared ``ANALYSIS_SAMPLE_RATE``
instead of analysing at the file's own rate.  ``chroma_cqt``'s bin mapping and
``key_engine``'s confidence thresholds were measured on 22 050 Hz material, so
44.1 kHz copies of the same music read differently — one album track read Gm
at its native rate where the calibrated grid reads G (PLAN D138).

Changed in 2.7.0: a first window that returns no defensible key is measured
again from the middle of the track, at the same window length and against the
same gates, because the opening 90 s of a real song is often an intro.  One
seam, ``detect_key_for_file``, serves the thread and process workers
(PLAN_feature_expansion.md D156).
Changed in 2.9.0: its display/log lines use ``->`` instead of a Unicode
arrow, which a cp1252 console prints as a literal ``\u2192``, and the error log
line writes ``-`` where it wrote an em dash, so the run report is ASCII too.

Changed in 3.2.0: discovery honours the caller's ``recursive`` scope and
names subfolder files by their relative path (REC-2).

Changed in 3.8.0: a known key also writes the ``CAMELOT`` and
``KEY_CONFIDENCE`` custom fields, each detection reports its confidence and
Camelot code, and the completion payload carries ``results`` with one record
per analysed file (WP-10).
"""

import logging
import os
import threading
from collections.abc import Callable
from functools import partial
from queue import Queue
from typing import Any

import numpy as np
import numpy.typing as npt

from audio_suite_shared.analysis_loader import (
    ANALYSIS_SAMPLE_RATE,
    check_analysable,
    file_duration_seconds,
    librosa_load_with_fallback,
    second_window_offset,
    warm_analysis_stack,
)
from audio_suite_shared.constants import default_max_workers
from audio_suite_shared.error_recovery import RecoveryAction, get_recovery_action
from audio_suite_shared.exceptions import (
    failure_reason,
    handle_audio_errors,
    log_handled_failure,
    map_to_audio_error,
)
from audio_suite_shared.file_processor_base import (
    BaseFileProcessor,
    run_analysis_workflow,
)
from audio_suite_shared.music_keys import camelot_for_key
from audio_suite_shared.tag_helper import (
    SUPPORTED_EXTENSIONS,
    read_key,
    write_custom_field,
    write_key,
)

from .key_engine import UNKNOWN_KEY, KeyAnalysis, analyze_key

logger = logging.getLogger(__name__)

# ── Low-confidence KEY policy (iteration-6 B3) ────────────────────────────────
# Single source of truth for both the serial and the parallel tag path, so the
# decided policy cannot drift between them. `detect_key` returns UNKNOWN_KEY
# when the vote is not decisive; the maintainer's decision is that an
# undecidable key is never written to a real tag, because a `KEY="Unknown"`
# in a library is a statement of fact the analyser cannot support and it
# suppresses the value the user would otherwise get on a later, better run.
# The detection is still reported, so the user learns the file was analysed
# and nothing was tagged.
_TAG_STATUS_UNKNOWN = "DETECTED (not tagged)"


def _should_tag_key(detected_key: str) -> bool:
    """Return whether *detected_key* may be written to a file's KEY tag.

    Args:
        detected_key: The display key returned by :func:`detect_key`.

    Returns:
        ``False`` for :data:`UNKNOWN_KEY` (leave the file's tags untouched),
        ``True`` for any defensible key.
    """
    return detected_key != UNKNOWN_KEY


def _coerce_analysis(value: KeyAnalysis | str) -> KeyAnalysis:
    """Return a KeyAnalysis from an analysis or a legacy key string.

    Test doubles and older callers can still stand in with a bare key string;
    normalising here keeps the tag path one shape.
    """
    if isinstance(value, KeyAnalysis):
        return value
    return KeyAnalysis(
        key=str(value),
        confidence=0.0,
        winner_correlation=0.0,
        runner_up_correlation=0.0,
        clarity=0.0,
        is_low_confidence=str(value) == UNKNOWN_KEY,
    )


def detect_key_for_file(file_path: str, analysis_duration: int) -> KeyAnalysis:
    """Detect a file's key and confidence, retrying a refused file from the middle.

    ``analyze_key`` is given one window decoded from the start of the file, and
    on real material that window is often an intro that has not settled into
    the song's key.  A file whose head window returns :data:`UNKNOWN_KEY` is
    therefore measured once more from the middle of the track, at the *same*
    window length and against the *same* gates: what changes is which audio is
    judged, never how much evidence is demanded of it, because every floor here
    was measured at this window length.  A file the head window names is never
    measured twice, so this can add a key but never alter or remove one, and a
    file too short to offer a second window keeps its single measurement.

    Args:
        file_path:         Path to the audio file.
        analysis_duration: Window length in seconds (the calibrated window).

    Returns:
        The winning :class:`KeyAnalysis` (its ``key`` is :data:`UNKNOWN_KEY`
        when neither window supports one).

    Raises:
        AudioCodecError:    The head window cannot be decoded.
        AudioAnalysisError: The head window is too short or effectively silent.
    """
    y_raw: npt.NDArray[np.float32]
    y_raw, loaded = librosa_load_with_fallback(
        file_path, duration=analysis_duration, sr=ANALYSIS_SAMPLE_RATE
    )
    loaded_sr: int = int(loaded)
    y: npt.NDArray[np.float64] = y_raw.astype(np.float64)
    # See bpm_detector.detect_bpm: this tool decodes through the fallback
    # helper directly, so it must apply the shared guard itself rather than
    # analyse (and tag) a degenerate signal.  check_analysable rejects both a
    # too-short decode and an effectively silent one, which chroma correlation
    # would otherwise turn into a confident-looking key.
    check_analysable(y, loaded_sr)
    analysis = _coerce_analysis(analyze_key(y, loaded_sr))
    if analysis.key != UNKNOWN_KEY:
        return analysis

    offset = second_window_offset(
        file_duration_seconds(file_path), int(analysis_duration)
    )
    if offset is None:
        return analysis

    logger.info(
        "No defensible key in the first %d s of '%s'; measuring the middle of "
        "the track at %.1f s",
        int(analysis_duration),
        file_path,
        offset,
    )
    try:
        second_raw, second_rate = librosa_load_with_fallback(
            file_path,
            duration=analysis_duration,
            sr=ANALYSIS_SAMPLE_RATE,
            offset=offset,
        )
        second: npt.NDArray[np.float64] = second_raw.astype(np.float64)
        check_analysable(second, int(second_rate))
    # BLE001 boundary: the extra look is best-effort, its failure silent
    except Exception:  # noqa: BLE001
        logger.debug(
            "Second analysis window at %.1f s failed for '%s'", offset, file_path
        )
        return analysis
    return _coerce_analysis(analyze_key(second, int(second_rate)))


def _write_key_fields(
    file_path: str, detected_key: str, confidence: float, camelot: str | None
) -> None:
    """Write the key tag and its Camelot and confidence custom fields."""
    write_key(file_path, detected_key)
    if camelot is not None:
        write_custom_field(file_path, "CAMELOT", camelot)
    write_custom_field(file_path, "KEY_CONFIDENCE", f"{confidence:.2f}")


def _detection_report(
    status: str, name: str, key: str, confidence: float, camelot: str | None
) -> tuple[str, str]:
    """Return the per-file display and log lines for one detection."""
    detail = (
        f"Camelot {camelot}, conf {confidence:.2f}"
        if camelot is not None
        else f"conf {confidence:.2f}"
    )
    display = f"[{status}] {name} -> {key} ({detail})"
    log = f"[{status}] {name} | Detected: {key} | Confidence: {confidence:.2f}"
    if camelot is not None:
        log += f" | Camelot: {camelot}"
    log += "\n"
    return display, log


# ── Type aliases ──────────────────────────────────────────────────────────────

# Signature of the internal progress callback accepted by process_single_file.
# Called under lock; all parameters are keyword-only.
_ProgressCallback = Callable[..., None]

# Signature of the public on_progress callback accepted by run_analysis.
# Called with: processed, total, skipped, errors, display_text.
_PublicProgressCallback = Callable[[int, int, int, int, str], None]

# Signature of the on_complete callback accepted by run_analysis.
_CompleteCallback = Callable[..., None]

# Signature of the on_error callback accepted by run_analysis.
_ErrorCallback = Callable[[str], None]


class KeyDetectorProcessor(BaseFileProcessor):
    """Key detection file processor using BaseFileProcessor infrastructure."""

    def __init__(
        self, max_workers: int | None = None, parallel_mode: bool = False
    ) -> None:
        super().__init__(
            operation_type="key_detection",
            max_workers=max_workers,
            parallel_mode=parallel_mode,
        )


def process_single_file(
    processor: KeyDetectorProcessor,
    name: str,
    dir_path: str,
    is_dry_run: bool,
    analysis_duration: int,
    slot_vars: list[Any],
    slot_idx: int,
    lock: threading.Lock,
    on_progress: _ProgressCallback,
    results: list[dict[str, object]] | None = None,
) -> None:
    """Process a single audio file: detect key, optionally write tags.

    Args:
        processor:         KeyDetectorProcessor instance for retry utilities.
        name:              Filename (not full path).
        dir_path:          Directory containing the file.
        is_dry_run:        When True, detect but do not write tags.
        analysis_duration: Maximum seconds of audio to load for analysis.
        slot_vars:         Shared list of UI status StringVars (one per worker).
        slot_idx:          Assigned worker slot index.
        lock:              Mutex guarding *on_progress* calls.
        on_progress:       Callback invoked (under lock) after each file outcome.
        results:           Shared list receiving one structured success record
            per analysed file; appended under *lock*.
    """
    file_path = os.path.join(dir_path, name)
    safe_name = name.replace(" ", "_").replace("-", "_")

    def _detect_file() -> None:
        existing_key = read_key(file_path)

        if existing_key and is_dry_run:
            display = f"[SKIP] {name} (Already has key: {existing_key})"
            log = f"[SKIP] {name} | Existing: {existing_key}\n"
            with lock:
                on_progress(n_skipped=1, display_text=display, log_text=log)
            return

        slot_vars[slot_idx].set(f"Analyzing: {name[:25]}...")
        # One seam for both the thread and the process worker, so the retry
        # cannot exist on one path and not the other.
        analysis = _coerce_analysis(detect_key_for_file(file_path, analysis_duration))
        detected_key = analysis.key
        confidence = float(analysis.confidence)
        camelot = camelot_for_key(detected_key)
        record: dict[str, object] = {
            "filename": name,
            "key": detected_key,
            "camelot": camelot,
            "key_confidence": confidence,
        }

        status = "DETECTED"

        if not is_dry_run and _should_tag_key(detected_key):
            slot_vars[slot_idx].set(f"Tagging: {name[:25]}...")
            _write_key_fields(file_path, detected_key, confidence, camelot)
            status = "TAGGED"
        elif not is_dry_run:
            status = _TAG_STATUS_UNKNOWN

        display, log = _detection_report(
            status, name, detected_key, confidence, camelot
        )
        if existing_key and existing_key != detected_key:
            display += f" (was {existing_key})"
        if existing_key:
            log = log[:-1] + f" | Previous: {existing_key}\n"

        with lock:
            if results is not None:
                results.append(record)
            on_progress(n_skipped=0, n_errors=0, display_text=display, log_text=log)

    try:
        processor.run_with_retry(_detect_file, label=f"detector_{safe_name}")

    # Changed in 2.4.1: BLE001 triage (WP-7 of
    # PLAN_2026-11-03_2.4.1_stop_the_drift.md, D-31).
    # BLE001 boundary: a per-file outcome is reported, not raised
    except Exception as exc:  # noqa: BLE001
        mapped = map_to_audio_error(exc)
        reason = failure_reason(mapped)
        log_handled_failure(logger, "[%s] %s", type(mapped).__name__, reason, exc=exc)
        action = get_recovery_action(exc, "key_detection")

        if action == RecoveryAction.SKIP:
            display = f"[SKIP] {safe_name}: {reason}"
            with lock:
                on_progress(
                    n_skipped=1,
                    display_text=display,
                    log_text=f"[SKIP] {safe_name}: {reason}\n",
                )
        else:
            display = f"[ERROR] {safe_name}: {reason}"
            with lock:
                on_progress(
                    n_errors=1,
                    display_text=display,
                    log_text=f"[ERROR] {safe_name}: {reason}\n",
                )


def _detect_key_cpu(
    file_path: str,
    analysis_duration: int,
    **kwargs: object,
) -> dict[str, object]:
    """Top-level CPU worker for key detection (picklable for ProcessPoolExecutor).

    Runs ``detect_key_for_file`` in a separate process - the same seam the
    thread path uses, so both honour the middle-of-track retry.  No callback,
    lock, or UI references.

    Returns:
        ``{"status": "ok", "key": <str>}`` on success, or
        ``{"status": "error", "error": <str>}`` on failure.
    """
    try:
        analysis = _coerce_analysis(detect_key_for_file(file_path, analysis_duration))
        return {
            "status": "ok",
            "key": analysis.key,
            "key_confidence": float(analysis.confidence),
            "camelot": camelot_for_key(analysis.key),
        }
    # BLE001 boundary: a per-file outcome is reported, not raised
    except Exception as exc:  # noqa: BLE001
        reason = failure_reason(exc)
        log_handled_failure(
            logger,
            "[Unexpected] _detect_key_cpu failed for '%s': %s",
            file_path,
            reason,
            exc=exc,
        )
        return {"status": "error", "error": reason}


def _handle_key_result(
    filename: str,
    dir_path: str,
    result: dict[str, object],
    slot_idx: int,
    lock: threading.Lock,
    on_progress: Callable[..., None],
    **kwargs: Any,
) -> None:
    """Main-thread handler for key CPU results.  Reads/writes tags and
    reports progress."""
    is_dry_run = kwargs.get("is_dry_run", False)
    slot_vars: list[Any] = kwargs.get("slot_vars", [])
    file_path = os.path.join(dir_path, filename)

    if result.get("status") == "error":
        display = f"[ERROR] {filename}: {result.get('error', 'unknown error')}"
        log = f"[ERROR] {filename}: key detection failed - {result.get('error')}\n"
        with lock:
            on_progress(n_skipped=0, n_errors=1, display_text=display, log_text=log)
        return

    detected_key: str = str(result.get("key", UNKNOWN_KEY))
    raw_confidence = result.get("key_confidence", 0.0)
    confidence = (
        float(raw_confidence) if isinstance(raw_confidence, (int, float, str)) else 0.0
    )
    raw_camelot = result.get("camelot")
    camelot = (
        str(raw_camelot) if raw_camelot is not None else camelot_for_key(detected_key)
    )
    results = kwargs.get("results")

    existing_key = read_key(file_path)

    if existing_key and is_dry_run:
        display = f"[SKIP] {filename} (Already has key: {existing_key})"
        log = f"[SKIP] {filename} | Existing: {existing_key}\n"
        with lock:
            on_progress(n_skipped=1, n_errors=0, display_text=display, log_text=log)
        return

    status = "DETECTED"
    if not is_dry_run and _should_tag_key(detected_key):
        slot_vars[slot_idx].set(f"Tagging: {filename[:25]}...")
        _write_key_fields(file_path, detected_key, confidence, camelot)
        status = "TAGGED"
    elif not is_dry_run:
        status = _TAG_STATUS_UNKNOWN

    display, log = _detection_report(
        status, filename, detected_key, confidence, camelot
    )
    if existing_key and existing_key != detected_key:
        display += f" (was {existing_key})"
    if existing_key:
        log = log[:-1] + f" | Previous: {existing_key}\n"

    with lock:
        if isinstance(results, list):
            results.append(
                {
                    "filename": filename,
                    "key": detected_key,
                    "camelot": camelot,
                    "key_confidence": confidence,
                }
            )
        on_progress(n_skipped=0, n_errors=0, display_text=display, log_text=log)


@handle_audio_errors(reraise=False, context="key_detector_run_analysis")
def run_analysis(
    dir_path: str,
    is_dry_run: bool,
    analysis_duration: int,
    slot_vars: list[Any],
    slot_queue: Queue[Any],
    on_progress: _PublicProgressCallback,
    on_complete: _CompleteCallback,
    on_error: _ErrorCallback,
    parallel_mode: bool = False,
    max_workers: int | None = None,
    recursive: bool | None = None,
) -> None:
    """Scan directory, process all supported audio files with a worker thread
    pool, then call *on_complete* with the summary.

    When *parallel_mode* is True, uses ``ProcessPoolExecutor`` via
    ``run_cpu_bound_processing`` for true multi-process CPU parallelism
    (bypasses the GIL for librosa FFT / chroma CQT).

    Args:
        dir_path:          Path to the directory containing audio files.
        is_dry_run:        When True, analyse only — do not write tags.
        analysis_duration: Maximum seconds of audio to load per file.
        slot_vars:         List of UI status StringVars (one per worker slot).
        slot_queue:        Queue pre-loaded with worker slot indices 0-3.
        on_progress:       Called after each file with
                           (processed, total, skipped, errors, display_text).
        on_complete:       Called once with summary keyword arguments.
        on_error:          Called with a human-readable message on fatal errors.
        parallel_mode:     When True, use ProcessPoolExecutor for CPU-bound
            detection; when False (default), use ThreadPoolExecutor.
        max_workers:       Number of parallel workers.  Defaults to
            ``default_max_workers()``.
        recursive:         Whether discovery walks sub-folders, keeping each
            file's path relative to *dir_path*.  ``None`` follows
            ``DEFAULT_RECURSIVE_SCAN``.
    """
    # One compile of librosa's lazy numba kernels, before any worker thread
    # can trigger (and contend on) its own copy — see PLAN_feature_expansion P6.
    warm_analysis_stack()
    processor = KeyDetectorProcessor(
        max_workers=max_workers or default_max_workers(),
        parallel_mode=parallel_mode,
    )
    results: list[dict[str, object]] = []

    def _complete(**cb_kwargs: object) -> None:
        on_complete(
            **cb_kwargs,
            results=sorted(results, key=lambda record: str(record["filename"])),
        )

    run_analysis_workflow(
        processor,
        dir_path,
        slot_vars,
        slot_queue,
        on_progress,
        _complete,
        on_error,
        extensions=SUPPORTED_EXTENSIONS,
        is_dry_run=is_dry_run,
        analysis_duration=analysis_duration,
        main_thread_label="key_detector_main",
        process_file=partial(process_single_file, processor),
        cpu_worker=_detect_key_cpu,
        cpu_result_handler=_handle_key_result,
        parallel_mode=parallel_mode,
        max_workers=max_workers,
        recursive=recursive,
        worker_kwargs={"results": results},
    )
