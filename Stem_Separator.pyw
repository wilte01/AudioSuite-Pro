"""
Stem_Separator.pyw — Launcher for Stem Separator.

Changed in 4.1.0: calls ``stem_separator.app.main()`` so argv is parsed once
by the shared launcher helper before Tk starts (W4-5).
"""

import os

_script_dir = os.path.dirname(os.path.abspath(__file__))

from audio_suite_shared.venv_bootstrap import ensure_venv_interpreter

ensure_venv_interpreter(_script_dir)

from audio_suite_shared.preflight import guard_or_exit

guard_or_exit(_script_dir)

from audio_suite_shared.app_bootstrap import configure_logging

configure_logging("stem_separator")

if __name__ == "__main__":
    from stem_separator.app import main

    main()
