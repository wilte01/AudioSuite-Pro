"""file_processor.py — one edit script over a file or a folder.

Every file is decode -> edit chain -> save, with the source file left alone
unless ``in_place`` is set.  A copy run writes ``<stem>_edited.<fmt>`` beside
the source or in the output folder.  An in-place run keeps the source's WAV or
FLAC container, sample rate and bit depth, writes a temporary file first and
then records the original bytes in the active undo batch before replacing the
source.  A dry run decodes, validates and measures but creates no folder and
writes no file.

Changed in 3.6.0: new module — batch file processing for the Waveform Editor
(PLAN_2026-12-17_feature_roadmap.md WP-1).
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from audio_suite_shared.audio_formats import SUPPORTED_EXTENSIONS
from audio_suite_shared.batch_undo import (
    RevertResult,
    active_batch,
    record_audio_overwrite_snapshot,
    revert_batch_by_id,
)
from audio_suite_shared.exceptions import AudioSuiteError
from audio_suite_shared.waveform_edits import (
    EditError,
    EditReport,
    FloatBuffer,
)
from waveform_editor.core.audio_io import load_audio, write_audio
from waveform_editor.core.edit_script import (
    EditSpec,
    apply_edit_script,
    parse_edit_text,
)

#: Output format choices: keep the source format, or force WAV or FLAC.
FORMAT_CHOICES: tuple[str, ...] = ("auto", "wav", "flac")

#: Default output format choice.
DEFAULT_FORMAT = "auto"

#: Containers an in-place run can rewrite.
IN_PLACE_EXTENSIONS: tuple[str, ...] = (".wav", ".flac")

#: Suffix added to a source stem for output copies.
OUTPUT_SUFFIX = "_edited"

#: Undo operation recorded for an in-place write.
TAG_OPERATION = "waveform_edit"

__all__ = [
    "DEFAULT_FORMAT",
    "FORMAT_CHOICES",
    "IN_PLACE_EXTENSIONS",
    "OUTPUT_SUFFIX",
    "TAG_OPERATION",
    "BatchOptions",
    "BatchResult",
    "FileOutcome",
    "iter_audio_files",
    "output_format_for",
    "options_error",
    "output_path_for",
    "process_edit_files",
    "process_file",
    "process_files",
    "restore_in_place",
    "run_batch",
    "run_edit_batch",
    "save_copy",
    "save_in_place",
]


@dataclass(frozen=True)
class BatchOptions:
    """Options shared by every file in one batch.

    Attributes:
        edits: Comma-separated edit script, for example ``crop:0-10``.
        output_dir: Folder for output copies; empty writes beside the source.
        format: One of :data:`FORMAT_CHOICES`.
        in_place: Rewrite each WAV/FLAC source instead of making a copy.
    """

    edits: str
    output_dir: str = ""
    format: str = DEFAULT_FORMAT
    in_place: bool = False


def _rules_error(output_dir: str, fmt: str, in_place: bool) -> str:
    """Return why the output options conflict, or ``""``."""
    format_value = (fmt or "").strip().lower()
    if format_value not in FORMAT_CHOICES:
        return f"Format must be one of {', '.join(FORMAT_CHOICES)}, not {fmt!r}."
    if in_place and str(output_dir).strip():
        return "In-place rewriting cannot be combined with an output folder."
    if in_place and format_value != DEFAULT_FORMAT:
        return (
            "In-place rewriting keeps the source format; set Format to auto "
            "or untick In-place."
        )
    return ""


def options_error(
    edits: str,
    output_dir: str = "",
    fmt: str = DEFAULT_FORMAT,
    in_place: bool = False,
    *,
    require_edits: bool = True,
) -> str:
    """Return why a batch's edits and options are invalid, or ``""``.

    The card, the argument builder, the launcher parser and the file
    processor all call this one function, so a batch cannot be blocked in one
    place and allowed in another.  A window launch allows a blank edit
    script, so it passes ``require_edits=False``; a non-blank script is
    still checked in that case.

    Args:
        edits: Comma-separated edit script.
        output_dir: Output folder for copies; empty writes beside the source.
        fmt: Output format choice.
        in_place: Whether the run rewrites sources in place.
        require_edits: Whether a blank edit script is an error.

    Returns:
        The user-facing reason, or ``""`` when the options are usable.
    """
    if require_edits or (edits or "").strip():
        try:
            parse_edit_text(edits)
        except EditError as exc:
            return str(exc)
    return _rules_error(output_dir, fmt, in_place)


@dataclass(frozen=True)
class FileOutcome:
    """What happened to one source file.

    Attributes:
        source: The file that was read.
        output: The file written or planned; empty for a failure.
        status: ``"planned"``, ``"written"`` or ``"failed"``.
        error: Why the file failed, or empty.
        report: Measurements of the edited audio when the file was processed.
    """

    source: str
    output: str = ""
    status: str = "failed"
    error: str = ""
    report: EditReport | None = None

    def to_json(self) -> dict[str, str]:
        """Return the JSON shape published for this file.

        Returns:
            A mapping with ``source``, ``output``, ``status`` and ``error``.
        """
        return {
            "source": self.source,
            "output": self.output,
            "status": self.status,
            "error": self.error,
        }


@dataclass(frozen=True)
class BatchResult:
    """The outcomes of one batch run.

    Attributes:
        files: One :class:`FileOutcome` per attempted file, in order.
    """

    files: tuple[FileOutcome, ...]

    @property
    def total(self) -> int:
        """Return the number of files attempted."""
        return len(self.files)

    @property
    def processed(self) -> int:
        """Return the number of files attempted."""
        return len(self.files)

    @property
    def errors(self) -> int:
        """Return how many files failed."""
        return sum(1 for outcome in self.files if outcome.status == "failed")

    @property
    def written(self) -> int:
        """Return how many files were written."""
        return sum(1 for outcome in self.files if outcome.status == "written")

    @property
    def planned(self) -> int:
        """Return how many files a dry run planned to write."""
        return sum(1 for outcome in self.files if outcome.status == "planned")


def iter_audio_files(path: str | os.PathLike[str]) -> list[str]:
    """Return the audio files a batch should process for *path*.

    A file yields itself when its extension is supported.  A directory is
    walked recursively and its files are returned sorted, so a batch and its
    log are deterministic.

    Args:
        path: An audio file or a directory to scan.

    Returns:
        Sorted audio file paths; empty when the folder holds none.

    Raises:
        FileNotFoundError: If *path* does not exist.
    """
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Path does not exist: {path}")
    if target.is_file():
        return [str(target)] if target.suffix.lower() in SUPPORTED_EXTENSIONS else []
    found: list[str] = []
    for root, _dirs, files in os.walk(target):
        for name in files:
            if name.lower().endswith(SUPPORTED_EXTENSIONS):
                found.append(os.path.join(root, name))
    return sorted(found)


def output_format_for(source: Path, requested: str) -> str:
    """Return the output format for *source* under *requested*.

    Args:
        source: Source file path.
        requested: ``"auto"``, ``"wav"`` or ``"flac"``.

    Returns:
        ``"wav"`` or ``"flac"``.  Auto keeps WAV and FLAC sources in their own
        format and writes every other container as FLAC.

    Raises:
        EditError: If *requested* is not a supported choice.
    """
    choice = requested.strip().lower() or DEFAULT_FORMAT
    if choice not in FORMAT_CHOICES:
        raise EditError(
            f"Format must be one of {', '.join(FORMAT_CHOICES)}, not {requested!r}."
        )
    if choice in ("wav", "flac"):
        return choice
    suffix = source.suffix.lower()
    if suffix == ".wav":
        return "wav"
    if suffix == ".flac":
        return "flac"
    return "flac"


def output_path_for(source: Path, output_dir: str, fmt: str) -> Path:
    """Return the destination path for an output copy.

    Args:
        source: Source file path.
        output_dir: Output folder; blank writes beside the source.
        fmt: ``"wav"`` or ``"flac"``.

    Returns:
        ``<stem>_edited.<fmt>`` in *output_dir* or beside *source*.
    """
    folder = Path(output_dir) if output_dir.strip() else source.parent
    return folder / f"{source.stem}{OUTPUT_SUFFIX}.{fmt}"


def _write_atomic(
    destination: Path,
    audio: FloatBuffer,
    sample_rate: int,
    *,
    fmt: str,
    subtype: str | None,
    snapshot: bool,
) -> None:
    """Write *audio* to a temporary file, snapshot when asked, then replace."""
    temporary = destination.with_name(
        f".{destination.stem}.waveform_tmp{destination.suffix}"
    )
    temporary.unlink(missing_ok=True)
    try:
        write_audio(
            temporary,
            np.asarray(audio, dtype=np.float64),
            sample_rate,
            fmt=fmt,
            subtype=subtype,
        )
        if snapshot:
            record_audio_overwrite_snapshot(str(destination), TAG_OPERATION)
        os.replace(temporary, destination)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def save_copy(
    destination: str | os.PathLike[str],
    audio: FloatBuffer,
    sample_rate: int,
    *,
    fmt: str,
    subtype: str | None = None,
) -> Path:
    """Write edited audio to a new WAV or FLAC file with no snapshot.

    Args:
        destination: Output file path; missing parent folders are created.
        audio: ``(channels, samples)`` float64 buffer to write.
        sample_rate: Sample rate in frames per second.
        fmt: ``"WAV"`` or ``"FLAC"``.
        subtype: Source subtype to keep where the format supports it.

    Returns:
        The written destination path.

    Raises:
        EditError: If *fmt* is unknown or the write fails.
        OSError: If the destination folder cannot be created.
    """
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    _write_atomic(
        target,
        audio,
        sample_rate,
        fmt=fmt.upper(),
        subtype=subtype,
        snapshot=False,
    )
    return target


def save_in_place(
    source: str | os.PathLike[str],
    audio: FloatBuffer,
    sample_rate: int,
    *,
    subtype: str | None = None,
) -> str:
    """Replace a WAV or FLAC source inside one undo batch.

    The original bytes are recorded with ``record_audio_overwrite_snapshot``
    before the source is replaced, so ``restore_in_place`` can put them back.

    Args:
        source: WAV or FLAC file to replace.
        audio: ``(channels, samples)`` float64 buffer to write.
        sample_rate: Sample rate in frames per second.
        subtype: Source subtype to keep where the format supports it.

    Returns:
        The undo batch id that recorded the overwrite.

    Raises:
        EditError: If *source* is not WAV or FLAC or the write fails.
    """
    path = Path(source)
    suffix = path.suffix.lower()
    if suffix not in IN_PLACE_EXTENSIONS:
        raise EditError(
            "In-place rewriting keeps only WAV and FLAC files; use Save As "
            "for other formats."
        )
    fmt = "WAV" if suffix == ".wav" else "FLAC"
    with active_batch("waveform_editor", TAG_OPERATION) as batch_id:
        _write_atomic(
            path,
            audio,
            sample_rate,
            fmt=fmt,
            subtype=subtype,
            snapshot=True,
        )
    return batch_id


def restore_in_place(batch_id: str, db_path: str | Path | None = None) -> RevertResult:
    """Put a saved overwrite back byte for byte.

    Args:
        batch_id: The batch ``save_in_place`` returned.
        db_path: Undo-log database; ``None`` uses the shared default.

    Returns:
        The shared revert summary.
    """
    return revert_batch_by_id(batch_id, db_path=db_path)


def process_file(
    source: Path,
    specs: Sequence[EditSpec],
    options: BatchOptions,
    *,
    dry_run: bool,
) -> FileOutcome:
    """Decode, edit and save one file according to *options*.

    Args:
        source: Audio file to process.
        specs: Parsed edits to apply.
        options: Batch options.
        dry_run: When True, measure and plan without creating or writing.

    Returns:
        The file's outcome.

    Raises:
        EditError: If the edit chain or the output rules cannot be applied.
        OSError: If a file cannot be read or the output folder cannot be made.
        AudioSuiteError: If a decoder raises the shared audio error.
    """
    problem = _rules_error(options.output_dir, options.format, options.in_place)
    if problem:
        raise EditError(problem)
    if options.in_place:
        suffix = source.suffix.lower()
        if suffix not in IN_PLACE_EXTENSIONS:
            raise EditError(
                "In-place rewriting keeps only WAV and FLAC files; use copy "
                "mode for other formats."
            )
        fmt = "wav" if suffix == ".wav" else "flac"
        destination = source
    else:
        fmt = output_format_for(source, options.format)
        destination = output_path_for(source, options.output_dir, fmt)

    loaded = load_audio(source)
    result = apply_edit_script(loaded.audio, loaded.sample_rate, specs)
    status = "planned" if dry_run else "written"
    if not dry_run:
        if not options.in_place:
            destination.parent.mkdir(parents=True, exist_ok=True)
        _write_atomic(
            destination,
            result.audio,
            loaded.sample_rate,
            fmt=fmt.upper(),
            subtype=loaded.subtype,
            snapshot=options.in_place,
        )
    return FileOutcome(
        source=str(source),
        output=str(destination),
        status=status,
        error="",
        report=result.report,
    )


def process_files(
    files: Sequence[str | os.PathLike[str]],
    options: BatchOptions,
    *,
    dry_run: bool,
) -> BatchResult:
    """Process every file in *files*, recording per-file failures.

    Args:
        files: Source files to process.
        options: Batch options.
        dry_run: When True, measure and plan without creating or writing.

    Returns:
        The outcomes, one per file.

    Raises:
        EditError: If the edit script or format choice is invalid before any
            file is attempted.
    """
    problem = options_error(
        options.edits, options.output_dir, options.format, options.in_place
    )
    if problem:
        raise EditError(problem)
    specs = parse_edit_text(options.edits)
    outcomes: list[FileOutcome] = []
    for name in files:
        source = Path(name)
        try:
            outcome = process_file(source, specs, options, dry_run=dry_run)
        except (EditError, AudioSuiteError, OSError, ValueError) as exc:
            outcomes.append(
                FileOutcome(source=str(source), status="failed", error=str(exc))
            )
        else:
            outcomes.append(outcome)
    return BatchResult(files=tuple(outcomes))


def run_batch(
    path: str | os.PathLike[str],
    options: BatchOptions,
    *,
    dry_run: bool,
) -> BatchResult:
    """Walk *path* and process every supported audio file.

    Args:
        path: Audio file or folder to process.
        options: Batch options.
        dry_run: When True, measure and plan without creating or writing.

    Returns:
        The batch outcomes.

    Raises:
        FileNotFoundError: If *path* does not exist.
        EditError: If the edit script or format choice is invalid.
    """
    return process_files(iter_audio_files(path), options, dry_run=dry_run)


def process_edit_files(
    files: Sequence[str | os.PathLike[str]],
    options: BatchOptions,
    *,
    dry_run: bool,
) -> BatchResult:
    """Process *files*, opening one undo batch for a live in-place run.

    Args:
        files: Source files to process.
        options: Batch options.
        dry_run: When True, measure and plan without creating or writing.

    Returns:
        The batch outcomes.

    Raises:
        EditError: If the edit script or option combination is invalid.
    """
    if options.in_place and not dry_run:
        with active_batch("waveform_editor", TAG_OPERATION):
            return process_files(files, options, dry_run=dry_run)
    return process_files(files, options, dry_run=dry_run)


def run_edit_batch(
    path: str | os.PathLike[str],
    options: BatchOptions,
    *,
    dry_run: bool,
) -> BatchResult:
    """Walk *path* and process it, with the undo rule for in-place runs."""
    return process_edit_files(iter_audio_files(path), options, dry_run=dry_run)
