"""Waveform_Editor.pyw — Launcher for the Waveform Editor.

Applies a saved edit script to a file or folder.  This release ships the
command-line and Master Driver batch paths; the Tk window follows.

Changed in 3.6.0: initial version (PLAN_2026-12-17_feature_roadmap.md WP-1).
"""

import os

_script_dir = os.path.dirname(os.path.abspath(__file__))

from audio_suite_shared.venv_bootstrap import ensure_venv_interpreter

ensure_venv_interpreter(_script_dir)

from audio_suite_shared.preflight import guard_or_exit

guard_or_exit(_script_dir)

from audio_suite_shared.app_bootstrap import configure_logging

configure_logging("waveform_editor")

if __name__ == "__main__":
    from waveform_editor.app import main

    main()
