"""album.py — album-mode loudness: one gain for a folder, applied per track.

Changed in 2.5.0: new module (PLAN_2026-11-03_2.5.0_feature_wave_1.md F-E1).
Changed in 2.7.0: the plan carries a per-track report (F-S5) - each track's
measured loudness and true peak, the gain it was given, and where that leaves it
against the album target - plus the CSV a run writes beside its report and the
caveat naming a track outside the deviation window.
Changed in 3.2.0: a recursive run plans each discovered folder as its own album,
so the per-track table takes one plan per folder and adds a ``folder`` column
only when a run planned more than one (REC-3).

Why a plan
----------
Per-file normalisation answers "how loud is *this* track?" and moves it to the
target.  An album is a different question: its loudness is the integrated
loudness of the *combined* signal (ReplayGain's own definition, which
``audio_suite_shared.audio_probe.measure_album_loudness`` already measures for
ReplayGain), and every track then moves by that one gain.  Measuring each track
and normalising it to the target would flatten the album's dynamics — the quiet
interlude and the loud finale would end up equally loud, which is the opposite
of what an album is.

So the plan is built once, for the folder, and consumed per track:

* :func:`build_album_plan` measures the album in one pass and each track's true
  peak, then gives every track the album gain.
* A track whose peak plus that gain would exceed the ceiling gets its *own*
  gain reduced, and is marked ``limited``.  The album's other tracks are never
  touched: silently re-targeting the album to protect one track would change
  the level of every file the user did not ask about.
* An album already within tolerance plans zero gains and says so, which is what
  keeps the Refinery's no-op rule intact — a zero gain writes nothing.

:func:`apply_album_gain` then writes one static gain.  It decodes nothing (the
plan already measured), pins the source's own sample rate and bit depth through
the normaliser's export arguments, and keeps the tags.  When a track is
``limited`` a limiter is inserted rather than a clamp, so the ceiling is held
without distorting the waveform's shape.
"""

from __future__ import annotations

import csv
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from audio_suite_shared import audio_formats, audio_probe
from audio_suite_shared.batch_undo import record_tag_edit_snapshot
from audio_suite_shared.exceptions import AudioFormatError

# Changed in 2.5.0: the resolver moved to audio_suite_shared.ffmpeg (D-38).
from audio_suite_shared.ffmpeg import FFMPEG_PATH
from audio_suite_shared.run_outcome import shortfall
from audio_suite_shared.secure_subprocess import run_secure_subprocess
from audio_suite_shared.tag_helper import read_tags_raw, write_tags_raw

from .normalizer import _codec_args, _preserve_args

#: A gain this small is not a change.  Writing the file would re-encode it for
#: nothing, and the pipeline's no-op rule is what keeps a re-run byte-identical.
GAIN_EPSILON_DB = 0.01

#: How far, in LU, a track may end up from the album target before the run says
#: so.  An album is deliberately not flat: a quiet interlude is supposed to sit
#: below a loud finale, so the window flags the outlier rather than the spread.
DEVIATION_LU_DEFAULT = 3.0

#: The per-track table's columns, in the order the CSV writes them.
REPORT_COLUMNS: tuple[str, ...] = (
    "file",
    "album_lufs",
    "track_lufs",
    "track_tp",
    "applied_gain_db",
    "limited",
    "deviation_lu",
)


@dataclass(frozen=True)
class AlbumTrack:
    """One track's measured place in the album report.

    Every figure is a measurement of that track, not a value the render was
    asked for: ``track_lufs`` and ``track_tp`` come from the decode the plan
    already runs for the ceiling check, and ``deviation_lu`` is where the track
    ends after its own gain, not where it started.

    Attributes:
        file: The file's own name, extension included.
        track_lufs: Measured integrated loudness before the gain, or ``None``
            when FFmpeg could not gate the track (digital silence).
        track_tp: Measured true peak before the gain, in dBTP; ``None`` on the
            same terms as ``track_lufs``.
        applied_gain_db: The gain this track was given - the album's, or its own
            when the ceiling limited it; 0.0 when the run changes nothing.
        limited: Whether the ceiling, not the album, decided that gain.
        deviation_lu: ``track_lufs + applied_gain_db - target_lufs``, or
            ``None`` when the track could not be measured.
    """

    file: str
    track_lufs: float | None
    track_tp: float | None
    applied_gain_db: float
    limited: bool
    deviation_lu: float | None


