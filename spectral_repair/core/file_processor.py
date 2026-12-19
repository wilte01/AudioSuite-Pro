"""file_processor.py — one repair as a folder batch, with the suite's guarantees.

The per-file sequence (temp copy, tag preservation, byte-level undo snapshot,
depth-pinned export, copy back) is ``BaseFileProcessor``'s in-place workflow;
this module supplies the spectral repair that runs inside it, so a batch shares
the guarantees every other in-place repair already has.  A file whose selection
covers no cells is *not* rewritten, exactly as a clean file in the declipper is
left alone.

The batch runs one file at a time on purpose: a ten-minute file's analysis is a
large complex array, and four of them at once is how a folder run turns into a
swap storm.  The CLI reports the same counters a pooled run would.

Changed in 3.0.0: new module — the band repair, its folder batch and the
selection grammar a saved operation is written in (F-M2 order #5).  The sample
and PCM arrays name their dtype and bind their numpy results to typed locals,
so the 3.11 leg's numpy 1.26 stubs accept the module.
Changed in 3.3.1: the file loop checks the shared stop signal.
Changed in 3.6.0: adds ``apply_to_regions`` and ``settings_for_region`` so the
window can repair an ordered list of regions and report each one (WP-2).
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from queue import Queue
from typing import Any

import numpy as np
import numpy.typing as npt
from pydub import AudioSegment

from audio_suite_shared.audio_formats import export_segment
from audio_suite_shared.file_processor_base import BaseFileProcessor, InplaceDspResult
from audio_suite_shared.run_stop import stop_requested, stopped_note
from audio_suite_shared.tag_helper import (
    SUPPORTED_EXTENSIONS,
    read_tags_raw,
    write_tags_raw,
)
from spectral_repair.core.ops import (
    HEAL_METHODS,
    OpsError,
    RegionReport,
    RenderedBand,
    RepairReport,
    as_region_report,
    attenuate,
    heal,
    replace_from,
    with_rendered,
)
from spectral_repair.core.selection import (
    SelectionError,
    TimeFreqSelection,
    check_mask,
)
from spectral_repair.core.stft import (
    DEFAULT_HOP_LENGTH,
    DEFAULT_N_FFT,
    DEFAULT_WINDOW,
    Spectrogram,
    analyse,
    synthesise,
)

logger = logging.getLogger(__name__)

#: The operations a saved repair may name.  ``replace`` needs a donor file,
#: which is why it is the one operation carrying a second path.
OPERATIONS: tuple[str, ...] = ("attenuate", "heal", "replace")

#: Progress label shown while the repair runs.
DSP_LABEL = "Repairing the spectrogram"

#: Undo operation recorded for a live write.
TAG_OPERATION = "spectral_edit"


def parse_band(text: str) -> tuple[float, float]:
    """Parse ``"LOW-HIGH"`` hertz into a band.

    Args:
        text: A band such as ``"50-60"`` or ``"1000 - 2500"``.

    Returns:
        ``(low_hz, high_hz)``.

    Raises:
        ValueError: If the text is not two numbers with the lower first.
    """
    parts = text.split("-")
    if len(parts) != 2:
        raise ValueError(
            f"A band is written LOW-HIGH in hertz, for example 50-60; got {text!r}."
        )
    try:
        low, high = (float(part.strip()) for part in parts)
    except ValueError as exc:
        raise ValueError(
            f"A band is written LOW-HIGH in hertz, for example 50-60; got {text!r}."
        ) from exc
    if low < 0.0 or high <= low:
        raise ValueError(
            f"The band must rise from a non-negative frequency, got {text!r}."
        )
    return low, high


def format_band(low_hz: float, high_hz: float) -> str:
    """Return a band the way :func:`parse_band` accepts it.

    Args:
        low_hz: Lower edge in hertz.
        high_hz: Upper edge in hertz.

    Returns:
        ``"LOW-HIGH"`` with the values' shortest useful spelling.
    """
    return f"{low_hz:g}-{high_hz:g}"


@dataclass(frozen=True)
class RepairSettings:
    """One saved repair, as the window and the command both describe it.

    Attributes:
        operation: One of :data:`OPERATIONS`.
        band_low_hz: Lower edge of the selection in hertz.
        band_high_hz: Upper edge of the selection in hertz.
        start_s: Where the selection starts, in seconds.
        end_s: Where it ends; ``0`` means to the end of each file.
        attenuation_db: Gain applied by ``attenuate``; zero or negative.
        method: Fill direction for ``heal``, one of :data:`HEAL_METHODS`.
        source_path: Donor file for ``replace``; empty for the other two.
        n_fft: FFT window size in samples.
        hop_length: Samples between frames.
        window: Analysis window name.
    """

    operation: str = "attenuate"
    band_low_hz: float = 50.0
    band_high_hz: float = 60.0
    start_s: float = 0.0
    end_s: float = 0.0
    attenuation_db: float = -12.0
    method: str = "interpolate"
    source_path: str = ""
    n_fft: int = DEFAULT_N_FFT
    hop_length: int = DEFAULT_HOP_LENGTH
    window: str = DEFAULT_WINDOW

    def __post_init__(self) -> None:
        """Refuse a repair no engine could carry out.

        Raises:
            ValueError: If an operation, a band, a time, a gain or a method is
                not one this tool can honour.
        """
        if self.operation not in OPERATIONS:
            raise ValueError(
                f"Unknown operation {self.operation!r}; use one of "
                f"{', '.join(OPERATIONS)}."
            )
        if self.band_low_hz < 0.0 or self.band_high_hz <= self.band_low_hz:
            raise ValueError(
                "The band must rise from a non-negative frequency, got "
                f"{self.band_low_hz:g}-{self.band_high_hz:g} Hz."
            )
        if self.start_s < 0.0:
            raise ValueError(f"The start must not be negative, not {self.start_s}.")
        if self.end_s and self.end_s <= self.start_s:
            raise ValueError(
                f"The end ({self.end_s:.3f}s) must be later than the start "
                f"({self.start_s:.3f}s)."
            )
        if self.operation == "attenuate" and self.attenuation_db > 0.0:
            raise ValueError(
                "An attenuation lowers a band and cannot boost it: use 0 dB or "
                f"less, not {self.attenuation_db:+.1f} dB."
            )
        if self.operation == "heal" and self.method not in HEAL_METHODS:
            raise ValueError(
                f"Unknown heal method {self.method!r}; use one of "
                f"{', '.join(HEAL_METHODS)}."
            )
        if self.operation == "replace" and not self.source_path:
            raise ValueError("A replacement needs a donor file to copy from.")

    @property
    def band_text(self) -> str:
        """Return the band as ``"LOW-HIGH"`` hertz."""
        return format_band(self.band_low_hz, self.band_high_hz)

    def describe(self) -> str:
        """Return the one-line description the report and the window show."""
        if self.operation == "attenuate":
            action = f"Attenuate {self.band_text} Hz by {self.attenuation_db:.1f} dB"
        elif self.operation == "heal":
            action = f"Heal {self.band_text} Hz ({self.method})"
        else:
            action = f"Replace {self.band_text} Hz from {Path(self.source_path).name}"
        if self.start_s or self.end_s:
            end = f"{self.end_s:.2f}s" if self.end_s else "the end"
            action += f" between {self.start_s:.2f}s and {end}"
        return action

    def describe_regions(self, count: int) -> str:
        """Return a one-line description of a repair over *count* regions."""
        noun = "region" if count == 1 else "regions"
        if self.operation == "attenuate":
            return f"Attenuate {count} {noun} by {self.attenuation_db:.1f} dB"
        if self.operation == "heal":
            return f"Heal {count} {noun} ({self.method})"
        return f"Replace {count} {noun} from {Path(self.source_path).name}"

    def describe_report(self, report: RepairReport) -> str:
        """Return the one-line description of *report*'s repair."""
        return (
            self.describe_regions(len(report.regions))
            if report.regions
            else self.describe()
        )


