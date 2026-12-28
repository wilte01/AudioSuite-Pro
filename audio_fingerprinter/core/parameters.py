"""core/parameters.py — Audio Fingerprinter's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W2-6).
The standalone window and the Master Driver card both build their rows from
these specifications, so the label, order, masking, bounds, step and card
state variable cannot drift apart.  The scan scope, the release region and the
maximum analysis length are saved in the shared preference store; the two
credentials live in their encrypted stores and the remaining values stay
session settings.  The Maximum Length share also corrects the old card's
step-5 slider, which stored the default 120 as 121.
Changed in 4.1.0: all twelve non-credential settings share the tool's saved
store through explicit card state-variable names, the region key is the
actual ``mbid_region`` key, and the credential keys name their encrypted
stores (audit).
"""

from __future__ import annotations

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import ParameterSpec

#: Browse dialog title shown by both surfaces for the fpcalc binary.
FPCALC_DIALOG_TITLE = "Select fpcalc Executable"

#: File types offered by that Browse dialog.
FPCALC_FILETYPES: tuple[tuple[str, str], ...] = (
    ("Executable", "*.exe"),
    ("All files", "*.*"),
)

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key="fingerprinter_recursive",
)

FPCALC = ParameterSpec(
    key="fpcalc",
    label="fpcalc Binary (auto-detected if empty):",
    kind="folder",
    default="",
    saved_key="fingerprinter_fpcalc",
)

LOOKUP = ParameterSpec(
    key="lookup",
    label="Look up tracks in the AcoustID database",
    kind="switch",
    default=True,
    saved_key="fingerprinter_lookup",
)

API_KEY = ParameterSpec(
    key="api_key",
    label="AcoustID API Key:",
    kind="text",
    default="",
    saved_key="acoustid_api_key",
)

WRITE_TAGS = ParameterSpec(
    key="write_tags",
    label="Write AcoustID tags to matched files",
    kind="switch",
    default=False,
    saved_key="fingerprinter_write_tags",
)

WRITE_MBIDS = ParameterSpec(
    key="write_mbids",
    label="Also write MusicBrainz identifiers (track / artist / album) on a match",
    kind="switch",
    default=False,
    saved_key="fingerprinter_write_mbids",
)

MBID_REGION = ParameterSpec(
    key="mbid_region",
    label="MBID Region:",
    kind="text",
    default="",
    saved_key="mbid_region",
)

MUSICBRAINZ = ParameterSpec(
    key="musicbrainz",
    label="Query MusicBrainz directly",
    kind="switch",
    default=False,
    saved_key="fingerprinter_musicbrainz",
)

WRITE_ISRC = ParameterSpec(
    key="write_isrc",
    label="Also write the retrieved ISRCs",
    kind="switch",
    default=False,
    saved_key="fingerprinter_write_isrc",
)

SUBMIT_ISRC = ParameterSpec(
    key="submit_isrc",
    label="Submit the files' own ISRCs to MusicBrainz",
    kind="switch",
    default=False,
    saved_key="fingerprinter_submit_isrc",
)

MB_TOKEN = ParameterSpec(
    key="mb_token",
    label="MusicBrainz Token (OAuth, scope submit_isrc):",
    kind="text",
    default="",
    saved_key="musicbrainz_token",
)

ALBUM_MATCH = ParameterSpec(
    key="album_mode",
    label="Album Match",
    kind="switch",
    default=False,
    saved_key="fingerprinter_album_mode",
)

MIN_SCORE = ParameterSpec(
    key="threshold",
    label="Min Score:",
    kind="slider",
    default=0.5,
    minimum=0.0,
    maximum=1.0,
    step=0.05,
    saved_key="fingerprinter_threshold",
)

MAX_LENGTH = ParameterSpec(
    key="max_length",
    label="Max Length (sec):",
    kind="slider",
    default=120,
    minimum=1.0,
    maximum=600.0,
    step=1.0,
    saved_key="fingerprinter_max_length",
)

#: The fourteen parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RECURSIVE,
    FPCALC,
    LOOKUP,
    API_KEY,
    WRITE_TAGS,
    WRITE_MBIDS,
    MBID_REGION,
    MUSICBRAINZ,
    WRITE_ISRC,
    SUBMIT_ISRC,
    MB_TOKEN,
    ALBUM_MATCH,
    MIN_SCORE,
    MAX_LENGTH,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "fingerprinter_recursive",
    "fpcalc": "fingerprinter_fpcalc",
    "lookup": "fingerprinter_lookup",
    "api_key": "fingerprinter_api_key",
    "write_tags": "fingerprinter_write_tags",
    "write_mbids": "fingerprinter_write_mbids",
    "mbid_region": "fingerprinter_mbid_region",
    "musicbrainz": "fingerprinter_musicbrainz",
    "write_isrc": "fingerprinter_write_isrc",
    "submit_isrc": "fingerprinter_submit_isrc",
    "mb_token": "fingerprinter_mb_token",
    "album_mode": "fingerprinter_album_mode",
    "threshold": "fingerprinter_threshold",
    "max_length": "fingerprinter_max_length",
}

#: Card state variables saved in the shared tool store, not card_settings.
#: The two credentials are excluded: they live only in the encrypted stores.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = (
    "fingerprinter_recursive",
    "fingerprinter_fpcalc",
    "fingerprinter_lookup",
    "fingerprinter_write_tags",
    "fingerprinter_write_mbids",
    "fingerprinter_mbid_region",
    "fingerprinter_musicbrainz",
    "fingerprinter_write_isrc",
    "fingerprinter_submit_isrc",
    "fingerprinter_album_mode",
    "fingerprinter_threshold",
    "fingerprinter_max_length",
)

#: Card state variable -> shared config key, for the legacy nested copy.
CARD_SETTING_ALIASES: dict[str, str] = {
    "fingerprinter_mbid_region": "mbid_region",
}


def write_mbids_allowed(write_tags: bool) -> bool:
    """Return whether the MusicBrainz identifier switch can be used.

    Args:
        write_tags: Whether AcoustID tags are written on a match.

    Returns:
        ``True`` only when tag writing is on, as the CLI requires.
    """
    return bool(write_tags)


def write_isrc_allowed(write_tags: bool, musicbrainz: bool) -> bool:
    """Return whether the retrieved-ISRC write switch can be used.

    Args:
        write_tags: Whether AcoustID tags are written on a match.
        musicbrainz: Whether the direct MusicBrainz lookup is on.

    Returns:
        ``True`` only when both prerequisites are on.
    """
    return bool(write_tags) and bool(musicbrainz)


def submit_isrc_allowed(musicbrainz: bool) -> bool:
    """Return whether the ISRC submission switch can be used.

    Args:
        musicbrainz: Whether the direct MusicBrainz lookup is on.

    Returns:
        ``True`` only when the MusicBrainz lookup is on.
    """
    return bool(musicbrainz)
