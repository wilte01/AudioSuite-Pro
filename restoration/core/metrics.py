"""What a restoration mode measured on the audio it actually wrote.

Every mode in F-M4 reports before/after numbers taken from the **rendered**
audio, never from the settings that produced it (``PLAN_2026-11-03_3.0.0``
§4.2).  A mask setting, a threshold or a width is a request; these numbers are
the result, and a mode that cannot measure itself says so instead of claiming a
repair.

This module holds the base every mode's metrics derive from, so a report can
print one shape while each mode names its own measurements.

Changed in 3.0.0: new base type for the restoration modes' rendered-audio
metrics (F-M4 order #6).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class RepairMetrics:
    """Before/after measurements of one repair, taken from its output.

    Subclasses add the fields their mode measures and override
    :meth:`describe` to say it in one line for the batch report.
    """

    #: The mode's identifier, spelled as its CLI ``--mode`` value.
    MODE: ClassVar[str] = ""

    @property
    def mode(self) -> str:
        """Return the mode identifier, e.g. ``"decrackle"``.

        Returns:
            The class's ``MODE``.
        """
        return type(self).MODE

    def describe(self) -> str:
        """Return one line naming what was measured.

        Returns:
            The batch report's summary of this repair.

        Raises:
            NotImplementedError: Always; each mode supplies its own wording.
        """
        raise NotImplementedError(
            f"{type(self).__name__} must describe its own measurements"
        )