@dataclass(frozen=True)
class AlbumPlan:
    """One album's loudness decision, for every track in the folder.

    Attributes:
        album_lufs: Integrated loudness of the folder's combined signal.
        target_lufs: The integrated-loudness target the album was planned for.
        true_peak_ceiling: The true-peak ceiling in dBTP every track must hold.
        gains: Planned gain in dB per track, keyed by :func:`plan_key`.
        limited: Whether the ceiling, not the album, decided that track's gain.
        album_true_peak: The combined signal's true peak, when FFmpeg reported
            one; ``None`` when it printed none.
        notes: Human-readable remarks for the run log — a limited track, an
            album already on target, a track with no measurable peak.
        tracks: One report row per track, in album order.
    """

    album_lufs: float
    target_lufs: float
    true_peak_ceiling: float
    gains: dict[str, float]
    limited: dict[str, bool]
    album_true_peak: float | None
    notes: tuple[str, ...] = ()
    tracks: tuple[AlbumTrack, ...] = ()


def plan_key(path: str | os.PathLike[str]) -> str:
    """Return the key a plan stores *path* under.

    One spelling for both sides of the plan: ``C:/Music/a.wav`` and
    ``C:\\Music\\a.wav`` must not be two different tracks.
    """
    return os.path.normpath(str(path))


def _track_measurement(
    path: str,
) -> tuple[float | None, float | None, str | None]:
    """Measure one track once, for the ceiling check and for the report.

    Integrated loudness and true peak come from the same FFmpeg pass, so the
    per-track report costs no extra decode.

    Returns:
        ``(integrated_lufs, peak_dbtp, problem)``.  A track FFmpeg cannot gate
        (digital silence) has neither figure, so the ceiling cannot limit it;
        the reason is returned for the plan's notes rather than raised, because
        one silent track must not abort an album.
    """
    try:
        measured = audio_probe.measure_loudness(path, ffmpeg=FFMPEG_PATH)
    except AudioFormatError as exc:
        return None, None, f"{os.path.basename(path)}: no true peak available ({exc})"
    return measured.integrated_lufs, measured.true_peak_dbtp, None


def build_album_plan(
    paths: Sequence[str | os.PathLike[str]],
    *,
    target_lufs: float,
    true_peak_ceiling: float = -1.5,
    tolerance: float = 0.5,
) -> AlbumPlan:
    """Measure one folder as an album and decide every track's gain.

    Args:
        paths: The folder's tracks, in album order.
        target_lufs: Integrated-loudness target for the album.
        true_peak_ceiling: True-peak ceiling in dBTP.
        tolerance: A difference this small between the album and the target is
            no adjustment at all, matching the per-file stage's rule.

    Returns:
        The plan.  ``gains`` carries one entry per track and ``limited`` says
        which of those the ceiling decided.

    Raises:
        AudioFormatError: No paths were given, one is unreadable, or the
            combined signal could not be measured.
        AudioExternalToolError: FFmpeg could not be run.
    """
    keys = [plan_key(path) for path in paths]
    album = audio_probe.measure_album_loudness(keys, ffmpeg=FFMPEG_PATH)

    notes: list[str] = []
    measurements: dict[str, tuple[float | None, float | None]] = {}

    def _measure(key: str) -> tuple[float | None, float | None]:
        """Measure one track once, remembering it for the report."""
        if key not in measurements:
            lufs, peak, problem = _track_measurement(key)
            measurements[key] = (lufs, peak)
            if problem is not None:
                notes.append(problem)
        return measurements[key]

    if abs(target_lufs - album.integrated_lufs) <= tolerance:
        notes.append(
            f"Album loudness {album.integrated_lufs:.1f} LUFS is already within "
            f"{tolerance:g} LU of the {target_lufs:.1f} LUFS target - "
            "nothing to apply."
        )
        zero_gains = {key: 0.0 for key in keys}
        no_limits = {key: False for key in keys}
        for key in keys:
            _measure(key)
        return AlbumPlan(
            album_lufs=album.integrated_lufs,
            target_lufs=target_lufs,
            true_peak_ceiling=true_peak_ceiling,
            gains=zero_gains,
            limited=no_limits,
            album_true_peak=album.true_peak_dbtp,
            notes=tuple(notes),
            tracks=_report_rows(keys, zero_gains, no_limits, measurements, target_lufs),
        )

    album_gain = target_lufs - album.integrated_lufs
    gains: dict[str, float] = {}
    limited: dict[str, bool] = {}
    limited_tracks: list[str] = []

    for key in keys:
        _track_lufs, peak = _measure(key)
        gain = album_gain
        is_limited = False
        if peak is not None and peak + gain > true_peak_ceiling:
            # Only this track's gain moves.  Never the album's.
            gain = true_peak_ceiling - peak
            is_limited = True
            limited_tracks.append(os.path.basename(key))
        gains[key] = gain
        limited[key] = is_limited

    if limited_tracks:
        notes.append(
            f"{len(limited_tracks)} track(s) limited to the "
            f"{true_peak_ceiling:g} dBTP ceiling: {', '.join(limited_tracks)}; "
            "the album gain for the other tracks is unchanged."
        )

    return AlbumPlan(
        album_lufs=album.integrated_lufs,
        target_lufs=target_lufs,
        true_peak_ceiling=true_peak_ceiling,
        gains=gains,
        limited=limited,
        album_true_peak=album.true_peak_dbtp,
        notes=tuple(notes),
        tracks=_report_rows(keys, gains, limited, measurements, target_lufs),
    )


