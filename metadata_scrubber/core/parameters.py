"""core/parameters.py — Metadata Scrubber's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-1).
The standalone Setup tab and the Master Driver card build their scope and
preservation switches from these definitions, so the label, order, default and
saved key cannot drift apart.  The custom-tag checklist belongs to the window
only: the batch handshake carries no kept-tag flag, so the card carries a note
naming the window instead of pretending to edit the shared checklist.
"""

from __future__ import annotations

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import ParameterSpec

#: Shared config key holding the scan scope.
RECURSIVE_KEY = "metadata_scrubber_recursive"

#: Shared config keys holding the three preservation switches.
PRESERVE_LYRICS_KEY = "metadata_scrubber_preserve_lyrics"
PRESERVE_ALBUM_ARTIST_KEY = "metadata_scrubber_preserve_album_artist"
PRESERVE_EMBEDDED_ART_KEY = "metadata_scrubber_preserve_embedded_art"

#: Shared config key holding the custom-tag checklist kept by the last live run.
KEPT_TAGS_KEY = "metadata_scrubber_kept_tags"

#: Heading above the dynamic custom-tag checklist in the standalone window.
KEPT_TAGS_LABEL = "Select Custom Tags to Preserve:"

#: Card note naming the window-only custom-tag checklist.
CUSTOM_TAGS_CARD_NOTE = (
    "Note: Custom tags are chosen in the Metadata Scrubber window's tag checklist."
)

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)

PRESERVE_LYRICS = ParameterSpec(
    key="preserve_lyrics",
    label="Preserve Lyrics (USLT/SYLT)",
    kind="switch",
    default=True,
    saved_key=PRESERVE_LYRICS_KEY,
)

PRESERVE_ALBUM_ARTIST = ParameterSpec(
    key="preserve_album_artist",
    label="Preserve Album Artist (TPE2)",
    kind="switch",
    default=True,
    saved_key=PRESERVE_ALBUM_ARTIST_KEY,
)

PRESERVE_EMBEDDED_ART = ParameterSpec(
    key="preserve_embedded_art",
    label="Preserve Embedded Art (APIC)",
    kind="switch",
    default=True,
    saved_key=PRESERVE_EMBEDDED_ART_KEY,
)

#: The three preservation switches in the order both surfaces show them.
PRESERVE_SWITCHES: tuple[ParameterSpec, ...] = (
    PRESERVE_LYRICS,
    PRESERVE_ALBUM_ARTIST,
    PRESERVE_EMBEDDED_ART,
)

#: The four switches in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (RECURSIVE, *PRESERVE_SWITCHES)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "scrubber_recursive",
    "preserve_lyrics": "scrubber_preserve_lyrics",
    "preserve_album_artist": "scrubber_preserve_album_artist",
    "preserve_embedded_art": "scrubber_preserve_embedded_art",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}
