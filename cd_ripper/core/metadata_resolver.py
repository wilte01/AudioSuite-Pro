"""
metadata_resolver.py  –  Format definitions, metadata construction, and
FFmpeg probing / streaming for CD ripping encoding pipelines.

Changed in 2.1.2: ``_safe_filename`` no longer returns a bare ``.`` or ``..``,
and drops trailing dots/spaces, so a tag value cannot be joined into a parent
directory (security finding R-03).

Changed in 2.5.0: ``_safe_filename`` renders the name through
``InputValidator.sanitize_filename`` - the illegal-character set and the
trailing-dot/space rule are declared once, in the security package - and keeps
only the CD ripper's own directory-reference rule on top.

Changed in 3.4.0: ``CD_RIPPER_FORMATS`` is declared beside ``FORMAT_OPTIONS``,
so the CLI choice, the window and the Master Driver card read one list.
Changed in 3.8.0: adds ``READ_MODES``, the single list used by the CLI, GUI
and Master Driver card for ``--read-mode`` (WP-9), orders ``VERIFY_MODES``
from the default Twice to AccurateRip to Off, and owns the shared Test and
Copy label and dependency helpers used by the window and the card.
"""

import logging as _logging
import re
import subprocess
from collections.abc import Callable
from typing import Any

from audio_suite_shared.secure_subprocess import (
    SubprocessSecurityError,
    run_secure_popen,
    run_secure_subprocess,
)
from audio_suite_shared.security.input_validator import InputValidator

# ── Format definitions ────────────────────────────────────────────────────

FORMAT_OPTIONS = {
    "FLAC": {"ext": "flac", "codec_args": ["-c:a", "flac", "-compression_level", "8"]},
    "MP3": {"ext": "mp3", "codec_args": ["-c:a", "libmp3lame", "-q:a", "0"]},
    "OGG": {"ext": "ogg", "codec_args": ["-c:a", "libvorbis", "-q:a", "6"]},
    "M4A": {"ext": "m4a", "codec_args": ["-c:a", "aac", "-b:a", "256k"]},
    "WAV": {"ext": "wav", "codec_args": ["-c:a", "pcm_s16le"]},
    "Opus": {"ext": "opus", "codec_args": ["-c:a", "libopus", "-b:a", "192k"]},
}

#: Output formats the ripper accepts, in the order its windows offer them.
#: The CLI choice, the window's format combo and the Master Driver card read
#: this one tuple instead of keeping copies.
CD_RIPPER_FORMATS: tuple[str, ...] = tuple(name.lower() for name in FORMAT_OPTIONS)

#: The verification modes the ripper accepts, in the order the windows offer
#: them: the default first, the online database check next and no checking
#: last.  These are ``RipVerificationMode``'s values; the CLI's ``--verify``
#: choice and the Master Driver card both read this one tuple, so a mode a
#: window offers is one the ripper understands.
# Changed in 3.4.0: one list for the CLI choice and the CD Ripper card.
VERIFY_MODES: tuple[str, ...] = ("twice", "accuraterip", "off")

#: The low-level CD read modes the ripper accepts.  ``secure`` preserves the
#: pre-WP-9 verified read; ``paranoid`` adds C2 rejection and extra agreeing
#: reads; ``burst`` reads each chunk once.
READ_MODES: tuple[str, ...] = ("burst", "secure", "paranoid")

#: Shared label for the Test and Copy switch in the window and the card.
TEST_AND_COPY_LABEL = "Test and copy (verify all tracks first)"


def verify_mode_for_test_and_copy(test_and_copy: bool, verify_mode: str) -> str:
    """Return the Verify Rips mode after Test and Copy changes.

    Test and Copy needs verification.  Ticking it while Verify Rips is Off
    turns Verify Rips to Twice; otherwise the mode stays as it was.
    """
    if test_and_copy and verify_mode == "off":
        return "twice"
    return verify_mode


