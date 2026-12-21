"""
core/file_processor.py
Multi-threaded pipeline orchestrator for Audio Refinery.

Discovers audio files, checks the completion registry, dispatches
workers, and aggregates results.  All UI interaction is via injected
callbacks so this module has no tkinter dependency.

Changed in 1.1.0: read-only formats (APE/MPC/DSF) are skipped with a clear message
instead of being rewritten in place.

Changed in 2.3.1 (U-02): a worker records completion only for a run that
actually wrote the file, so a Dry Run or a no-op cannot mask a later run with
different settings.

Changed in 2.5.0: album mode measures the folder once, before any worker
starts, and hands the same plan to every worker (F-E1).  A failed album
measurement stops the run before a single file is touched.

Changed in 2.5.0: an exact copy-mode trim is refused at the run level when
another stage has to decode the audio (F-E3), so the run stops with the reason
instead of every file failing one by one.

Changed in 2.6.0: a peak target plans no album gain (F-E2), so the folder is
never measured as one album for a mode that is per-file by definition.

Changed in 2.8.0: a neural broadband run refuses a missing model before the
first file, so an optional extra is a run-level message once instead of a
per-file error N times.

Changed in 2.9.0: Best Audio's decisions are written to
``refinery_decisions.csv`` beside the run's log, for every file including the
ones a report has no stage lines for, and each file's measured caveats reach
the run's outcome channel.

Changed in 3.0.0: one :class:`~audio_refinery.core.plugins.PluginRunState` is
shared by every worker in a run, so a plugin that failed on one file is skipped
by the rest, and the run's outcome carries one caveat naming it (F-M1).  The
album caveat is recorded with it at the end of the run, so the two cannot
overwrite each other.

Changed in 3.2.0: the scan takes the suite's optional sub-folder scope and
plans each discovered folder as its own album (REC-3).  An out-of-place
recursive run keeps each file's path relative to the scanned root, so
``Album A/01.flac`` and ``Album B/01.flac`` reach two output files instead of
overwriting one, and album mode measures each folder across its own tracks
rather than moving a whole tree by one gain.

Changed in 3.6.0: follows the explicit broadband engine picker and DPDFNet.
"""

from __future__ import annotations

import functools
import logging
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from queue import Queue
from typing import Any

from audio_normalizer.core.album import (
    AlbumPlan,
    album_csv_rows,
    album_deviation_note,
    build_album_plan,
    write_album_csv,
)
from audio_suite_shared.audio_formats import READ_ONLY_EXTENSIONS
from audio_suite_shared.batch_undo import get_active_batch_id, use_batch
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.error_recovery import RecoveryAction, get_recovery_action
from audio_suite_shared.exceptions import (
    AudioConfigurationError,
    AudioSuiteError,
    handle_audio_errors,
    map_to_audio_error,
    user_message_for,
)
from audio_suite_shared.file_processor_base import BaseFileProcessor
from audio_suite_shared.resource_manager import cleanup_expired_resources
from audio_suite_shared.run_outcome import record_caveats
from audio_suite_shared.tag_helper import SUPPORTED_EXTENSIONS

from .best_audio import decision_rows, write_decisions_csv
from .models import FileResult, FileStatus, StageConfig
from .pipeline import process_file
from .plugins import PluginRunState
from .registry import CompletionRegistry
from .trim import check_copy_mode

logger = logging.getLogger(__name__)

#: Changed in 2.9.0: the per-file decisions table, written beside the run's own
#: log the way the album table is.  Every file contributes rows - including a
#: skipped or dry-run one, which prints no stage lines - so this is the record
#: for the files a report has no room for.
DECISIONS_REPORT_NAME = "refinery_decisions.csv"


#: The per-track album table's name, written beside the run's own report.
ALBUM_REPORT_NAME = "refinery_album.csv"

#: The Master Driver reads this tool's caveat by its manifest id; the
#: ``DRIVER_TOOL_ID`` name is the contract `tests/test_run_outcome_contract.py`
#: holds every module that records a note to.
DRIVER_TOOL_ID = "audio_refinery"


class AudioRefineryProcessor(BaseFileProcessor):
    """Audio Refinery file processor built on BaseFileProcessor."""

    def __init__(self) -> None:
        super().__init__(operation_type="audio_refinery")


def _relative_name(path: Path, source_dir: Path) -> str:
    """Return *path*'s name beneath *source_dir* - the name the scan found.

    Changed in 3.2.0: an out-of-place recursive run writes a file back under
    the sub-folders it came from, and every line the run writes names it that
    way (REC-3).  Flat mode's answer is the bare name, so its output paths and
    report lines are the ones 3.1.0 wrote.
    """
    try:
        return str(path.relative_to(source_dir))
    except ValueError:
        return path.name


