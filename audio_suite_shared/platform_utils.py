"""
platform_utils.py — Cross-platform helpers for the Audio Suite.

Provides OS-aware file/folder opening, user-guide launching, and
window placement/persistence, used identically across all suite tools.

Changed in 1.0.1: restore saved window geometry on monitors with negative
X/Y coordinates (Tk's ``WxH-X-Y`` form is now parsed instead of split on
``+``, which dropped any signed coordinate).
Changed in 1.3.0: registers the Spectral Viewer's guide filename in
``guide_to_program`` so its Help button resolves the shipped .docx.
Changed in 2.0.0: registers the Stem Separator's guide filename.

Changed in 2.3.0: registers the Duplicate Finder's and the Restoration
(declip) tool's guide filenames (functional backlog F-02, F-08a).

Changed in 2.1.7: ``open_help`` resolves
``documentation/user_guides/individual_programs/<tool>/``, the one documentation tree.


Changed in 2.3.1: carries this window's change for its module (see
CHANGELOG.md and TECHNICAL_CHANGELOG.md).
Changed in 2.5.0: maps the Track Splitter's guide (F-E4).
Changed in 2.6.0: maps the CUE Sheet Generator's guide (F-E8).
Changed in 2.5.0: ``open_help`` takes the installation root from
:mod:`audio_suite_shared.suite_paths` instead of walking up from the
working directory looking for a folder named after the project (D-44).

Changed in 2.8.0: the guide mapping loses the retired denoiser.

Changed in 3.2.0: the retired batch tagger's guide leaves the map (REC-5).
Changed in 3.6.0: maps the Waveform Editor's guide (WP-1).
"""
# Changed in 3.3.1: a window is fitted to the screen it opens on.
# Changed in 3.5.1: one shared guide locator feeds open_help and the in-app
# section reader; the filename map moves to module level.

import logging
import re
import subprocess
import sys
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import messagebox
from typing import Any

from audio_suite_shared.exceptions import map_to_audio_error

# Import secure subprocess utilities
from .secure_subprocess import SubprocessSecurityError, run_secure_subprocess
from .suite_paths import suite_root

__all__ = ["messagebox", "open_help", "open_path", "setup_window"]

logger = logging.getLogger(f"audio_suite.{__name__}")

# os.startfile is the only remaining os.* usage — keep import minimal
import os  # noqa: E402


def open_path(path: str) -> None:
    """Open a file or folder with OS default application."""
    if not Path(path).exists():
        messagebox.showerror(
            "Path Not Found", f"The specified path does not exist:\n{path}"
        )
        return

    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            run_secure_subprocess("open", [path], capture_output=True, check=False)
        else:
            run_secure_subprocess("xdg-open", [path], capture_output=True, check=False)
    except SubprocessSecurityError as exc:
        messagebox.showerror(
            "Security Error",
            f"Cannot open path due to security restrictions:\n{path}\n\n{str(exc)}",
        )
    except PermissionError as exc:
        messagebox.showerror(
            "Permission Denied", f"Cannot open path:\n{path}\n\n{str(exc)}"
        )
    except OSError as exc:
        messagebox.showerror(
            "Open Error", f"Failed to open path:\n{path}\n\n{str(exc)}"
        )
    except subprocess.CalledProcessError as exc:
        # OSError is fully handled by the arms above; only the subprocess
        # failure (start-style handler chain) reaches this catch-all arm.
        mapped = map_to_audio_error(exc)
        logger.error("[%s] %s", type(mapped).__name__, mapped, exc_info=True)
        messagebox.showerror(
            "Unexpected Error",
            f"An error occurred while opening:\n{path}\n\n{str(exc)}",
        )


#: The suite glossary. It is a suite-level reference page, not a tool's guide,
#: so it is not in ``guide_to_program`` (which maps one tool to one folder).
#: Changed in 3.4.0: the Glossary menu entry opens this file.
GLOSSARY_GUIDE = "Glossary.docx"


#: The one platform with a registry to ask about a document handler.  Naming
#: it keeps this branch distinct from the file-opening tests in this module,
#: which the platform matrix reads by source text.
_WINDOWS_PLATFORM = "win32"


