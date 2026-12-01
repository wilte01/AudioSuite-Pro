"""results_tab.py — the measured report the editor shows after every edit.

A repair is only worth trusting if it says what it did, so the pane prints the
numbers the operation measured rather than a sentence it hoped was true: the
cells written, the band's level before and after, and the change in the ring of
cells just outside the selection.  A band-local repair leaves the last figure
near zero; a blind gain change moves it as much as the target, which is the
distinction the plan's negative control exists for (F-M2 D-4).

Changed in 3.0.0: new module — the repair report pane and its formatting
(F-M2 order #5).
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass

from audio_suite_shared import styles
from spectral_repair.core.file_processor import RepairSettings
from spectral_repair.core.ops import RepairReport


def format_report(report: RepairReport, settings: RepairSettings) -> str:
    """Return the report as the lines the pane shows.

    Args:
        report: The operation's measured report.
        settings: The repair that produced it.

    Returns:
        A newline-separated block, one measurement per line.

    The band is printed twice when the audio was measured: the mask's figure is
    what the operation wrote, the audio's is what the file holds once the band's
    leakage is accounted for, and the second is always the smaller of the two.
    A report that was never measured in the audio prints the mask line alone.
    """
    lines = [
        f"Operation: {settings.describe()}",
        f"Cells changed: {report.cells_changed} "
        f"({report.bins_changed} bins x {report.frames_changed} frames)",
        # A fall is printed with a minus sign: "-18.0 dB written" reads as a
        # drop of 18 dB, which is what happened, while the signed removal the
        # dataclass stores is positive.
        f"Band in the mask: {report.band_before_db:.1f} dB -> "
        f"{report.band_after_db:.1f} dB ({-report.removed_db:+.1f} dB written)",
    ]
    if report.rendered is not None:
        lines.append(
            f"Band in the audio: {report.rendered.before_db:.1f} dB -> "
            f"{report.rendered.after_db:.1f} dB "
            f"({-report.rendered.change_db:+.1f} dB heard)"
        )
    lines.append(f"Neighbouring cells: {report.neighbour_change_db:+.1f} dB")
    return "\n".join(lines)


@dataclass(frozen=True)
class ResultsPane:
    """The status line and the report block below the canvas.

    Attributes:
        status_label: One-line state of the window (what just happened).
        report_text: The measured report of the last edit.
    """

    status_label: tk.Label
    report_text: tk.Text

    def status(self, text: str) -> None:
        """Replace the status line.

        Args:
            text: The sentence to show.
        """
        self.status_label.config(text=text)

    def show(self, text: str) -> None:
        """Replace the report block.

        Args:
            text: The block to show, already formatted.
        """
        self.report_text.config(state="normal")
        self.report_text.delete("1.0", tk.END)
        self.report_text.insert("1.0", text)
        self.report_text.config(state="disabled")


def build_results(parent: tk.Misc) -> ResultsPane:
    """Build the status line and the report block.

    Args:
        parent: Frame the widgets are packed into.

    Returns:
        A :class:`ResultsPane` holding them.
    """
    status = tk.Label(
        parent,
        text="Open an audio file to begin.",
        font=styles.FONT_CAPTION,
        bg=styles.BG_LIGHT,
        fg=styles.FG_SUB,
        anchor="w",
        padx=8,
        pady=3,
    )
    status.pack(fill="x")

    report = tk.Text(
        parent,
        height=7,
        font=styles.FONT_MONO,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        relief="flat",
        wrap="word",
        state="disabled",
    )
    report.pack(fill="x", padx=8, pady=(2, 6))
    return ResultsPane(status_label=status, report_text=report)


__all__ = ["ResultsPane", "build_results", "format_report"]