def _album_folder(path: Path, source_dir: Path) -> str:
    """Return the folder *path* sits in, relative to the scanned root.

    Changed in 3.2.0: this is the key a run plans albums by (REC-3).  Files
    directly in the root answer ``"."``, the label a loose-file album carries.
    """
    try:
        relative = path.relative_to(source_dir)
    except ValueError:
        return "."
    return relative.parent.as_posix()


def _worker_process(
    path: Path,
    source_dir: Path,
    output_dir: Path,
    config: StageConfig,
    registry: CompletionRegistry,
    slot_queue: Queue[Any],
    slot_vars: list[Any],
    lock: threading.Lock,
    on_file_done: Callable[..., Any],
    processor: AudioRefineryProcessor,
    undo_batch: str | None,
    album_plans: Mapping[str, AlbumPlan] | None = None,
    plugin_state: PluginRunState | None = None,
) -> None:
    """Process a single audio file with retry and slot management."""
    relative_name = _relative_name(path, source_dir)
    album_plan = (
        None
        if album_plans is None
        else album_plans.get(_album_folder(path, source_dir))
    )
    slot_idx = slot_queue.get()
    safe_name = relative_name.replace(" ", "_").replace("-", "_")

    def _process_one() -> None:
        with use_batch(undo_batch):
            ext = path.suffix.lower()
            if ext in READ_ONLY_EXTENSIONS:
                result = FileResult(
                    path=path,
                    status=FileStatus.SKIPPED,
                    error=(
                        f"read-only format ({ext}); no encoder exists - "
                        "convert from it instead"
                    ),
                )
                with lock:
                    on_file_done(result)
                return

            slot_vars[slot_idx].set(f"Hashing: {relative_name[:22]}...")

            source_hash = registry.hash_file(path)
            if registry.is_done(path, source_hash):
                result = FileResult(path=path, status=FileStatus.SKIPPED)
                with lock:
                    on_file_done(result)
                return

            out_path = path if output_dir == source_dir else output_dir / relative_name
            # A recursive run's sub-folder may not exist under the output
            # folder yet, and the pipeline stages its temp file beside the
            # destination, so the parent is made before the first write.
            if out_path != path:
                out_path.parent.mkdir(parents=True, exist_ok=True)

            def _progress(stage: str, msg: str) -> None:
                slot_vars[slot_idx].set(f"{stage}: {relative_name[:20]}...")

            slot_vars[slot_idx].set(f"Processing: {relative_name[:18]}...")
            # Changed in 3.0.0: the stability record is part of a run only when
            # the run has a chain; a plugin-free run calls the pipeline exactly
            # as it did before 3.0.0 (F-M1).
            plugin_kwargs = {"plugin_state": plugin_state} if config.plugins else {}
            result = process_file(
                source_path=path,
                output_path=out_path,
                config=config,
                on_progress=_progress,
                album_plan=album_plan,
                **plugin_kwargs,
            )

            # Only a run that actually wrote the file is progress.  A Dry Run
            # is DONE by design and a no-op is SKIPPED, but recording either
            # would mask a later run with different settings (U-02).
            if result.status == FileStatus.DONE and result.was_modified:
                completion_hash = (
                    registry.hash_file(out_path)
                    if output_dir == source_dir
                    else source_hash
                )
                registry.mark_done(path, completion_hash)

            with lock:
                on_file_done(result)

    try:
        processor.run_with_retry(_process_one, label=f"refinery_{safe_name}")
    except Exception as exc:
        mapped = map_to_audio_error(exc, context={"file": str(path)})
        logger.error(
            "[%s] Worker error on %s: %s",
            type(mapped).__name__,
            path.name,
            mapped,
            exc_info=True,
        )
        action = get_recovery_action(mapped.original or mapped, "audio_refinery")
        clean_msg = user_message_for(mapped)
        if action == RecoveryAction.SKIP:
            result = FileResult(path=path, status=FileStatus.SKIPPED, error=clean_msg)
        else:
            result = FileResult(path=path, status=FileStatus.ERROR, error=clean_msg)
        with lock:
            on_file_done(result)
    finally:
        slot_vars[slot_idx].set("IDLE")
        slot_queue.put(slot_idx)