def docx_handler_available() -> bool:
    """Return whether this computer has a program set to open Word files.

    Windows resolves a document through the registry: the extension names a
    ProgID, and that ProgID names the command that opens it. A Windows install
    with no word processor has no ``.docx`` entry, so ``os.startfile`` asks the
    reader to pick a program, or raises, and the glossary never appears.

    A platform other than Windows has no registry to ask, so the answer is
    ``True`` and the normal open path is left alone. On Windows a key that is
    missing or unreadable also answers ``False``: the reader then gets the
    message and the folder, which is better than a button that does nothing.

    Returns:
        ``False`` only when Windows is known to have no ``.docx`` handler.
    """
    if sys.platform != _WINDOWS_PLATFORM:
        return True
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, ".docx") as extension:
            prog_id = str(winreg.QueryValueEx(extension, "")[0])
        command_key = rf"{prog_id}\shell\open\command"
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, command_key) as command:
            return bool(str(winreg.QueryValueEx(command, "")[0]))
    except OSError:
        return False


#: Guide filename -> tool folder under
#: ``documentation/user_guides/individual_programs/``.
#: This is the one guide-filename map; ``guide_links`` derives its targets from it.
guide_to_program = {
    "Album_Art_Normalizer_User_Guide.docx": "album_art_normalizer",
    "Album_Art_Synchronizer_User_Guide.docx": "album_art_sync",
    "AlbumGenre_Tagger_User_Guide.docx": "album_genre_tagger",
    "ASX_Playlist_Extractor_User_Guide.docx": "asx_extractor",
    "Artwork_Extractor_User_Guide.docx": "artwork_extractor",
    "Audio_Fingerprinter_User_Guide.docx": "audio_fingerprinter",
    "Audio_Refinery_User_Guide.docx": "audio_refinery",
    "BPM_Analyzer_User_Guide.docx": "bpm_analyzer",
    "CD_Ripper_User_Guide.docx": "cd_ripper",
    "CUE_Sheet_Generator_User_Guide.docx": "cue_sheet",
    "File_Reorganizer_User_Guide.docx": "file_reorganizer",
    "Genre_Sync_User_Guide.docx": "genre_sync",
    "Key_Detector_User_Guide.docx": "key_detector",
    "Library_Stats_User_Guide.docx": "library_stats",
    "Lyrics_Manager_User_Guide.docx": "lyrics_manager",
    "Master_Driver_User_Guide.docx": "master_driver",
    "Audio_Joiner_User_Guide.docx": "audio_joiner",
    "Pitch_Time_User_Guide.docx": "pitch_time",
    "Channel_Tools_User_Guide.docx": "channel_tools",
    "Metadata_Scrubber_User_Guide.docx": "metadata_scrubber",
    "Mood_Analyzer_User_Guide.docx": "mood_analyzer",
    "Music_Format_Converter_User_Guide.docx": "music_format_converter",
    "ReplayGain_Analyzer_User_Guide.docx": "replaygain_analyzer",
    "Duplicate_Finder_User_Guide.docx": "duplicate_finder",
    "Restoration_User_Guide.docx": "restoration",
    "Spectral_Repair_User_Guide.docx": "spectral_repair",
    "Spectral_Viewer_User_Guide.docx": "spectral_viewer",
    "Stem_Separator_User_Guide.docx": "stem_separator",
    "Tag_Field_Updater_User_Guide.docx": "tag_field_updater",
    "Tag_Editor_User_Guide.docx": "tag_editor",
    "Tempo_Analyzer_User_Guide.docx": "tempo_analyzer",
    "Track_Splitter_User_Guide.docx": "track_splitter",
    "Undo_Tag_Edits_User_Guide.docx": "undo_tag_edits",
    "Waveform_Editor_User_Guide.docx": "waveform_editor",
}


