"""core/parameters.py — Library Statistics Dashboard's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-9).
The standalone window, the Master Driver card, the launcher parser and the
``audiosuite stats`` command derive every label, default, choice, export dialog
and saved key from this definition, so they cannot drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass

from audio_suite_shared.parameter_spec import Choice, ParameterSpec

#: The three scan modes the window, card and launcher share, in strip order.
INCREMENTAL_SCAN = "Incremental Scan"
FULL_SCAN = "Full Scan"
DIRECT_SCAN = "Direct Scan"
SCAN_MODES: tuple[str, ...] = (INCREMENTAL_SCAN, FULL_SCAN, DIRECT_SCAN)

SCAN_MODE = ParameterSpec(
    key="mode",
    label="Scan Mode:",
    kind="choice",
    default=INCREMENTAL_SCAN,
    choices=tuple(Choice(label=mode, stored=mode) for mode in SCAN_MODES),
    saved_key="library_stats_incremental",
)

EXPORT_CSV = ParameterSpec(
    key="export_csv",
    label="Export CSV (optional):",
    kind="folder",
    default="",
    saved_key="library_stats_export_csv",
)

EXPORT_JSON = ParameterSpec(
    key="export_json",
    label="Export JSON (optional):",
    kind="folder",
    default="",
    saved_key="library_stats_export_json",
)

EXPORT_M3U = ParameterSpec(
    key="export_m3u",
    label="Export M3U (optional):",
    kind="folder",
    default="",
    saved_key="library_stats_export_m3u",
)

EXPORT_HTML = ParameterSpec(
    key="export_html",
    label="Export HTML (optional):",
    kind="folder",
    default="",
    saved_key="library_stats_export_html",
)

EXPORT_REKORDBOX = ParameterSpec(
    key="export_rekordbox",
    label="Export Rekordbox XML (optional):",
    kind="folder",
    default="",
    saved_key="library_stats_export_rekordbox",
)

CAMELOT = ParameterSpec(
    key="camelot",
    label="Camelot column",
    kind="switch",
    default=False,
    saved_key="library_stats_camelot",
)

#: The seven parameters in the order the window and the card share them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    SCAN_MODE,
    EXPORT_CSV,
    EXPORT_JSON,
    EXPORT_M3U,
    EXPORT_HTML,
    EXPORT_REKORDBOX,
    CAMELOT,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "mode": "library_stats_incremental",
    "export_csv": "library_stats_export_csv",
    "export_json": "library_stats_export_json",
    "export_m3u": "library_stats_export_m3u",
    "export_html": "library_stats_export_html",
    "export_rekordbox": "library_stats_export_rekordbox",
    "camelot": "library_stats_camelot",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "mode": "scan_mode",
    "export_csv": "export_csv_var",
    "export_json": "export_json_var",
    "export_m3u": "export_m3u_var",
    "export_html": "export_html_var",
    "export_rekordbox": "export_rekordbox_var",
    "camelot": "_camelot_var",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


@dataclass(frozen=True)
class ExportFileDialog:
    """One export row's shared save-dialog contract."""

    title: str
    extension: str
    filetypes: tuple[tuple[str, str], ...]


#: Parameter key -> save dialog title, extension and filter for an export path.
EXPORT_FILES: dict[str, ExportFileDialog] = {
    EXPORT_CSV.key: ExportFileDialog(
        title="Export Library Statistics as CSV",
        extension=".csv",
        filetypes=(("CSV files", "*.csv"),),
    ),
    EXPORT_JSON.key: ExportFileDialog(
        title="Export Library Statistics as JSON",
        extension=".json",
        filetypes=(("JSON files", "*.json"),),
    ),
    EXPORT_M3U.key: ExportFileDialog(
        title="Export the library as an M3U playlist",
        extension=".m3u",
        filetypes=(("M3U playlists", "*.m3u"),),
    ),
    EXPORT_HTML.key: ExportFileDialog(
        title="Export Library Statistics as HTML",
        extension=".html",
        filetypes=(("HTML files", "*.html"),),
    ),
    EXPORT_REKORDBOX.key: ExportFileDialog(
        title="Export the library as a Rekordbox XML collection",
        extension=".xml",
        filetypes=(("Rekordbox XML files", "*.xml"),),
    ),
}

#: Parameter keys of the five export paths, in window and card order.
EXPORT_KEYS: tuple[str, ...] = tuple(
    spec.key for spec in PARAMETERS if spec.kind == "folder"
)
#: Parameter key -> launcher and CLI flag for one export path.
EXPORT_FLAGS: dict[str, str] = {
    key: f"--{key.replace('_', '-')}" for key in EXPORT_KEYS
}
#: Launcher flag -> parameter key for the five export paths.
EXPORT_FLAG_TO_KEY: dict[str, str] = {flag: key for key, flag in EXPORT_FLAGS.items()}

#: Scan mode -> launcher flag that selects it for one run.
MODE_FLAGS: dict[str, str] = {
    INCREMENTAL_SCAN: "--incremental",
    FULL_SCAN: "--refresh",
    DIRECT_SCAN: "--direct",
}

#: Launcher and command-line flags for the Camelot switch.
CAMELOT_ON_FLAG = "--camelot"
CAMELOT_OFF_FLAG = "--no-camelot"


def normalize_mode(value: object) -> str:
    """Return a saved scan mode, falling back to the spec default."""
    if isinstance(value, str):
        folded = value.strip().casefold()
        for mode in SCAN_MODES:
            if mode.casefold() == folded:
                return mode
    return str(SCAN_MODE.default)


def normalize_export_path(value: object) -> str:
    """Return a saved export path as trimmed text, or ``""``."""
    if isinstance(value, str):
        return value.strip()
    return ""


def normalize_camelot(value: object) -> bool:
    """Return a saved Camelot tick, accepting only a real bool."""
    if isinstance(value, bool):
        return value
    return bool(CAMELOT.default)


def camelot_flag(value: object) -> str:
    """Return the launcher flag for a Camelot tick, defaulting with the spec."""
    return CAMELOT_ON_FLAG if normalize_camelot(value) else CAMELOT_OFF_FLAG


def launcher_mode_flag(mode: object) -> str:
    """Return the one launcher flag for *mode*, defaulting with the spec."""
    canonical = normalize_mode(mode)
    return MODE_FLAGS.get(canonical, MODE_FLAGS[str(SCAN_MODE.default)])


def cache_flags(mode: object) -> tuple[bool, bool]:
    """Return the CLI ``(incremental, refresh)`` flags for *mode*."""
    canonical = normalize_mode(mode)
    return canonical == INCREMENTAL_SCAN, canonical == FULL_SCAN


def mode_error(mode: object) -> str:
    """Return the user-facing scan-mode error, or ``""`` when valid."""
    if mode in SCAN_MODES:
        return ""
    options = ", ".join(SCAN_MODES)
    return f"Scan Mode must be one of {options}, not {mode!r}."