def _gain_chain(gain_db: float, *, limit: bool, true_peak_ceiling: float) -> str:
    """Return the ``-af`` chain for one static album gain.

    A limited track gets ``alimiter`` rather than a clamp: the ceiling is held
    by reducing peaks above it, not by flattening every sample at it.
    """
    chain = f"volume={gain_db:.2f}dB"
    if limit:
        linear = 10 ** (true_peak_ceiling / 20.0)
        chain += f",alimiter=limit={linear:.4f}:level=false"
    return chain


def _static_gain_codec(
    file_path: str, *, lossless_output: bool
) -> tuple[str, list[str]]:
    """Resolve the encoder one static-gain rewrite uses.

    The normaliser's tuned encoders answer first; a container it has no entry
    for is refused with exactly the message a per-file normalise gives.  A peak
    target is lossless-first, so it asks the shared format matrix for the
    container's own encoder rather than adding a second codec table here; the
    depth is pinned separately by the caller.

    Args:
        file_path: The file being written; only its extension is read.
        lossless_output: Look beyond the normaliser's encoders to the matrix.

    Returns:
        Tuple of FFmpeg codec name and parameter list.

    Raises:
        AudioFormatError: No encoder covers the destination.
    """
    try:
        return _codec_args(file_path)
    except AudioFormatError:
        if not lossless_output:
            raise
        ext = os.path.splitext(file_path)[1]
        return audio_formats.ffmpeg_encoder_args(ext)


