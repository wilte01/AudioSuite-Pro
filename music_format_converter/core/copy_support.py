"""Stream-copy codec probing and atomic output-name claims.

Changed in 3.6.0: new module (WP-4 of PLAN_2026-12-17_feature_roadmap.md).
Holds the ffprobe audio-codec lookup used by stream copy plus the atomic
output-path claim, release and next-free-name helpers, split out of
``file_processor.py``.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading

from audio_suite_shared.secure_subprocess import (
    SubprocessSecurityError,
    run_secure_subprocess,
)


def claim_output_path(
    output_path: str,
    produced_outputs: set[str] | None,
    lock: threading.Lock,
) -> bool:
    """Reserve *output_path* for this run, atomically.

    Two same-stem sources with different extensions in one folder (e.g.
    ``song.flac`` and ``song.wav``) map to the same output path.  Only the
    first worker to claim it may convert; later workers skip so a completed
    conversion is never overwritten.  ``produced_outputs is None`` disables
    the guard, preserving the single-call API.

    Returns:
        True when the caller owns *output_path*; False when another worker
        already claimed it in this run.
    """
    if produced_outputs is None:
        return True
    with lock:
        if output_path in produced_outputs:
            return False
        produced_outputs.add(output_path)
        return True


def release_output_path(
    output_path: str | None,
    produced_outputs: set[str] | None,
    lock: threading.Lock,
) -> None:
    """Release a claim from :func:`claim_output_path` after a failed convert."""
    if produced_outputs is None or output_path is None:
        return
    with lock:
        produced_outputs.discard(output_path)


def probe_audio_codec(input_path: str) -> str | None:
    """Return the first audio stream's codec name, or None when unreadable."""
    try:
        probe = run_secure_subprocess(
            "ffprobe",
            [
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=codec_name",
                "-of",
                "json",
                input_path,
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, ValueError, SubprocessSecurityError, subprocess.TimeoutExpired):
        return None
    if probe.returncode != 0:
        return None
    try:
        stream = json.loads(probe.stdout)["streams"][0]
    except (json.JSONDecodeError, KeyError, IndexError):
        return None
    codec = stream.get("codec_name")
    return codec.lower() if isinstance(codec, str) and codec else None


def next_free_output_name(
    output_dir: str,
    base_name: str,
    extension: str,
    produced_outputs: set[str] | None,
    lock: threading.Lock,
) -> tuple[str, str]:
    """Pick the next free output name and optionally claim it atomically.

    With *produced_outputs* set, the chosen path is added to the set under
    *lock* before returning, so two workers cannot pick the same ``_1`` name.

    Returns:
        ``(output_name, output_path)`` for the first free name (``base.ext``,
        then ``base_1.ext``, ``base_2.ext``, ...).
    """
    counter = 0
    while True:
        output_name = (
            f"{base_name}.{extension}"
            if counter == 0
            else f"{base_name}_{counter}.{extension}"
        )
        output_path = os.path.join(output_dir, output_name)
        if produced_outputs is None:
            if not os.path.exists(output_path):
                return output_name, output_path
        else:
            with lock:
                if output_path not in produced_outputs and not os.path.exists(
                    output_path
                ):
                    produced_outputs.add(output_path)
                    return output_name, output_path
        counter += 1