@dataclass(frozen=True)
class GuideLocation:
    """Where a guide filename resolves inside one installation root.

    Attributes:
        path: Existing guide path, or the primary candidate when missing;
            ``None`` for an unknown filename.
        folder: Human-readable folder named by the missing-file warning.
        is_glossary: True for the suite-level glossary reference page.
    """

    path: Path | None
    folder: str = ""
    is_glossary: bool = False


def locate_guide(guide_filename: str) -> GuideLocation:
    """Resolve *guide_filename* under the installation root.

    Args:
        guide_filename: Shipped guide filename.

    Returns:
        The guide location.  An unknown filename has ``path=None``; a known but
        absent file keeps its primary candidate path so the Help warning can
        name it.
    """
    # Changed in 2.5.0: the installation root, not the working directory.
    # The old walk looked for a folder *named* AudioSuite-Pro, so a renamed
    # checkout, a shortcut started elsewhere or any packaged build reported
    # the guide missing while it sat exactly where it was installed (D-44).
    current_dir = suite_root()
    if guide_filename == GLOSSARY_GUIDE:
        help_file = (
            current_dir / "documentation" / "user_guides" / "reference" / guide_filename
        )
        return GuideLocation(help_file, "documentation/user_guides/reference/", True)

    program_name = guide_to_program.get(guide_filename)
    if not program_name:
        return GuideLocation(None)

    help_file = (
        current_dir
        / "documentation"
        / "user_guides"
        / "individual_programs"
        / program_name
        / guide_filename
    )
    folder = f"documentation/user_guides/individual_programs/{program_name}/"
    if not help_file.exists():
        program_dir = Path(str(current_dir)) / program_name.replace("_", "")
        if program_dir.exists():
            old_help_file = program_dir / guide_filename
            if old_help_file.exists():
                help_file = old_help_file
    return GuideLocation(help_file, folder)


def resolve_guide_path(guide_filename: str) -> Path | None:
    """Return the existing path of *guide_filename*, or ``None``.

    Args:
        guide_filename: Shipped guide filename.

    Returns:
        The resolved guide path when the file exists; otherwise ``None``.
    """
    location = locate_guide(guide_filename)
    if location.path is None or not location.path.exists():
        return None
    return location.path


def open_help(guide_filename: str) -> None:
    """
    Open the named user-guide document from ``documentation/user_guides/``.
    Shows a friendly warning dialog if the file is not found.

    Args:
        guide_filename: Filename of the user guide
            (e.g. 'BPM_Analyzer_User_Guide.docx').
    """
    location = locate_guide(guide_filename)
    if location.path is None:
        messagebox.showwarning(
            "Help File Not Found",
            f"Unknown help guide: {guide_filename}\n\n"
            f"Please ensure the guide filename is correct.",
        )
        return
    help_file = location.path
    folder = location.folder
    if not help_file.exists():
        messagebox.showwarning(
            "Help File Not Found",
            f"The user guide could not be found at:\n{help_file}\n\n"
            f"Please ensure '{guide_filename}' is in the {folder} folder.",
        )
        return

    # Changed in 3.4.0: a Windows install with no word processor has no .docx
    # handler, so os.startfile either raised or opened the "How do you want to
    # open this file?" chooser. The glossary is the suite's only route to the
    # words its guides use, so it says what is wrong and opens its folder
    # instead of failing silently. The tool guides keep the existing path: they
    # are opened from the tool that names them, and this branch is the one the
    # Help > Glossary control reaches.
    if guide_filename == GLOSSARY_GUIDE and not docx_handler_available():
        messagebox.showwarning(
            "No Word Program",
            "No program is set to open Word files on this computer, so the "
            "Glossary cannot open by itself.\n\n"
            f"The file is here:\n{help_file}\n\n"
            "Open it in a word processor, or set a default program for .docx "
            "files, and try the Glossary again. The folder will open now.",
        )
        try:
            os.startfile(str(help_file.parent))
        except OSError as exc:
            messagebox.showerror(
                "Help File Error", f"Failed to open the glossary folder:\n{exc}"
            )
        return

    try:
        if sys.platform == "win32":
            os.startfile(str(help_file))
        elif sys.platform == "darwin":
            run_secure_subprocess(
                "open", [str(help_file)], capture_output=True, check=False
            )
        else:
            run_secure_subprocess(
                "xdg-open", [str(help_file)], capture_output=True, check=False
            )
    except SubprocessSecurityError as exc:
        messagebox.showerror(
            "Security Error",
            f"Cannot open help file due to security"
            f" restrictions:\n{help_file}\n\n{str(exc)}",
        )
    except PermissionError as exc:
        messagebox.showerror(
            "Permission Denied", f"Cannot open help file:\n{help_file}\n\n{str(exc)}"
        )
    except OSError as exc:
        messagebox.showerror(
            "Help File Error", f"Failed to open help file:\n{help_file}\n\n{str(exc)}"
        )
    except subprocess.CalledProcessError as exc:
        # Same dedup as open_path: OSError is fully handled above.
        mapped = map_to_audio_error(exc)
        logger.error("[%s] %s", type(mapped).__name__, mapped, exc_info=True)
        messagebox.showerror(
            "Unexpected Error", f"An error occurred while opening help:\n{str(exc)}"
        )