@dataclass(frozen=True)
class SegmentRepairResult:
    """What one file's repair did.

    Attributes:
        audio: The repaired audio (the input itself when nothing changed).
        was_modified: Whether the repair wrote any cell.
        action: The human-readable line the progress report shows.
        report: The measured report, or ``None`` when nothing was measured.
        channels: How many channels were analysed.
    """

    audio: AudioSegment
    was_modified: bool
    action: str
    report: RepairReport | None = None
    channels: int = 1


@dataclass(frozen=True)
class SavedRepair:
    """What one hand save wrote, with the measurement of the written audio.

    Attributes:
        path: The file that was replaced.
        rendered: The selection before and after in the audio written to it,
            or ``None`` when the caller supplied no repair to measure.
    """

    path: Path
    rendered: RenderedBand | None = None


def _selection_for(
    settings: RepairSettings, spectrogram: Spectrogram
) -> TimeFreqSelection:
    """Return the settings' selection resolved against *spectrogram*."""
    duration = spectrogram.length / float(spectrogram.sample_rate)
    end_s = settings.end_s if settings.end_s > 0.0 else duration
    return TimeFreqSelection(
        start_s=settings.start_s,
        end_s=end_s,
        low_hz=settings.band_low_hz,
        high_hz=settings.band_high_hz,
    )


