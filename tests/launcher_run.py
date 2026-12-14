"""launcher_run.py - the driver launch the two refused-step tests drive.

Two suites assert the same chain from opposite ends: the launched window closes
with the refusal status (``audio_suite_shared/tests/test_suite_app.py``), and the
Master Driver reports that step refused instead of completed
(``master_driver/tests/test_batch_orchestrator.py``).  Both need the same three
things at once - an album the shipped launcher gets far enough into to refuse,
the argv the Master Driver builds for a folder tool, and a child environment
whose scratch suite root keeps the geometry the window saves on close out of the
checkout's live config - so they are declared here once.

Changed in 3.0.0: new file.  Holds the held-album driver launch both
refused-step tests drive, so the window-level test and the Driver-level one
cannot drift apart about what they call a real launch.

Changed in 3.3.1: the child environment asks the window to stay hidden.  A
bare pytest run flashed the Tempo Analyzer's Setup screen on the developer's
desktop, because two tests launch this real launcher to read the refusal status
it exits with; the window is now built and never mapped.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from audio_suite_shared.app_bootstrap import HIDDEN_WINDOW_ENV

#: The shipped launcher the tests drive: a folder tool that validates the album
#: and then claims it, so a held folder refuses it before any audio is touched.
LAUNCHER_NAME = "Tempo_Analyzer.pyw"

#: The arguments ``master_driver/runner/arg_builder.py`` passes to a folder
#: tool, after the folder itself: the mode, the start and end flags, then the
#: splitter's display flags.
DRIVER_FLAGS: tuple[str, ...] = (
    "0",
    "--dry",
    "--start",
    "--no-end",
    "--no-clear-logs",
    "--no-parallel-run",
)


@dataclass(frozen=True)
class DriverLaunch:
    """A driver launch of the shipped launcher over an album to be held."""

    launcher: Path
    album: Path
    argv: list[str]
    env: dict[str, str]
    log_dir: Path


def prepare_driver_launch(tmp_path: Path, repo_root: Path) -> DriverLaunch:
    """Lay out the album, the driver's argv and the child's own environment."""
    album = tmp_path / "album"
    album.mkdir()
    # One audio file gets the window to its claim, which refuses the run before
    # anything is decoded.
    (album / "track.mp3").write_bytes(b"")
    suite_root = tmp_path / "suite-root"
    suite_root.mkdir()
    return DriverLaunch(
        launcher=repo_root / LAUNCHER_NAME,
        album=album,
        argv=[str(album), *DRIVER_FLAGS],
        env={
            "AUDIOSUITE_ROOT": str(suite_root),
            "AUDIOSUITE_WHATS_NEW": "0",
            # The launch is real, but the window must not appear on screen.
            HIDDEN_WINDOW_ENV: "1",
        },
        log_dir=tmp_path / "logs",
    )