_GEOMETRY_RE = re.compile(r"^=?(?P<w>\d+)x(?P<h>\d+)(?P<x>[+-]\d+)(?P<y>[+-]\d+)$")

#: Space kept free at the bottom of the screen for the taskbar and the window's
#: own title bar, and at the right for a screen edge.  A window fitted to the
#: full screen height hides its last row of controls.
_SCREEN_HEIGHT_MARGIN = 80
_SCREEN_WIDTH_MARGIN = 40

#: The smallest window the suite will fit itself into.  A window smaller than
#: this cannot show a Setup tab's controls, so it is kept as the floor.
_MIN_WINDOW_WIDTH = 640
_MIN_WINDOW_HEIGHT = 480


def _fit_to_screen(
    screen_width: int, screen_height: int, width: int, height: int
) -> tuple[int, int]:
    """Return a window size that fits *screen_width* x *screen_height*.

    A default window (850x950, or the Master Driver's 1250x950) is taller than
    a 1366x768 laptop screen, so centring it put the Start button below the
    desktop and the user had to resize the window before the first run.  This
    reduces the size only when the screen cannot hold it; a size that fits is
    returned unchanged, so no window gets bigger or smaller on a large display.

    Args:
        screen_width: The screen width Tk reports, in pixels.
        screen_height: The screen height Tk reports, in pixels.
        width: The window width the tool asked for.
        height: The window height the tool asked for.

    Returns:
        The ``(width, height)`` to use, never below the suite's floor and never
        above the space this screen has.
    """
    available_width = max(_MIN_WINDOW_WIDTH, screen_width - _SCREEN_WIDTH_MARGIN)
    available_height = max(_MIN_WINDOW_HEIGHT, screen_height - _SCREEN_HEIGHT_MARGIN)
    return min(width, available_width), min(height, available_height)


def _parse_geometry_origin(geometry: str) -> tuple[int, int] | None:
    """Extract the signed ``(x, y)`` origin from a Tk geometry string.

    Tk renders a window geometry as ``WxH±X±Y`` where **each** coordinate
    carries its own sign, so a window on a monitor to the left of the primary
    is ``800x600-1920+40`` — not ``800x600+-1920+40``.  Splitting such a
    string on ``"+"`` drops the negative coordinate, so the origin must be
    parsed as a signed pair.  An optional leading ``=`` is accepted and
    ignored.

    Args:
        geometry: The geometry string as returned by ``root.geometry()``.

    Returns:
        The ``(x, y)`` screen offset, or ``None`` when the string is not a
        well-formed ``WxH+X+Y`` / ``WxH-X-Y`` geometry so the caller can fall
        back to centering.
    """
    match = _GEOMETRY_RE.match(geometry)
    if match is None:
        return None
    return int(match.group("x")), int(match.group("y"))