def mask_for(spectrograms: Sequence[Spectrogram], settings: RepairSettings) -> Any:
    """Return the selection's mask on the document's shared grid.

    Args:
        spectrograms: One analysis per channel; the first one defines the grid.
        settings: The repair whose band and time window are wanted.

    Returns:
        A boolean mask shaped like every spectrogram's data.

    Raises:
        SelectionError: If the region covers no cells.
    """
    if not spectrograms:
        raise SelectionError("A repair needs at least one analysed channel.")
    selection = _selection_for(settings, spectrograms[0])
    mask = selection.mask(spectrograms[0])
    if not mask.any():
        raise SelectionError(
            f"The selection ({settings.band_text} Hz) covers no cells in this file."
        )
    return mask


def _mean(first: float, second: float) -> float:
    """Return the mean of two measured levels."""
    return (first + second) / 2.0


def combine_reports(reports: Sequence[RepairReport]) -> RepairReport:
    """Fold per-channel reports into one.

    Cell counts add, because each channel's cells really were written.  Band and
    neighbour levels are averaged, because a dB figure summed across channels
    would report a louder source as a bigger repair.

    Args:
        reports: One report per channel.

    Returns:
        The combined report.

    Raises:
        ValueError: If there is nothing to combine.
    """
    if not reports:
        raise ValueError("At least one channel report is needed.")
    first = reports[0]
    if len(reports) == 1:
        return first
    return RepairReport(
        operation=first.operation,
        cells_changed=sum(report.cells_changed for report in reports),
        bins_changed=max(report.bins_changed for report in reports),
        frames_changed=max(report.frames_changed for report in reports),
        band_before_db=float(np.mean([r.band_before_db for r in reports])),
        band_after_db=float(np.mean([r.band_after_db for r in reports])),
        neighbour_change_db=float(np.mean([r.neighbour_change_db for r in reports])),
    )


def analyse_segment(
    audio: AudioSegment, settings: RepairSettings
) -> tuple[Spectrogram, ...]:
    """Analyse every channel of *audio* on one grid.

    Args:
        audio: The audio to analyse.
        settings: The analysis parameters.

    Returns:
        One spectrogram per channel.
    """
    channels = audio.split_to_mono() if audio.channels > 1 else [audio]
    return tuple(
        analyse(
            _samples(channel),
            audio.frame_rate,
            n_fft=settings.n_fft,
            hop_length=settings.hop_length,
            window=settings.window,
        )
        for channel in channels
    )


def _samples(segment: AudioSegment) -> npt.NDArray[np.float64]:
    """Return a mono segment's samples as floats in [-1, 1)."""
    raw = np.asarray(segment.get_array_of_samples(), dtype=np.float64)
    if segment.sample_width == 1:
        return (raw - 128.0) / 128.0
    scale = float(1 << (8 * segment.sample_width - 1))
    return raw / scale


def _pcm_bytes(samples: npt.NDArray[np.float64], sample_width: int) -> npt.NDArray[Any]:
    """Return *samples* as raw little-endian PCM of *sample_width* bytes."""
    if sample_width == 1:
        single: npt.NDArray[Any] = np.clip(
            np.round(samples * 128.0 + 128.0), 0, 255
        ).astype(np.uint8)
        return single
    scale = float(1 << (8 * sample_width - 1))
    integers = np.clip(np.round(samples * scale), -scale, scale - 1).astype(np.int32)
    pcm: npt.NDArray[Any] = integers.astype(np.int32)
    if sample_width == 2:
        pcm = integers.astype(np.int16)
    elif sample_width == 3:
        pcm = integers.astype("<i4").view(np.uint8).reshape(-1, 4)[:, :3].reshape(-1)
    return pcm


