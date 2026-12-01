"""User-interface widgets for the Spectral Repair window.

Kept out of ``app.py`` so the window keeps state and the actions, while the
canvas, the parameter panel and the results pane each have one home and can be
built in a test without a mainloop.

Changed in 3.0.0: new package — the editor's canvas, controls and results pane
(F-M2 order #5).
"""

from __future__ import annotations