def setup_window(
    root: Any, width: int, height: int, config_module: Any, config_key: str
) -> None:
    """
    Restore a saved window position, or centre the window if none is saved
    or the saved position is no longer on a visible monitor.

    On close the window's current geometry is saved automatically so the
    next launch restores it.

    Args:
        root:          The tk.Tk root window.
        width:         Default window width (used when centring).
        height:        Default window height (used when centring).
        config_module: The suite_config module (must expose load_value /
                       save_value helpers — see note below).
        config_key:    Unique key string for this tool, e.g. 'key_detector_window'.
    """

    # A window taller than the screen hides its own last row: the Setup tab's
    # Start button sat below the desktop on a 1366x768 laptop, a normal first
    # machine for a new user (2026-12-10, phase 1 of the user-experience plan).
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    width, height = _fit_to_screen(screen_width, screen_height, width, height)

    def _is_on_screen(x: int, y: int) -> bool:
        """Return True if (x, y) falls within any visible monitor's work area."""
        if sys.platform != "win32":
            # Non-Windows: accept any position that isn't wildly off-screen.
            sw = root.winfo_screenwidth()
            sh = root.winfo_screenheight()
            return -width < x < sw and -height < y < sh

        try:
            import ctypes
            from ctypes import wintypes

            pt = wintypes.POINT(x, y)
            # MONITOR_DEFAULTTONULL (0) returns NULL if the point is off all monitors.
            hmon = ctypes.windll.user32.MonitorFromPoint(pt, 0)
            return bool(hmon)
        except (OSError, subprocess.CalledProcessError) as _exc:
            logger.debug("MonitorFromPoint API failed: %s", _exc)
            return True  # If the API fails, trust the saved position.

    def _center() -> None:
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        root.geometry(f"{width}x{height}+{(sw - width) // 2}+{(sh - height) // 2}")

    def _save_geometry(event: Any = None) -> None:
        """Save window geometry to config, never raising into the event loop.

        This runs on every move and resize, and a Tk callback that raises is
        reported on stderr and drops the rest of the event, so any failure of
        the config write is logged and nothing more (2026-12-10, phase 2b).
        """
        try:
            config_module.save_value(config_key, root.geometry())
        except AssertionError:
            # The suite's guard against writing a developer's real config
            # raises this; it must keep failing the test that caused it.
            raise
        # BLE001 boundary: the geometry is a convenience, never a run step.
        except Exception as _exc:  # noqa: BLE001
            logger.debug("Could not save window geometry: %s", _exc, exc_info=True)

    # ── Attempt to restore saved geometry ────────────────────────────────────
    restored = False
    try:
        saved = config_module.load_value(config_key)
        if saved:
            # geometry string is "WxH±X±Y" — X/Y carry their own sign, so
            # "800x600-1920+40" must parse without splitting on "+".
            origin = _parse_geometry_origin(saved)
            match = _GEOMETRY_RE.match(saved)
            if origin is not None and match is not None and _is_on_screen(*origin):
                saved_size = (int(match.group("w")), int(match.group("h")))
                fitted = _fit_to_screen(
                    screen_width, screen_height, saved_size[0], saved_size[1]
                )
                if fitted == saved_size:
                    root.geometry(saved)
                else:
                    # The size was last used on a bigger screen; keep the corner
                    # and the title bar reachable instead of restoring it whole.
                    root.geometry(
                        f"{fitted[0]}x{fitted[1]}{origin[0]:+d}{origin[1]:+d}"
                    )
                restored = True
    except (OSError, subprocess.CalledProcessError) as _exc:
        logger.debug(
            "Could not restore window geometry from config: %s", _exc, exc_info=True
        )
        restored = False

    if not restored:
        _center()

    # ── Save position whenever the window is moved or resized ────────────────
    root.bind("<Configure>", _save_geometry)

    def _on_close() -> None:
        _save_geometry()
        root.destroy()

    #: The window's own close, kept on the root so a shell that asks a question
    #: first (a run in progress) can still save the geometry and destroy it.
    try:
        setattr(root, "audiosuite_close", _on_close)
    except (AttributeError, tk.TclError):  # pragma: no cover - exotic widget
        logger.debug("Could not publish the close handler", exc_info=True)

    root.protocol("WM_DELETE_WINDOW", _on_close)