def segment_from_spectrograms(
    template: AudioSegment, spectrograms: Sequence[Spectrogram]
) -> AudioSegment:
    """Render analyses back to audio with *template*'s rate and depth.

    Args:
        template: The source segment, which carries the rate, depth and channel
            count to restore.
        spectrograms: One spectrogram per channel, in channel order.

    Returns:
        The rendered audio.
    """
    channels = [
        AudioSegment(
            data=_pcm_bytes(synthesise(spec), template.sample_width).tobytes(),
            sample_width=template.sample_width,
            frame_rate=template.frame_rate,
            channels=1,
        )
        for spec in spectrograms
    ]
    if len(channels) == 1:
        return channels[0]
    return AudioSegment.from_mono_audiosegments(*channels)


def rendered_band_db(audio: AudioSegment, settings: RepairSettings) -> float:
    """Measure the user's band in *audio*, in dB.

    The audio is analysed on the repair's own grid, then every cell whose
    frequency falls inside the selection is summed by energy across channels.
    Two choices make the figure honest rather than a restatement of the mask:
    the band is taken literally, so the leakage either side of the cells the
    operation wrote is counted, and a frame counts when any of its samples
    reach the selection, so the frame straddling the window's start - which
    the mask does not edit and whose audio the listener hears - is included
    instead of being dropped as "outside".

    Args:
        audio: The audio to measure - the source, or what an edit rendered.
        settings: The repair whose band, time window and grid are wanted.

    Returns:
        The band's energy in dB, floored at -240 dB so a silent band is a
        number rather than ``-inf``.
    """
    total = 0.0
    for spectrogram in analyse_segment(audio, settings):
        selection = _selection_for(settings, spectrogram)
        bins = (spectrogram.frequencies >= selection.low_hz) & (
            spectrogram.frequencies <= selection.high_hz
        )
        half_window = spectrogram.n_fft / (2.0 * spectrogram.sample_rate)
        frames = ((spectrogram.times + half_window) >= selection.start_s) & (
            (spectrogram.times - half_window) <= selection.end_s
        )
        if not bins.any() or not frames.any():
            return -240.0
        cells = spectrogram.data[np.ix_(bins, frames)]
        total += float(np.sum(np.abs(cells) ** 2))
    return float(10.0 * np.log10(max(total, 1e-24)))


def measure_rendered(
    source: AudioSegment, repaired: AudioSegment, settings: RepairSettings
) -> RenderedBand:
    """Measure the selection in the source and in the audio an edit rendered.

    This is the figure a listener hears, as opposed to the mask figure the
    operation reports: the band's leakage keeps some of its energy in the
    cells beside the selection, so the audio falls less than the mask asks
    for, and a report shows both numbers instead of the larger one alone.

    Args:
        source: The audio as it was opened.
        repaired: The audio the edit renders.
        settings: The repair whose band and time window are measured.

    Returns:
        Both levels, in dB.
    """
    return RenderedBand(
        before_db=rendered_band_db(source, settings),
        after_db=rendered_band_db(repaired, settings),
    )


def save_repair(
    source: str | Path,
    template: AudioSegment,
    spectrograms: Sequence[Spectrogram],
    settings: RepairSettings | None = None,
) -> SavedRepair:
    """Render the document over *source* in place, with the suite's guarantees.

    The export pins the source's depth, tags are carried across, and the
    original bytes are snapshotted into the active undo batch first - the same
    sequence the in-place workflow performs per file, for the one file a user
    edited by hand.

    The band is measured here, in the audio this call renders, so the figure a
    report shows is the one the written file actually holds rather than the
    mask's request.

    Args:
        source: The file to replace.
        template: The audio that was opened, for its rate and depth.
        spectrograms: The document's current analyses, one per channel.
        settings: The repair the document holds; when given, the written audio
            is measured and returned with it.

    Returns:
        The path written, with the audio's measurement when *settings* was
        supplied.

    Raises:
        OSError: If the file cannot be written.
    """
    from spectral_repair.core.undo import snapshot

    target = Path(source)
    temporary = target.with_name(f"{target.stem}.spectral_tmp{target.suffix}")
    rendered_audio = segment_from_spectrograms(template, spectrograms)
    rendered = (
        measure_rendered(template, rendered_audio, settings)
        if settings is not None
        else None
    )
    export_segment(rendered_audio, temporary, str(target))
    try:
        write_tags_raw(
            str(temporary), read_tags_raw(str(target)), record_snapshot=False
        )
        snapshot(target)
        os.replace(temporary, target)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return SavedRepair(target, rendered)