def apply_static_gain(
    path: str,
    gain_db: float,
    *,
    output: str | None = None,
    dry_run: bool = False,
    limit: bool = False,
    true_peak_ceiling: float = -1.5,
    record_snapshot: bool = True,
    lossless_output: bool = False,
) -> bool:
    """Apply one static gain to one file, optionally holding a ceiling.

    This is the suite's one implementation of "move this file by a fixed number
    of dB": it reads the source's tags and audio parameters, re-encodes once and
    swaps the result in atomically.  ``limit`` inserts ``alimiter``, so a gain
    that would pass the ceiling is held rather than clamped.

    Changed in 2.6.0 (F-E2): split out of :func:`apply_album_gain`, which was
    its only caller; the Refinery's peak-target mode is the second, so the
    limiter, the tag rewrite and the depth preservation have one home.

    Args:
        path: The source file.
        gain_db: The static gain to apply, in dB.
        output: Where to write; ``None`` replaces *path* in place.
        dry_run: Plan only — nothing is written and ``False`` is returned.
        limit: Insert the limiter, because the ceiling decided this gain.
        true_peak_ceiling: The ceiling the limiter holds, in dBTP.
        record_snapshot: Record an undo snapshot against the output.  The
            Refinery pipeline records its own, so it passes ``False``.
        lossless_output: Resolve a container the normaliser has no tuned
            encoder for through the shared format matrix.  Off by default, so a
            rewrite into an unencodable container still reports the
            normaliser's own refusal; the Refinery's peak target turns it on
            because it is lossless-first.

    Returns:
        ``True`` when a file was written, ``False`` when the gain was too small
        to matter or the run was a dry run.

    Raises:
        AudioFormatError: The destination has no encoder.
        subprocess.CalledProcessError: FFmpeg rejected the encode.
        Exception: Any other IO or mutagen error; the temp file is removed.
    """
    if abs(gain_db) < GAIN_EPSILON_DB or dry_run:
        return False

    destination = output or path
    codec, extra = _static_gain_codec(destination, lossless_output=lossless_output)
    ext = os.path.splitext(destination)[1].lower()
    # Keep an integer-PCM source's depth: the WAV/AIFF muxers default to 16-bit,
    # so a 24-bit master would be truncated by the rewrite (F-10 class).  Empty
    # for every container that carries no integer depth.
    capability = audio_formats.FORMAT_MATRIX.get(ext)
    depth_args = (
        audio_formats.preserve_depth_params(ext, path)
        if capability is not None and capability.depth_codecs
        else []
    )
    temp_out = destination + f".albtmp{ext}"
    # Tags and audio parameters come from the source: on a copy-out run the
    # destination does not exist yet, so reading it would silently lose the
    # tags and the source's own sample rate.
    original_tags = read_tags_raw(path)

    command = [
        FFMPEG_PATH,
        "-hide_banner",
        "-y",
        "-i",
        path,
        "-af",
        _gain_chain(gain_db, limit=limit, true_peak_ceiling=true_peak_ceiling),
        "-c:a",
        codec,
        *extra,
        *_preserve_args(path, codec),
        *depth_args,
        temp_out,
    ]

    try:
        run_secure_subprocess(command[0], command[1:], capture_output=True, check=True)
        write_tags_raw(temp_out, original_tags, record_snapshot=False)
        if record_snapshot:
            record_tag_edit_snapshot(destination, "album_gain")
        os.replace(temp_out, destination)
    except Exception:
        if os.path.exists(temp_out):
            os.remove(temp_out)
        raise
    return True


def apply_album_gain(
    path: str,
    gain_db: float,
    *,
    output: str | None = None,
    dry_run: bool = False,
    limit: bool = False,
    true_peak_ceiling: float = -1.5,
    record_snapshot: bool = True,
) -> bool:
    """Apply one planned album gain to one track.

    A thin name over :func:`apply_static_gain`: the album caller reads what it
    means, and exactly one implementation stands behind both.

    Args:
        path: The source track.
        gain_db: The gain the plan decided for it.
        output: Where to write; ``None`` replaces *path* in place.
        dry_run: Plan only - nothing is written and ``False`` is returned.
        limit: Insert the limiter, because the ceiling decided this gain.
        true_peak_ceiling: The ceiling the limiter holds, in dBTP.
        record_snapshot: Record an undo snapshot against the output.  The
            Refinery pipeline records its own, so it passes ``False``.

    Returns:
        ``True`` when a file was written, ``False`` when the gain was too small
        to matter or the run was a dry run.
    """
    return apply_static_gain(
        path,
        gain_db,
        output=output,
        dry_run=dry_run,
        limit=limit,
        true_peak_ceiling=true_peak_ceiling,
        record_snapshot=record_snapshot,
    )


def _report_rows(
    keys: Sequence[str],
    gains: dict[str, float],
    limited: dict[str, bool],
    measurements: dict[str, tuple[float | None, float | None]],
    target_lufs: float,
) -> tuple[AlbumTrack, ...]:
    """Build one report row per track, in album order.

    Args:
        keys: The plan's keys, in album order.
        gains: The gain decided for each track.
        limited: Whether the ceiling decided each track's gain.
        measurements: Each track's measured ``(lufs, true_peak)``.
        target_lufs: The album's integrated-loudness target.

    Returns:
        One row per key, carrying where the track ends after its own gain.
    """
    rows: list[AlbumTrack] = []
    for key in keys:
        lufs, peak = measurements.get(key, (None, None))
        gain = gains[key]
        rows.append(
            AlbumTrack(
                file=os.path.basename(key),
                track_lufs=lufs,
                track_tp=peak,
                applied_gain_db=gain,
                limited=limited[key],
                deviation_lu=None if lufs is None else (lufs + gain) - target_lufs,
            )
        )
    return tuple(rows)


