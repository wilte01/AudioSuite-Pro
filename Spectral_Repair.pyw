"""Spectral_Repair.pyw — Launcher for the Spectral Repair editor.

Draws an audio file's spectrogram, edits a selected time/frequency region and
writes the repaired audio back, with one undoable step in the shared undo log.

Changed in 3.0.0: initial version (F-M2 order #5).
"""

import os

_script_dir = os.path.dirname(os.path.abspath(__file__))

from audio_suite_shared.venv_bootstrap import ensure_venv_interpreter

ensure_venv_interpreter(_script_dir)

from audio_suite_shared.preflight import guard_or_exit

guard_or_exit(_script_dir)

from audio_suite_shared.app_bootstrap import configure_logging

configure_logging("spectral_repair")

if __name__ == "__main__":
    from spectral_repair.app import main

    main()