def _donor_spectrograms(
    settings: RepairSettings, channels: int, reference: Sequence[Spectrogram]
) -> tuple[Spectrogram, ...] | None:
    """Return the donor's analyses, or None when the operation needs none."""
    if settings.operation != "replace":
        return None
    donor = AudioSegment.from_file(settings.source_path)
    specs = analyse_segment(donor, settings)
    if len(specs) < channels:
        raise OpsError(
            f"The donor has {len(specs)} channel(s) but the source has {channels}."
        )
    for spec, wanted in zip(specs, reference, strict=False):
        if spec.data.shape != wanted.data.shape:
            raise OpsError(
                "The donor is not on the same grid as the source: "
                f"{spec.data.shape} against {wanted.data.shape}. Choose a donor of "
                "the same length and sample rate."
            )
    return specs


def settings_for_region(
    settings: RepairSettings, region: TimeFreqSelection
) -> RepairSettings:
    """Return *settings* with its selection replaced by *region*."""
    return replace(
        settings,
        band_low_hz=region.low_hz,
        band_high_hz=region.high_hz,
        start_s=region.start_s,
        end_s=region.end_s,
    )


def _apply_mask(
    spectrograms: Sequence[Spectrogram],
    settings: RepairSettings,
    mask: Any,
    donors: Sequence[Spectrogram] | None,
) -> tuple[tuple[Spectrogram, ...], RepairReport]:
    """Apply *settings* to every channel with one resolved mask."""
    edited: list[Spectrogram] = []
    reports: list[RepairReport] = []
    for index, spectrogram in enumerate(spectrograms):
        if settings.operation == "attenuate":
            result, report = attenuate(spectrogram, mask, settings.attenuation_db)
        elif settings.operation == "heal":
            result, report = heal(spectrogram, mask, method=settings.method)
        else:
            if not donors or index >= len(donors):
                raise OpsError("A replacement needs a donor channel for each channel.")
            result, report = replace_from(spectrogram, mask, donors[index])
        edited.append(result)
        reports.append(report)
    return tuple(edited), combine_reports(reports)


def apply_to_spectrograms(
    spectrograms: Sequence[Spectrogram],
    settings: RepairSettings,
    *,
    donors: Sequence[Spectrogram] | None = None,
) -> tuple[tuple[Spectrogram, ...], RepairReport]:
    """Apply one repair to every channel, with one shared mask.

    Args:
        spectrograms: One analysis per channel.
        settings: The repair to apply.
        donors: The donor's analyses for ``replace``, in channel order.

    Returns:
        ``(edited_spectrograms, combined_report)``.

    Raises:
        SelectionError: If the selection covers no cells.
        OpsError: If a replacement has no usable donor.
    """
    mask = mask_for(spectrograms, settings)
    return _apply_mask(spectrograms, settings, mask, donors)


