"""spectral_repair — editing a spectrogram and writing the result back.

The tool is a *new* program rather than a mode of ``spectral_viewer``: the
viewer's manifest and tests promise it never writes audio, and a window that
sometimes rewrites a file would break that promise (F-M2 D-3).

This package holds the tool's GUI-free core; the setup tab, the results tab and
the batch command arrive with the interactive editor (F-M2 order #5).  Importing
it must not drag in tkinter or matplotlib, so the analysis, the selection and
the repair operations stay usable from a headless command and from a test.

Changed in 3.0.0: new package — the spectral repair core (F-M2 order #4).
"""

from __future__ import annotations

__all__: list[str] = []