def copy_enabled_for_verify_mode(verify_mode: str, enabled: bool) -> bool:
    """Return the Test and Copy setting after Verify Rips changes.

    Choosing verification Off clears Test and Copy, which needs it.
    """
    return False if verify_mode == "off" else enabled


def read_attempts_enabled(read_mode: str) -> bool:
    """Return whether Read Attempts applies: only Paranoid reads use it."""
    return read_mode == "paranoid"


MP3_QUALITY_ARGS = {
    "VBR V0 (best)": ["-c:a", "libmp3lame", "-q:a", "0"],
    "VBR V2": ["-c:a", "libmp3lame", "-q:a", "2"],
    "CBR 320 kbps": ["-c:a", "libmp3lame", "-b:a", "320k"],
    "CBR 256 kbps": ["-c:a", "libmp3lame", "-b:a", "256k"],
    "CBR 192 kbps": ["-c:a", "libmp3lame", "-b:a", "192k"],
}

FLAC_QUALITY_ARGS = {
    "Level 8 (max compression)": ["-c:a", "flac", "-compression_level", "8"],
    "Level 5 (balanced)": ["-c:a", "flac", "-compression_level", "5"],
    "Level 0 (fastest)": ["-c:a", "flac", "-compression_level", "0"],
}

OGG_QUALITY_ARGS = {
    "Quality 10 (highest)": ["-c:a", "libvorbis", "-q:a", "10"],
    "Quality 8 (very high)": ["-c:a", "libvorbis", "-q:a", "8"],
    "Quality 6 (high)": ["-c:a", "libvorbis", "-q:a", "6"],
    "Quality 5 (default)": ["-c:a", "libvorbis", "-q:a", "5"],
    "Quality 3 (medium)": ["-c:a", "libvorbis", "-q:a", "3"],
}

M4A_QUALITY_ARGS = {
    "320 kbps": ["-c:a", "aac", "-b:a", "320k"],
    "256 kbps": ["-c:a", "aac", "-b:a", "256k"],
    "192 kbps": ["-c:a", "aac", "-b:a", "192k"],
    "128 kbps": ["-c:a", "aac", "-b:a", "128k"],
}

OPUS_QUALITY_ARGS = {
    "320 kbps": ["-c:a", "libopus", "-b:a", "320k"],
    "192 kbps": ["-c:a", "libopus", "-b:a", "192k"],
    "128 kbps": ["-c:a", "libopus", "-b:a", "128k"],
    "96 kbps": ["-c:a", "libopus", "-b:a", "96k"],
    "64 kbps": ["-c:a", "libopus", "-b:a", "64k"],
}


# ── Quality option lookup ─────────────────────────────────────────────────


def format_key(fmt: str) -> str:
    """Return the display name this format name resolves to.

    The CLI's ``--format`` choices are lowercase (``"opus"``) while
    :data:`FORMAT_OPTIONS` and the quality presets are keyed by display name
    (``"Opus"``), so every lookup that needs a preset resolves the name first.

    Args:
        fmt: A format name, in any case.

    Returns:
        The matching :data:`FORMAT_OPTIONS` key, or *fmt* unchanged when it is
        not one of the formats this tool writes.
    """
    return next((key for key in FORMAT_OPTIONS if key.lower() == fmt.lower()), fmt)


def quality_options_for_format(fmt: str) -> dict[str, list[str]] | None:
    """Return the quality presets of *fmt*, however the caller spells it.

    Changed in 3.4.0: one lookup for the CLI, the Setup tab and the Master
    Driver card, so a level offered in a window is one the ripper can use.

    Args:
        fmt: A format name, in any case.

    Returns:
        The preset dict for the format, or ``None`` when it has no levels.
    """
    return get_quality_options(format_key(fmt))