def apply_to_regions(
    spectrograms: Sequence[Spectrogram],
    settings: RepairSettings,
    regions: Sequence[TimeFreqSelection],
    *,
    donors: Sequence[Spectrogram] | None = None,
) -> tuple[tuple[Spectrogram, ...], RepairReport]:
    """Apply one repair to every region in order and name each report.

    Args:
        spectrograms: One analysis per channel.
        settings: The operation and its parameters.
        regions: The regions to repair, in order.
        donors: The donor's analyses for ``replace``, in channel order.

    Returns:
        ``(edited_spectrograms, combined_report)``; the report carries one
        :class:`RegionReport` per region in :attr:`RepairReport.regions`.

    Raises:
        SelectionError: If no region is given, one covers no cells, or two
            regions overlap.
        OpsError: If a replacement has no usable donor.
    """
    if not spectrograms:
        raise SelectionError("A repair needs at least one analysed channel.")
    if not regions:
        raise SelectionError("A repair needs at least one region.")
    bins, frames = spectrograms[0].data.shape
    resolved: list[tuple[str, Any]] = []
    for index, region in enumerate(regions):
        label = f"Region {index + 1}: {region.describe()}"
        try:
            mask = check_mask(region.mask(spectrograms[0]), (bins, frames))
        except SelectionError as exc:
            raise SelectionError(f"{label}: {exc}") from exc
        for previous_label, previous_mask in resolved:
            if np.logical_and(mask, previous_mask).any():
                raise SelectionError(
                    f"{label} overlaps {previous_label}; regions must not overlap."
                )
        resolved.append((label, mask))
    current = tuple(spectrograms)
    region_reports: list[RegionReport] = []
    for label, mask in resolved:
        current, report = _apply_mask(current, settings, mask, donors)
        region_reports.append(as_region_report(label, report))
    aggregate = RepairReport(
        operation=settings.operation,
        cells_changed=sum(item.cells_changed for item in region_reports),
        bins_changed=max(item.bins_changed for item in region_reports),
        frames_changed=max(item.frames_changed for item in region_reports),
        band_before_db=float(np.mean([item.band_before_db for item in region_reports])),
        band_after_db=float(np.mean([item.band_after_db for item in region_reports])),
        neighbour_change_db=float(
            np.mean([item.neighbour_change_db for item in region_reports])
        ),
        regions=tuple(region_reports),
    )
    return current, aggregate


def repair_segment(
    audio: AudioSegment, settings: RepairSettings
) -> SegmentRepairResult:
    """Repair one decoded file, or report why it was left alone.

    A selection that matches no cell - a band above Nyquist, a window past the
    end of a short file - is a *skip*, not an error: a folder run's selection is
    written once for files of different lengths.

    Args:
        audio: The decoded source.
        settings: The repair to apply.

    Returns:
        What the repair did, with the repaired audio.
    """
    channels = audio.channels
    spectrograms = analyse_segment(audio, settings)
    try:
        donors = _donor_spectrograms(settings, channels, spectrograms)
        edited, report = apply_to_spectrograms(spectrograms, settings, donors=donors)
    except SelectionError as exc:
        return SegmentRepairResult(
            audio=audio,
            was_modified=False,
            action=f"Skipped - {exc}",
            channels=channels,
        )

    if settings.operation == "attenuate" and report.cells_changed == 0:
        return SegmentRepairResult(
            audio=audio,
            was_modified=False,
            action="Skipped - the selection changed no cells",
            channels=channels,
        )

    rendered_audio = segment_from_spectrograms(audio, edited)
    rendered = measure_rendered(audio, rendered_audio, settings)
    action = (
        f"{settings.describe()}: {report.cells_changed} cells in "
        f"{report.bins_changed} bins x {report.frames_changed} frames, band "
        f"{report.removed_db:+.1f} dB in the mask / "
        f"{rendered.change_db:+.1f} dB in the audio, neighbours "
        f"{report.neighbour_change_db:+.1f} dB"
    )
    return SegmentRepairResult(
        audio=rendered_audio,
        was_modified=True,
        action=action,
        report=with_rendered(report, rendered),
        channels=channels,
    )


class _HeadlessSlot:
    """Stand-in for a worker-slot label when no window is drawing one."""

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


def _make_dsp(
    settings: RepairSettings,
) -> Callable[[AudioSegment], InplaceDspResult]:
    """Adapt the spectral repair to the shared in-place workflow."""

    def _run_dsp(audio: AudioSegment) -> InplaceDspResult:
        result = repair_segment(audio, settings)
        if not result.was_modified:
            return InplaceDspResult(
                audio=result.audio, was_modified=False, action=result.action
            )
        return InplaceDspResult(
            audio=result.audio,
            was_modified=True,
            action=result.action,
            repaired_suffix=" - Repaired",
        )

    return _run_dsp


