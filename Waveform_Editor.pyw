"""Waveform_Editor.pyw — Launcher for the Waveform Editor.

Opens the Tk editing window with the waveform canvas, edit actions, undo and
redo, A/B preview, Save As and Save over original.  The headless batch path is
the ``audiosuite waveform`` command.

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
