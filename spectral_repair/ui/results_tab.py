"""results_tab.py — the measured report the editor shows after every edit.

A repair is only worth trusting if it says what it did, so the pane prints the
numbers the operation measured rather than a sentence it hoped was true: the
cells written, the band's level before and after, and the change in the ring of
cells just outside the selection.  A band-local repair leaves the last figure
near zero; a blind gain change moves it as much as the target, which is the
distinction the plan's negative control exists for (F-M2 D-4).

Changed in 3.0.0: new module — the repair report pane and its formatting
(F-M2 order #5).

Changed in 3.6.0: a multi-region repair names each region and prints its
measured figures (WP-2).
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass

from audio_suite_shared import styles
from spectral_repair.core.file_processor import RepairSettings
from spectral_repair.core.ops import RegionReport, RepairReport


def _measurement_lines(
    item: RegionReport | RepairReport, *, indent: str = ""
) -> list[str]:
    """Return the shared measured lines for one region or a single repair."""
    lines = [
        f"{indent}Cells changed: {item.cells_changed} "
        f"({item.bins_changed} bins x {item.frames_changed} frames)",
        # A fall is printed with a minus sign: "-18.0 dB written" reads as a
        # drop of 18 dB, which is what happened, while the signed removal the
        # dataclass stores is positive.
        f"{indent}Band in the mask: {item.band_before_db:.1f} dB -> "
        f"{item.band_after_db:.1f} dB ({-item.removed_db:+.1f} dB written)",
    ]
    if item.rendered is not None:
        lines.append(
            f"{indent}Band in the audio: {item.rendered.before_db:.1f} dB -> "
            f"{item.rendered.after_db:.1f} dB "
            f"({-item.rendered.change_db:+.1f} dB heard)"
        )
    lines.append(f"{indent}Neighbouring cells: {item.neighbour_change_db:+.1f} dB")
    return lines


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
    lines = [f"Operation: {settings.describe_report(report)}"]
    if report.regions:
        lines.append(f"Regions repaired: {len(report.regions)}")
        for region in report.regions:
            lines.append(region.label)
            lines.extend(_measurement_lines(region, indent="  "))
        return "\n".join(lines)
    lines.extend(_measurement_lines(report))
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

    report_box = tk.Frame(parent, bg=styles.BG_WHITE)
    report_box.pack(fill="x", padx=8, pady=(2, 6))
    report = tk.Text(
        report_box,
        height=7,
        font=styles.FONT_MONO,
        bg=styles.BG_WHITE,
        fg=styles.FG_MAIN,
        relief="flat",
        wrap="word",
        state="disabled",
    )
    scroll = tk.Scrollbar(report_box, orient="vertical", command=report.yview)
    report.configure(yscrollcommand=scroll.set)
    report.pack(side=tk.LEFT, fill="both", expand=True)
    scroll.pack(side=tk.RIGHT, fill="y")
    return ResultsPane(status_label=status, report_text=report)


__all__ = ["ResultsPane", "build_results", "format_report"]