def album_deviation_note(plan: AlbumPlan, window: float = DEVIATION_LU_DEFAULT) -> str:
    """Name the tracks the album's one gain left outside *window* LU.

    An album is not meant to be flat, so this reports the outlier rather than
    the spread: a track that needed its own gain, or that sat far from the
    album's average, is named with the figure the run can be checked against.

    Args:
        plan: The album plan, with its per-track rows.
        window: How many LU from the target a track may sit before it is named.

    Returns:
        One caveat line naming the tracks outside the window, or ``""`` when
        every measurable track is inside it.
    """
    flagged = [
        Path(row.file).stem
        for row in plan.tracks
        if row.deviation_lu is not None and abs(row.deviation_lu) > window
    ]
    if not flagged:
        return ""
    verb = "sits" if len(flagged) == 1 else "sit"
    return (
        shortfall(
            len(flagged),
            len(plan.tracks),
            "track",
            f"{verb} more than {window:.1f} LU from the album target",
        )
        + ": "
        + ", ".join(flagged)
    )


def album_csv_rows(plans: Mapping[str, AlbumPlan]) -> list[dict[str, str]]:
    """Return the per-track table as text rows, ready for the CSV.

    Two decimal places throughout, because the figures are measurements a user
    compares against a meter rather than values to be re-computed.

    Changed in 3.2.0: a recursive run plans each discovered folder as its own
    album (REC-3), so *plans* maps a folder label to that folder's plan.  One
    plan writes exactly the columns 2.7.0 wrote; two or more put ``folder``
    first, because a bare file name no longer says which album it belongs to.

    Args:
        plans: The planned folders, in discovery order, keyed by the label the
            run shows - ``"."`` for files directly in the scanned folder.

    Returns:
        One mapping per track, keyed by :data:`REPORT_COLUMNS`, plus ``folder``
        when more than one folder was planned.
    """
    rows: list[dict[str, str]] = []
    with_folder = len(plans) > 1
    for folder, plan in plans.items():
        for row in plan.tracks:
            values = {
                "file": row.file,
                "album_lufs": f"{plan.album_lufs:.2f}",
                "track_lufs": "" if row.track_lufs is None else f"{row.track_lufs:.2f}",
                "track_tp": "" if row.track_tp is None else f"{row.track_tp:.2f}",
                "applied_gain_db": f"{row.applied_gain_db:.2f}",
                "limited": "yes" if row.limited else "no",
                "deviation_lu": (
                    "" if row.deviation_lu is None else f"{row.deviation_lu:.2f}"
                ),
            }
            rows.append({"folder": folder, **values} if with_folder else values)
    return rows


def write_album_csv(
    plans: Mapping[str, AlbumPlan], destination: str | os.PathLike[str]
) -> Path:
    """Write the per-track table for *plans* to *destination*.

    The file sits beside the run's own report, so a run's numbers stay in one
    folder whether it was written to the source or to an output directory.

    Changed in 3.2.0: the table covers every folder the run planned, adding the
    ``folder`` column only when there is more than one (REC-3).

    Args:
        plans: The planned folders, in discovery order.
        destination: The CSV path to write.

    Returns:
        The path written.
    """
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ("folder", *REPORT_COLUMNS) if len(plans) > 1 else REPORT_COLUMNS
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(album_csv_rows(plans))
    return path


def plan_payload(plan: AlbumPlan) -> dict[str, Any]:
    """Return a JSON-ready view of *plan* for a run report or a log line."""
    return {
        "album_lufs": round(plan.album_lufs, 2),
        "target_lufs": plan.target_lufs,
        "true_peak_ceiling": plan.true_peak_ceiling,
        "album_true_peak": plan.album_true_peak,
        "gains": {key: round(gain, 2) for key, gain in plan.gains.items()},
        "limited": dict(plan.limited),
        "notes": list(plan.notes),
    }