def run_spectral_repair(
    dir_path: str,
    settings: RepairSettings,
    is_dry_run: bool,
    on_progress: Callable[..., None] | None = None,
    on_complete: Callable[..., None] | None = None,
    on_error: Callable[[str], None] | None = None,
    slot_vars: list[Any] | None = None,
    slot_queue: Queue[int] | None = None,
    max_workers: int | None = None,
) -> None:
    """Apply one saved repair to every audio file in *dir_path*.

    Args:
        dir_path: Folder to process.
        settings: The saved repair.
        is_dry_run: When True, measure and report but write nothing.
        on_progress: ``(processed, total, succeeded, skipped, errors,
            display_text)`` per finished file.
        on_complete: ``(total, processed, succeeded, skipped, errors,
            duration_secs, log_entries)`` once, after every file.
        on_error: Fatal-error callback taking one message.
        slot_vars: The window's worker labels, when it has them.  This batch
            runs one file at a time, so it keeps its own single slot and this
            is unused; it is accepted so every in-place tool answers the same
            call.
        slot_queue: The window's slot pool, likewise unused.
        max_workers: Worker count requested by the caller; the analysis is
            memory-bound, so the batch stays at one file at a time.
    """
    del on_progress, slot_vars, slot_queue, max_workers
    processor = BaseFileProcessor(max_workers=1, operation_type="spectral_repair")
    files = processor.discover_audio_files(dir_path, SUPPORTED_EXTENSIONS)
    complete: Callable[..., None] = on_complete or (lambda **_kwargs: None)
    error: Callable[[str], None] = on_error or (lambda _message: None)
    if not files:
        error(f"No supported audio files found in {dir_path}")
        return

    counters = {"succeeded": 0, "skipped": 0, "errors": 0}
    log_entries: list[str] = []
    lock = threading.Lock()
    # The caller's slot labels are dropped above: this batch keeps one slot of
    # its own, and ``del`` on a parameter must not be followed by a local of
    # the same name.
    worker_labels: list[Any] = [_HeadlessSlot()]
    worker_slots: Queue[int] = Queue()
    worker_slots.put(0)

    def _report(status: str, display_text: str, log_text: str) -> None:
        """Count one finished file; called with the batch lock held."""
        # The workflow calls this while it holds *lock*, so counting here must
        # not take it again: a plain ``threading.Lock`` is not reentrant, and
        # re-acquiring it deadlocked the first batch run.
        if status == "ERROR":
            counters["errors"] += 1
        elif status == "SKIP":
            counters["skipped"] += 1
        else:
            counters["succeeded"] += 1
        log_entries.append(log_text)

    started = time.monotonic()
    temp_dir = Path(dir_path) / ".spectral_repair_tmp"
    temp_dir.mkdir(exist_ok=True)
    try:
        for index, name in enumerate(files):
            if stop_requested():
                log_entries.append(stopped_note(len(files) - index))
                break
            processor.process_audio_file_inplace(
                name,
                dir_path,
                str(temp_dir),
                worker_labels,
                worker_slots,
                lock,
                _report,
                run_dsp=_make_dsp(settings),
                dsp_label=DSP_LABEL,
                tag_operation=TAG_OPERATION,
                is_dry_run=is_dry_run,
            )
    finally:
        for leftover in temp_dir.glob("*"):
            try:
                leftover.unlink()
            except OSError:  # pragma: no cover - a leftover is cleaned next run
                logger.debug("Could not remove %s", leftover, exc_info=True)
        temp_dir.rmdir()

    complete(
        total=len(files),
        processed=sum(counters.values()),
        succeeded=counters["succeeded"],
        skipped=counters["skipped"],
        errors=counters["errors"],
        duration_secs=time.monotonic() - started,
        log_entries=log_entries,
    )


__all__ = [
    "DSP_LABEL",
    "OPERATIONS",
    "RepairSettings",
    "SavedRepair",
    "SegmentRepairResult",
    "TAG_OPERATION",
    "analyse_segment",
    "apply_to_regions",
    "apply_to_spectrograms",
    "combine_reports",
    "format_band",
    "mask_for",
    "measure_rendered",
    "parse_band",
    "rendered_band_db",
    "repair_segment",
    "run_spectral_repair",
    "save_repair",
    "segment_from_spectrograms",
    "settings_for_region",
]
