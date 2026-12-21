"""Restore MP4-family custom tags that FFmpeg's mov muxer drops.

Changed in 3.6.0: new module (WP-4 of PLAN_2026-12-17_feature_roadmap.md).
Holds the format-tag probe and the best-effort mutagen post-pass that copies
custom tags onto M4A/MP4/ALAC output, split out of ``file_processor.py``.
"""

from __future__ import annotations

import json
import logging
import subprocess
from typing import Any

from audio_suite_shared.secure_subprocess import (
    SubprocessSecurityError,
    run_secure_subprocess,
)

logger = logging.getLogger(__name__)


_MP4_STANDARD_TAGS: frozenset[str] = frozenset(
    {
        "title",
        "artist",
        "album",
        "album_artist",
        "date",
        "genre",
        "track",
        "disc",
        "comment",
        "composer",
        "copyright",
        "lyrics",
        "description",
        "encoder",
        "encoded_by",
        "publisher",
        "grouping",
        "bpm",
        "isrc",
        "compilation",
        "language",
        "lyricist",
        "conductor",
        "major_brand",
        "minor_version",
        "compatible_brands",
    }
)
"""Format tags FFmpeg's MP4 muxer already writes as standard atoms or
container fields.  Anything else from a non-MP4 source is a custom tag and
is restored as an iTunes freeform atom after conversion."""


def _probe_format_tags(input_path: str) -> dict[str, str]:
    """Return the container-level format tags reported by ffprobe."""
    try:
        probe = run_secure_subprocess(
            "ffprobe",
            [
                "-v",
                "error",
                "-show_entries",
                "format_tags",
                "-of",
                "json",
                input_path,
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, ValueError, SubprocessSecurityError, subprocess.TimeoutExpired):
        return {}
    if probe.returncode != 0:
        return {}
    try:
        tags = json.loads(probe.stdout).get("format", {}).get("tags", {})
    except (json.JSONDecodeError, AttributeError):
        return {}
    if not isinstance(tags, dict):
        return {}
    return {
        str(key): str(value)
        for key, value in tags.items()
        if isinstance(value, (str, int, float))
    }


def copy_custom_tags_to_m4a(
    source_path: str, target_path: str, source_format: str
) -> int:
    """Restore custom tags the MP4 muxer dropped onto an MP4-family output.

    FFmpeg's mov muxer keeps standard atoms and cover art but drops freeform
    ``----:`` atoms and unknown tags.  For an MP4-family source the freeform
    atoms are copied verbatim; for any other source, tags that are not
    standard MP4 fields are written as ``----:com.apple.iTunes:<name>``
    freeform atoms.  Best effort: a failure logs a warning and leaves the
    converted file in place.

    Returns:
        Number of custom tags written.
    """
    try:
        from mutagen.mp4 import MP4, MP4FreeForm
    except ImportError:  # pragma: no cover - mutagen is a core dependency
        return 0
    try:
        if source_format in ("m4a", "mp4", "alac"):
            source_tags: dict[str, Any] = MP4(source_path).tags or {}
            custom: dict[str, list[Any]] = {
                key: list(values)
                for key, values in source_tags.items()
                if key.startswith("----:") and values
            }
        else:
            probed_tags = _probe_format_tags(source_path)
            custom = {
                f"----:com.apple.iTunes:{key}": [MP4FreeForm(value.encode("utf-8"))]
                for key, value in probed_tags.items()
                if key.lower() not in _MP4_STANDARD_TAGS
            }
        if not custom:
            return 0
        target = MP4(target_path)
        if target.tags is None:
            target.add_tags()
        target_tags = target.tags
        if target_tags is None:  # pragma: no cover - add_tags creates them
            return 0
        for key, values in custom.items():
            target_tags[key] = values
        target.save()
        return len(custom)
    except Exception as exc:  # noqa: BLE001 - best-effort tag post-pass
        logger.warning("Could not copy custom tags to %s: %s", target_path, exc)
        return 0
