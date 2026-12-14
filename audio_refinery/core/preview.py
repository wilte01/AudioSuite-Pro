"""core/preview.py
The Setup panel's two read-only measurements, as one implementation each.

The Setup panel offers two actions that measure and write nothing:

* **Preview decisions** (Best Audio) measures a file, or a capped sample of a
  folder, with the same :func:`audio_refinery.core.best_audio.decide` the run
  calls, and reports the decisions as text.  It names the file and the time each
  measurement came from, so a value is never shown as if it were the run's own
  (contract rule A10).
* **Analyse noise** measures the folder's first file with the batch's own
  detectors through :func:`noise_reduction.core.noise_reducer.analyse_noise`.

Two windows show that panel - the standalone Audio Refinery and the Master
Driver's REFINE tab - so both measurements live here and both hosts call them.
Neither starts a run, touches a registry, or writes audio or a report.

Changed in 3.4.0: created.  The preview was a method of ``AudioRefineryApp``, so
the Master Driver's embedded tab had no way to reach it and built its button
permanently disabled.
Changed in 3.4.0: ``best_audio_preview`` takes ``on_progress``.  Decoding a
folder's worth of files takes seconds, and the panel ran it on the Tk thread
with no sign of work, so the button looked dead.  The callback runs on the
worker thread, so it may only post to a queue - never touch a widget.
Changed in 3.4.0: ``noise_report`` takes the same ``on_progress``, because its
one decode froze the window the same way.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from pydub import AudioSegment

from audio_refinery.core.best_audio import decide, decision_text
from audio_refinery.core.models import StageConfig
from audio_suite_shared.audio_formats import SUPPORTED_EXTENSIONS
from audio_suite_shared.exceptions import map_to_audio_error, user_message_for
from audio_suite_shared.file_discovery import find_audio_files

logger = logging.getLogger(__name__)

#: How many files the preview measures.  A preview is a sample, and one decode
#: per file is the whole cost; the run itself measures every file.
PREVIEW_FILE_CAP = 25

#: Shown when nothing would be decided, so an empty list is never silent.
NO_AUTO_STAGES = (
    "Tick Best Audio, or tick Auto on a stage, to preview what it would decide."
)
#: Shown when there is nothing to measure yet.
NO_SOURCE = "Choose a source folder first."
#: Shown when the chosen folder holds no file the suite supports.
NO_FILES = "No supported audio files to preview."

#: Called once per file, before that file is measured.  It runs on the worker
#: thread, so an implementation may queue the news but must not draw it.
ProgressCallback = Callable[[int, int, str], None]


def best_audio_preview(
    source: str,
    config: StageConfig,
    *,
    recursive: bool = False,
    on_progress: ProgressCallback | None = None,
) -> str:
    """Report what Best Audio would decide, without writing anything.

    Args:
        source: A folder or a single file.  A folder is sampled up to
            :data:`PREVIEW_FILE_CAP` files.
        config: The run configuration the decisions are taken from.
        recursive: Whether the folder scan includes sub-folders, so the preview
            reads what the run would read.
        on_progress: Called as ``(index, total, file name)`` before each file is
            measured, so a window can show that work is progressing.

    Returns:
        The report text, one line per file: the name, the time the measurement
        came from, and the decisions.  A folder that cannot be read, or a file
        that will not decode, is a line of that report rather than an exception.
    """
    if not config.auto_stages:
        return NO_AUTO_STAGES
    selected = source.strip()
    if not selected or not Path(selected).exists():
        return NO_SOURCE

    root = Path(selected)
    if root.is_dir():
        try:
            names = sorted(
                find_audio_files(str(root), SUPPORTED_EXTENSIONS, recursive=recursive)
            )
        # A folder that cannot be read is a report line, not a crash, and the
        # reason is what the user needs on screen.
        except OSError as exc:
            mapped = map_to_audio_error(exc)
            logger.warning("Preview could not read %s: %s", selected, mapped)
            return f"Could not read that folder: {user_message_for(mapped)}"
        paths = [root / name for name in names[:PREVIEW_FILE_CAP]]
    else:
        paths = [root]

    if not paths:
        return NO_FILES

    total = len(paths)
    lines: list[str] = []
    for index, path in enumerate(paths, start=1):
        if on_progress is not None:
            on_progress(index, total, path.name)
        try:
            plan = decide(AudioSegment.from_file(str(path)), path, config)
        # A file that will not decode is a report line, not a crash; the rest
        # of the folder is still worth previewing.
        except Exception as exc:  # noqa: BLE001 - reported in the panel, not raised
            mapped = map_to_audio_error(exc)
            logger.error("Preview failed for %s: %s", path.name, mapped)
            lines.append(f"{path.name}: could not measure ({user_message_for(mapped)})")
            continue
        lines.append(
            f"{path.name} (measured {plan.source.measured_at}): {decision_text(plan)}"
        )
    if total == PREVIEW_FILE_CAP:
        lines.append(
            f"Previewed the first {PREVIEW_FILE_CAP} files; "
            "the run measures every file."
        )
    return "\n".join(lines)


def noise_report(
    source: str,
    config: StageConfig,
    *,
    on_progress: ProgressCallback | None = None,
) -> str:
    """Report what the noise detectors measure in the folder's first file.

    Read-only by construction: one decode, the batch's own ``detect_hum`` and
    ``detect_noise_profile`` through ``analyse_noise``, and a line of text.  It
    starts no run, touches no registry and writes no file, so a user can measure
    before deciding to enable the stage.

    Args:
        source: The chosen source folder.  Its first supported file is measured,
            which is the file a run reaches first.
        config: The run configuration whose hum and gate settings are measured
            against.
        on_progress: Called as ``(1, 1, file name)`` before the file is measured,
            so a window can show that work is progressing.  It runs on the
            worker thread, so it may queue the news but must not draw it.

    Returns:
        The report line, or the reason there is nothing to measure.  A file that
        will not decode is a line of the report rather than an exception.
    """
    selected = source.strip()
    if not selected or not Path(selected).is_dir():
        return NO_SOURCE

    root = Path(selected)
    try:
        names = sorted(find_audio_files(str(root), SUPPORTED_EXTENSIONS))
    # A folder that cannot be read is a report line, not a crash.
    except OSError as exc:
        mapped = map_to_audio_error(exc)
        logger.warning("Noise analysis could not read %s: %s", selected, mapped)
        return f"Could not read that folder: {user_message_for(mapped)}"
    if not names:
        return "No supported audio files in that folder."

    name = names[0]
    if on_progress is not None:
        on_progress(1, 1, name)
    params = config.noise_reduction_params
    try:
        # Imported here so the Best Audio preview does not pull the noise stack.
        from noise_reduction.core.noise_reducer import analyse_noise

        analysis = analyse_noise(
            AudioSegment.from_file(str(root / name)),
            hum_harmonics=params.hum_harmonics,
            gate_threshold_db=params.gate_threshold_db,
        )
    # A file that will not decode is a report line, not a crash, and nothing has
    # been written at this point.
    except Exception as exc:  # noqa: BLE001 - reported in the panel, not raised
        mapped = map_to_audio_error(exc)
        logger.error("Noise analysis failed for %s: %s", name, mapped, exc_info=True)
        return f"Could not analyse {name}: {user_message_for(mapped)}"
    return analysis.describe(name)