@handle_audio_errors(reraise=False, context="refinery_run_pipeline")
def run_pipeline(
    source_dir: Path,
    output_dir: Path,
    config: StageConfig,
    registry: CompletionRegistry,
    slot_vars: list[Any],
    slot_queue: Queue[Any],
    on_progress: Callable[..., Any],
    on_complete: Callable[..., Any],
    on_error: Callable[..., Any],
    recursive: bool = DEFAULT_RECURSIVE_SCAN,
) -> None:
    """
    Discover audio files and process them through the pipeline.

    *recursive* is a discovery flag: it reaches the scan and never a per-file
    worker's keyword arguments (REC-3).

    Callbacks (all called from worker threads; marshal to Tk via root.after)
    -------------------------------------------------------------------------
    on_progress(processed, total, succeeded, skipped, errors, display_text, log_text)
    on_complete(total, processed, succeeded, skipped,
                errors, duration_secs, log_entries)
    on_error(message)
    """
    processor = AudioRefineryProcessor()

    try:
        file_names = processor.discover_audio_files(
            str(source_dir), SUPPORTED_EXTENSIONS, recursive=recursive
        )
    except AudioSuiteError as exc:
        logger.error("Directory scan failed: %s", exc, exc_info=True)
        on_error(user_message_for(exc))
        return

    if not file_names:
        on_error("No supported audio files found in the selected directory.")
        logger.warning("File discovery found 0 files in %s", source_dir)
        return

    files = [source_dir / name for name in file_names]

    # A stream-copy trim cannot share a run with a stage that decodes the
    # audio; refusing here stops the run before the first file is touched.
    try:
        check_copy_mode(config)
    except AudioConfigurationError as exc:
        logger.error("Copy mode refused for this run: %s", exc.message)
        on_error(exc.message)
        return

    # A neural engine needs its model before the first file: a missing extra
    # is a run-level fault, so the run refuses once with the install
    # instruction instead of failing every file with the same error (2.8.0).
    from noise_reduction.core.noise_reducer import neural_dependency_reason

    neural_reason = neural_dependency_reason(config.noise_reduction_params)
    if neural_reason is not None:
        logger.error("Denoise refused for this run: %s", neural_reason)
        on_error(neural_reason)
        return

    # Album mode measures each folder once, before any worker starts: album
    # loudness is the combined signal's, so a per-worker measurement would cost
    # N concatenated decodes and produce N disagreeing answers (F-E1).
    # Changed in 3.2.0: a recursive run plans every discovered folder as its
    # own album (REC-3); one plan measured across a tree would move every album
    # by the same gain, which is the mis-normalisation the scope used to refuse.
    album_plans: dict[str, AlbumPlan] = {}
    # Changed in 3.0.0: the album caveat is composed here but recorded at the
    # end, together with the plugin caveat, because the outcome channel keeps
    # one note per tool and the second write would replace the first (F-M1).
    album_caveat = ""
    # A peak target is per file (F-E2): album mode is one gain measured across
    # the whole folder, so the two cannot describe one run.  The CLI refuses
    # the pair; this guard stops a stale saved preset from measuring the folder
    # for a run that will never use the plan.
    if (
        config.normalise
        and config.normalise_params.album_mode
        and config.normalise_params.target_mode == "lufs"
    ):
        folders: dict[str, list[Path]] = {}
        for path in files:
            folders.setdefault(_album_folder(path, source_dir), []).append(path)
        for folder, folder_files in folders.items():
            try:
                folder_plan = build_album_plan(
                    [str(path) for path in folder_files],
                    target_lufs=config.normalise_params.target_lufs,
                    true_peak_ceiling=config.normalise_params.true_peak,
                    tolerance=config.normalise_params.tolerance,
                )
            except AudioSuiteError as exc:
                logger.error("Album measurement failed: %s", exc, exc_info=True)
                on_error(user_message_for(exc))
                return
            album_plans[folder] = folder_plan
            logger.info(
                "Album plan for %s: %.1f LUFS across %d track(s), %d limited",
                folder,
                folder_plan.album_lufs,
                len(folder_files),
                sum(1 for value in folder_plan.limited.values() if value),
            )
        # Changed in 2.7.0: the plans' per-track table is written beside the
        # run's own report, and a track outside the deviation window is named in
        # the batch report through the shared outcome channel (F-S5).  A report
        # write failure is logged, never raised: the audio work has not started.
        try:
            write_album_csv(album_plans, output_dir / ALBUM_REPORT_NAME)
        except OSError as exc:
            logger.warning("Could not write the album report: %s", exc)
        notes: list[str] = []
        for folder, folder_plan in album_plans.items():
            note = album_deviation_note(
                folder_plan, config.normalise_params.album_deviation_lu
            )
            if not note:
                continue
            notes.append(f"{folder}: {note}" if len(album_plans) > 1 else note)
        album_caveat = " ".join(notes)

    lock = threading.Lock()
    processed = [0]
    succeeded = [0]
    skipped = [0]
    errors = [0]
    log_entries: list[str] = []
    # Rows are keyed by source path and written in discovery order at the end:
    # workers finish in whatever order the disk allows, and a table that moves
    # between two identical runs is not diffable.
    decision_rows_by_path: dict[Path, list[dict[str, str]]] = {}

    # Changed in 3.2.0: every line a run writes about a file names it the way
    # the scan found it, so a recursive run's entries are attributable.  In
    # flat mode the relative name is the bare name, so those lines are the
    # lines 3.1.0 wrote.
    def _on_file_done(result: FileResult) -> None:
        processed[0] += 1
        rel = _relative_name(result.path, source_dir)
        if result.status == FileStatus.SKIPPED:
            skipped[0] += 1
            reason = result.error or "Already in completion registry"
            # The reason is shown verbatim: lowercasing the whole sentence
            # turned every format name and acronym in it into "mp3", "flac"
            # and "normalise stage" in the progress line while the run report
            # kept the original text.
            display = f"[SKIP] {rel} -- {reason}"
            log = f"[SKIP] {rel} | {reason}\n"
        elif result.status == FileStatus.ERROR:
            errors[0] += 1
            error_msg = result.error[:80] if result.error else "Unknown error"
            display = f"[ERROR] {rel}: {error_msg}"
            log = f"[ERROR] {rel} | {result.error}\n"
        else:
            succeeded[0] += 1
            log_lines = [f"[DONE] {rel}\n"]
            for stage in result.stages:
                log_lines.append(f"    [{stage.stage}] {stage.message}\n")
            log = "".join(log_lines)
            display = f"[DONE] {rel}"

        if result.best_audio is not None:
            decision_rows_by_path[result.path] = decision_rows(
                result.best_audio, str(rel), result.status.value
            )
            caveats = result.best_audio.caveats
            if caveats:
                record_caveats(DRIVER_TOOL_ID, "\n".join(caveats))

        log_entries.append(log)
        on_progress(
            processed=processed[0],
            total=len(files),
            succeeded=succeeded[0],
            skipped=skipped[0],
            errors=errors[0],
            display_text=display,
            log_text=log,
        )

    # Join an active undo batch if the caller opened one.  Worker threads
    # record tag snapshots against it via use_batch().
    undo_batch: str | None = get_active_batch_id()

    # Changed in 3.0.0: one stability record per run, shared by every worker
    # thread (F-M1).
    plugin_state = PluginRunState()

    worker = functools.partial(
        _worker_process,
        source_dir=source_dir,
        output_dir=output_dir,
        config=config,
        registry=registry,
        slot_queue=slot_queue,
        slot_vars=slot_vars,
        lock=lock,
        on_file_done=_on_file_done,
        processor=processor,
        undo_batch=undo_batch,
        album_plans=album_plans or None,
        plugin_state=plugin_state,
    )

    start = time.monotonic()

    logger.info("Starting pipeline with %d files", len(files))
    processor.process_batch(files, worker)
    logger.info("All files processed, calling on_complete")

    # Changed in 3.0.0: the run's one caveat, once every worker has finished -
    # the album window's note and any plugin the run had to skip (F-M1).
    record_caveats(DRIVER_TOOL_ID, album_caveat, plugin_state.caveat())

    # Changed in 2.9.0: the decisions table, in run order, on live and dry runs
    # alike (a Dry Run is still a report of a decision).  A write failure is a
    # warning: the audio work has already happened by this point.
    if config.auto_stages:
        ordered_rows = [
            row for path in files for row in decision_rows_by_path.get(path, ())
        ]
        write_decisions_csv(output_dir / DECISIONS_REPORT_NAME, ordered_rows)

    on_complete(
        total=len(files),
        processed=succeeded[0] + skipped[0] + errors[0],
        succeeded=succeeded[0],
        skipped=skipped[0],
        errors=errors[0],
        duration_secs=time.monotonic() - start,
        log_entries=log_entries,
        # Changed in 2.7.0: the same rows the CSV records, published to the
        # window so the Results tab can tabulate them without re-reading the
        # file the run just wrote (F-S6).
        album_rows=(() if not album_plans else tuple(album_csv_rows(album_plans))),
    )

    cleanup_expired_resources(max_age_hours=1)