def get_quality_options(fmt: str) -> dict[str, list[str]] | None:
    if fmt == "MP3":
        return MP3_QUALITY_ARGS
    if fmt == "FLAC":
        return FLAC_QUALITY_ARGS
    if fmt == "OGG":
        return OGG_QUALITY_ARGS
    if fmt == "M4A":
        return M4A_QUALITY_ARGS
    if fmt == "Opus":
        return OPUS_QUALITY_ARGS
    return None


# ── Filename sanitisation ─────────────────────────────────────────────────


def _safe_filename(name: str) -> str:
    """Return *name* with characters a filesystem cannot hold replaced by ``_``.

    A bare ``.`` or ``..`` is a directory reference, not a name: joining it to
    the output directory walks out of it, so it becomes ``_``. Trailing dots
    and spaces are dropped because Windows silently strips them, which would
    otherwise turn a name back into a traversal token. An empty string stays
    empty: callers already supply their own fallbacks (``or track_artist``,
    ``"Unknown Album"``).

    Args:
        name: A tag value used as a path component.

    Returns:
        A single path component, safe to join onto a directory.
    """
    stripped = name.strip()
    if stripped in (".", ".."):
        return "_"
    if not stripped:
        return ""
    return InputValidator.sanitize_filename(name, fallback="")


# ── FFmpeg metadata argument builder ──────────────────────────────────────


def _build_metadata_args(track: dict[str, Any]) -> list[str]:
    args = []
    album_artist = track.get("album_artist", "") or track.get("artist", "")
    for key, val in [
        ("title", track.get("title", "")),
        ("artist", track.get("artist", "")),
        ("album_artist", album_artist),
        ("album", track.get("album", "")),
        ("date", track.get("year", "")),
        ("genre", track.get("genre", "")),
        ("track", str(track.get("number", ""))),
    ]:
        if val:
            args += ["-metadata", f"{key}={val}"]
    return args


# ── FFmpeg probing and streaming ──────────────────────────────────────────


def probe_ffmpeg(ffmpeg_path: str) -> dict[str, str]:
    info = {"version": "unknown"}
    try:
        r = run_secure_subprocess(
            ffmpeg_path, ["-version"], capture_output=True, timeout=10
        )
        for line in r.stdout.splitlines():
            if line.startswith("ffmpeg version"):
                info["version"] = line.split()[2]
                break
    except SubprocessSecurityError as e:
        info["version"] = f"security error: {e}"
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        _logging.getLogger(__name__).debug("ffmpeg probe failed: %s", e, exc_info=True)
        info["version"] = f"probe error: {e}"
    return info


def _run_ffmpeg_streaming(
    ffmpeg: str,
    args: list[str],
    duration: float,
    progress_cb: Callable[[int, int, str], None],
    track_num: int,
    cancelled_fn: Callable[[], bool],
) -> tuple[int, str]:
    full_args = ["-y", "-hide_banner"] + args
    stderr_lines = []
    time_re = re.compile(r"time=(\d+):(\d+):(\d+\.\d+)")
    try:
        proc = run_secure_popen(
            ffmpeg,
            full_args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        assert proc.stderr is not None
        for line in proc.stderr:
            line = line.rstrip("\n\r")
            stderr_lines.append(line)
            if cancelled_fn():
                proc.terminate()
                proc.wait()
                return -3, "Cancelled by user"
            m = time_re.search(line)
            if m and duration > 0:
                h, mn, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
                elapsed = h * 3600 + mn * 60 + s
                pct = min(int(elapsed / duration * 100), 99)
                progress_cb(track_num, pct, f"Encoding\u2026 {pct}%")
        proc.wait()
        return proc.returncode, "\n".join(stderr_lines)
    except SubprocessSecurityError as e:
        return -2, f"Security error: {e}"
    except FileNotFoundError:
        return -1, "FFmpeg executable not found"
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        _logging.getLogger(__name__).error(
            "_run_ffmpeg_streaming unexpected error: %s", e, exc_info=True
        )
        return -1, str(e)
