"""card_order.py — One sentence per utility card on its place in the run.

The Utilities tab's display order is the sequential batch order.  Steps depend
on each other (the Converter writes the files Library Statistics scans, and a
tag update changes the names the Reorganizer's patterns see), so each card
carries one sentence that explains where it sits and what it waits for.

Changed in 3.4.0: initial version — the run-order notes shown on every card and
the order line the batch report prints.
"""

from __future__ import annotations

from collections.abc import Iterable

#: The one-sentence place in the run for every built-in utility card.
RUN_ORDER_NOTES: dict[str, str] = {
    "asx_extractor": (
        "Runs first: extracts the playlist's tracks into the library so every "
        "later step sees them."
    ),
    "cd_ripper": (
        "Runs in Convert & Import after ASX extraction, writing ripped tracks "
        "before conversion."
    ),
    "cue_sheet": (
        "Runs after the CD ripper, writing the folder's sheet from the tracks "
        "already present."
    ),
    "converter": (
        "Runs before analysis: it writes the converted files that Library "
        "Statistics and the viewer then scan."
    ),
    "album_art_normalizer": (
        "Runs in Tags & Artwork before artwork embedding, resizing the image "
        "files the Artwork Extractor then embeds."
    ),
    "artwork": (
        "Runs after album art normalisation, embedding the cover the tag steps expect."
    ),
    "tag_editor": (
        "Runs before the field updater, so its edits are the tags the later steps read."
    ),
    "tag_field_updater": (
        "Runs after Tag Editor and before Undo Tag Edits, updating fields from "
        "tags or filenames."
    ),
    "undo_tag_edits": (
        "Runs in Tags & Artwork as an on-demand undo window and has no batch "
        "step of its own."
    ),
    "library_stats": (
        "Runs after conversion so its scan sees the converted files and final tags."
    ),
    "spectral_viewer": (
        "Runs in Analysis & Inspection after conversion; with an export folder "
        "it writes one image per file."
    ),
    "channel_tools": (
        "Runs in Repair & Processing before duplicate scanning, applying the "
        "channel rule to the files."
    ),
    "duplicate_finder": (
        "Runs after the repair steps so it compares the final files and can "
        "quarantine copies."
    ),
    "pitch_time": (
        "Runs before restoration, changing speed or pitch on the selected files."
    ),
    "restoration": (
        "Runs after Pitch / Time so restoration cleans the audio that step produced."
    ),
    "spectral_repair": (
        "Runs after Restoration, applying its saved spectral edit to the folder."
    ),
    "stem_separator": (
        "Runs after the repair steps, writing each track's stems into its own "
        "subfolder."
    ),
    "audio_joiner": (
        "Runs in Organise & File Handling before the Reorganizer, joining the "
        "files it is given."
    ),
    "file_reorganizer": (
        "Runs after Audio Joiner, moving or copying files into the tag-driven "
        "folders the splitter then uses."
    ),
    "track_splitter": ("Runs last, splitting the organised recordings into tracks."),
    "example_tool": ("Runs last as a plugin step, after every built-in utility."),
}


def run_order_note(tool_id: str) -> str:
    """Return the one-sentence run-order note for *tool_id*.

    Args:
        tool_id: Manifest id of the utility tool.

    Returns:
        The declared sentence, or a generic plugin sentence for a tool the
        built-in map does not name.
    """
    return RUN_ORDER_NOTES.get(
        tool_id,
        "Runs at its place in the Utilities tab order, after the steps above it.",
    )


def format_run_order(names: Iterable[str]) -> str:
    """Return the batch report's order line for the given step names.

    Args:
        names: Step names in the order the batch runs them.

    Returns:
        ``Order: Name -> Name -> ...`` (empty steps give an empty line).
    """
    ordered = list(names)
    if not ordered:
        return ""
    return "Order: " + " \u2192 ".join(ordered)
