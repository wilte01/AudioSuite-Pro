"""
core/models.py
Data classes for the Stem Separator.

StemSeparationParams is the single source of truth for a run's settings: the
GUI, the CLI and the Master Driver all build one, and the processor reads only
this object.

Changed in 2.0.0: initial version (Sprint 6, Item 6.1).

Changed in 3.7.0: the model registry adds ``htdemucs_6s`` (guitar and piano),
``normalise_stems`` validates against the selected model or two-stem mode,
and the params carry the output format, bit depth and sample rate (WP-6).

Changed in 4.1.0: ``selected_stems`` resolves checkbox switches for a model or
two-stem mode and ``saved_stem_choice`` turns a saved stem set into the
headless selection, so the surfaces and the CLI share one stem rule (W4-5).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: Demucs' four-way split, in the order the model returns it.
STEM_NAMES: tuple[str, ...] = ("vocals", "drums", "bass", "other")

#: The two extra stems the six-stem model adds.
EXTRA_STEM_NAMES: tuple[str, ...] = ("guitar", "piano")

#: Every stem htdemucs_6s returns, in the model's order.
SIX_STEM_NAMES: tuple[str, ...] = (*STEM_NAMES, *EXTRA_STEM_NAMES)

#: The two stems a two-stem export writes: the vocal and everything else.
TWO_STEM_NAMES: tuple[str, ...] = ("vocals", "instrumental")

#: The default Demucs model.  ``htdemucs_ft`` is the fine-tuned variant: better
#: stems, roughly four times slower because it runs one model per stem.
#: ``htdemucs_6s`` is the six-stem model: it adds guitar and piano.
DEFAULT_MODEL: str = "htdemucs"
MODEL_CHOICES: tuple[str, ...] = ("htdemucs", "htdemucs_ft", "htdemucs_6s")

#: Stems each model returns, in canonical order.
MODEL_STEMS: dict[str, tuple[str, ...]] = {
    "htdemucs": STEM_NAMES,
    "htdemucs_ft": STEM_NAMES,
    "htdemucs_6s": SIX_STEM_NAMES,
}

#: Demucs operates at 44.1 kHz stereo; inputs are resampled to it.
MODEL_SAMPLE_RATE: int = 44100

#: Output containers the writer supports.
OUTPUT_FORMATS: tuple[str, ...] = ("wav", "flac")
DEFAULT_FORMAT: str = "wav"

#: Output bit-depth choices; ``"source"`` follows the input file.
BIT_DEPTH_CHOICES: tuple[str, ...] = ("source", "16", "24")
DEFAULT_BIT_DEPTH: str = "16"

#: Output sample-rate choices; ``"source"`` follows the input file.
SAMPLE_RATE_CHOICES: tuple[str, ...] = ("model", "source")
DEFAULT_SAMPLE_RATE: str = "model"

#: Filename of the optional recombined mix inside a track's output folder
#: for the default WAV format; :func:`mix_filename` gives the chosen format's.
MIX_FILENAME: str = "mix.wav"


def stems_for_model(model: str = DEFAULT_MODEL) -> tuple[str, ...]:
    """Return the stems *model* produces, in canonical order.

    Raises:
        ValueError: The model is not one of :data:`MODEL_CHOICES`.
    """
    stems = MODEL_STEMS.get(model)
    if stems is None:
        raise ValueError(f"unknown model {model!r}; choose from {list(MODEL_CHOICES)}")
    return stems


def selectable_stems(model: str = DEFAULT_MODEL) -> tuple[str, ...]:
    """Return the stems *model* offers, falling back to the four-stem list.

    The window and the Master Driver card use this to disable switches for
    stems the chosen model does not produce; an unknown or stale model name
    keeps the four-stem defaults instead of failing widget construction.
    """
    return MODEL_STEMS.get(model, STEM_NAMES)


def split_stem_list(text: str) -> tuple[str, ...]:
    """Split a comma-separated stem list into lower-cased, non-empty names."""
    return tuple(part.strip().lower() for part in text.split(",") if part.strip())


def output_suffix(output_format: str = DEFAULT_FORMAT) -> str:
    """Return the file suffix for *output_format* (``.wav`` or ``.flac``).

    Raises:
        ValueError: The format is not one of :data:`OUTPUT_FORMATS`.
    """
    if output_format not in OUTPUT_FORMATS:
        raise ValueError(
            f"unknown output format {output_format!r}; choose from "
            f"{list(OUTPUT_FORMATS)}"
        )
    return f".{output_format}"


def mix_filename(output_format: str = DEFAULT_FORMAT) -> str:
    """Return the mix filename for *output_format* (``mix.wav`` or ``mix.flac``)."""
    return f"mix{output_suffix(output_format)}"


def selected_stems(
    stem_switches: Mapping[str, object],
    model: str = DEFAULT_MODEL,
    two_stem: bool = False,
) -> tuple[str, ...]:
    """Return the stems the checkbox switches select for *model*.

    Args:
        stem_switches: Stem name to switch state; missing names count as off.
        model: Demucs model deciding which switches are selectable.
        two_stem: When true, returns :data:`TWO_STEM_NAMES` regardless of the
            switches.

    Returns:
        The selected names in canonical order; empty when none is selected.
    """
    if two_stem:
        return TWO_STEM_NAMES
    return tuple(
        stem for stem in selectable_stems(model) if bool(stem_switches.get(stem))
    )


def saved_stem_choice(
    saved: Sequence[str], model: str = DEFAULT_MODEL, two_stem: bool = False
) -> tuple[str, ...]:
    """Return the headless selection for a saved stem set.

    Args:
        saved: Saved stem names that were ticked.
        model: Demucs model deciding the selectable stems.
        two_stem: When true, returns an empty tuple, which selects both
            two-stem tracks.

    Returns:
        An empty tuple when every stem of the model is selected, otherwise
        the saved names the model offers in canonical order.

    Raises:
        ValueError: No saved stem name is valid for *model*.
    """
    if two_stem:
        return ()
    allowed = stems_for_model(model)
    picked = tuple(name for name in allowed if name in set(saved))
    if not picked:
        raise ValueError(
            f"no saved stem is valid for model {model!r}; "
            f"choose from {list(allowed)} or pass --stems"
        )
    return () if picked == allowed else picked


def normalise_stems(
    stems: tuple[str, ...] | list[str] | None,
    model: str = DEFAULT_MODEL,
    two_stem: bool = False,
) -> tuple[str, ...]:
    """Return the stems to export, validated and in canonical order.

    Args:
        stems: Requested stem names; ``None`` or an empty sequence selects
            every stem the model (or two-stem mode) produces.
        model: Demucs model the run uses; it decides the allowed stems.
        two_stem: Validate against the two-stem names instead of the model's.

    Returns:
        The requested stems in canonical order, duplicates removed.

    Raises:
        ValueError: The model is unknown, a requested name is not one of the
            allowed stems, or the selection is empty after de-duplication.
    """
    if two_stem:
        allowed = TWO_STEM_NAMES
        where = "two-stem mode"
    else:
        allowed = stems_for_model(model)
        where = f"model {model!r}"
    if not stems:
        return allowed
    unknown = sorted({stem for stem in stems if stem not in allowed})
    if unknown:
        raise ValueError(
            f"unknown stem(s) {unknown} for {where}; choose from {list(allowed)}"
        )
    selected = tuple(stem for stem in allowed if stem in set(stems))
    if not selected:
        raise ValueError("select at least one stem to export")
    return selected


@dataclass
class StemSeparationParams:
    """Everything a stem-separation run needs.

    Attributes:
        output_dir: Directory the per-track stem folders are written into.
            The source directory is never written to.
        stems: Stems to export; empty means every stem of the model (or both
            two-stem names when ``two_stem`` is set).
        model: Demucs model name, one of :data:`MODEL_CHOICES`.
        write_mix: Also write the mix — the sum of the exported stems.
        device: ``"auto"``, ``"cpu"`` or ``"cuda"``; see
            :func:`audio_suite_shared.gpu_utils.resolve_device`.
        dry_run: Report what would be written without loading the model or
            creating any file.
        two_stem: Export ``vocals`` and ``instrumental`` (the sum of every
            non-vocal stem) instead of the model's stems.
        output_format: ``"wav"`` or ``"flac"``, one of :data:`OUTPUT_FORMATS`.
        bit_depth: ``"source"``, ``"16"`` or ``"24"``; see
            :data:`BIT_DEPTH_CHOICES`.
        sample_rate: ``"model"`` or ``"source"``; see
            :data:`SAMPLE_RATE_CHOICES`.
    """

    output_dir: str = ""
    stems: tuple[str, ...] = ()
    model: str = DEFAULT_MODEL
    write_mix: bool = False
    device: str = "auto"
    dry_run: bool = False
    two_stem: bool = False
    output_format: str = DEFAULT_FORMAT
    bit_depth: str = DEFAULT_BIT_DEPTH
    sample_rate: str = DEFAULT_SAMPLE_RATE

    def resolved_stems(self) -> tuple[str, ...]:
        """Return the validated stem selection for this run."""
        return normalise_stems(self.stems, model=self.model, two_stem=self.two_stem)

    def validate(self) -> list[str]:
        """Return the problems that make this run impossible, as messages."""
        problems: list[str] = []
        if not self.output_dir.strip():
            problems.append("Choose an output directory for the separated stems.")
        if self.model not in MODEL_CHOICES:
            problems.append(
                f"Unknown model {self.model!r}; choose from {list(MODEL_CHOICES)}."
            )
        else:
            try:
                self.resolved_stems()
            except ValueError as exc:
                problems.append(str(exc))
        if self.output_format not in OUTPUT_FORMATS:
            problems.append(
                f"Unknown output format {self.output_format!r}; choose from "
                f"{list(OUTPUT_FORMATS)}."
            )
        if self.bit_depth not in BIT_DEPTH_CHOICES:
            problems.append(
                f"Unknown bit depth {self.bit_depth!r}; choose from "
                f"{list(BIT_DEPTH_CHOICES)}."
            )
        if self.sample_rate not in SAMPLE_RATE_CHOICES:
            problems.append(
                f"Unknown sample rate {self.sample_rate!r}; choose from "
                f"{list(SAMPLE_RATE_CHOICES)}."
            )
        return problems


@dataclass(frozen=True)
class SeparatedTrack:
    """The floats Demucs produced for one source file.

    Attributes:
        sample_rate: Rate of every array in ``stems`` (Demucs' 44.1 kHz).
        stems: Stem name to a ``(channels, samples)`` float array in -1..1.
        instrumental_gain_db: Peak-scaling gain, in dB, applied to the
            two-stem instrumental so it does not clip; ``0.0`` when the sum
            already fits (or the run is not two-stem).
    """

    sample_rate: int
    stems: dict[str, Any]
    instrumental_gain_db: float = 0.0

    def duration_seconds(self) -> float:
        """Return the length of the longest stem, in seconds."""
        if not self.stems:
            return 0.0
        longest = max(int(array.shape[-1]) for array in self.stems.values())
        return longest / float(self.sample_rate)
