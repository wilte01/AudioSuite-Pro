"""Diagnosis controller and renderer for the Restoration window.

Changed in 3.6.0: the folder scan, its worker result and its confirmation
dialog live here, separate from ``restoration.ui.app``.  The controller talks
to the window through the typed ``DiagnosisHost`` protocol.

The scan runs on the shared ``SuiteApp`` worker thread.  The worker only
measures and queues its result; the Tk poller calls ``show_diagnosis`` and
that method asks the user before replacing the chain.
"""

from __future__ import annotations

import logging
import os
import tkinter as tk
from collections.abc import Sequence
from queue import SimpleQueue
from tkinter import messagebox
from typing import Any, Callable, Protocol

from audio_suite_shared.exceptions import AudioConfigurationError

from ..core.chain import RECOMMENDATION_ORDER, Stage
from ..core.file_processor import DiagnosisBatch, diagnose_directory

logger = logging.getLogger(__name__)


class DiagnosisHost(Protocol):
    """Window surface the diagnosis controller reads and updates.

    ``RestorationApp`` satisfies this contract, and mypy checks every member
    when the window creates its controller.
    """

    title: str
    folder_path: tk.StringVar
    recursive: tk.BooleanVar
    diagnose_btn: tk.Button | None
    _diagnosis_running: bool
    _ui_updates: SimpleQueue[tuple[Any, ...]]

    def _worker_busy(self) -> bool:
        """Return True while the window's worker or a scan is active."""
        ...

    def _control_stage(self) -> Stage:
        """Build a stage from the window's current controls."""
        ...

    def _set_chain(self, stages: Sequence[Stage]) -> None:
        """Replace the window's stage chain."""
        ...


class DiagnosisController:
    """Run a folder diagnosis off the Tk thread and render its result.

    The host window supplies the queue ``_ui_updates``, the chain controls
    and ``_worker_busy`` through ``DiagnosisHost``; the shell's worker
    hand-off is passed in as a typed callable.
    """

    def __init__(
        self,
        host: DiagnosisHost,
        start_worker: Callable[[Callable[..., None], tuple[Any, ...]], None],
    ) -> None:
        self._host = host
        self._start_worker = start_worker

    def set_busy(self, busy: bool) -> None:
        """Record whether a scan is running and update the Diagnose button."""
        host = self._host
        host._diagnosis_running = busy
        button = host.diagnose_btn
        if button is None:
            return
        try:
            button.config(state=tk.DISABLED if busy else tk.NORMAL)
        except tk.TclError:
            logger.debug("Diagnose button unavailable while updating state")

    def diagnose_folder(self) -> None:
        """Start a folder scan on the worker and leave the window responsive.

        The scan measures the folder off the Tk thread; the poller delivers
        the batch to ``show_diagnosis``, which asks the user before replacing
        the chain.  A batch that is already running owns the shared worker, so
        the scan waits for it to finish.
        """
        host = self._host
        folder = host.folder_path.get().strip()
        if not folder or not os.path.isdir(folder):
            messagebox.showerror(
                "No Directory Selected",
                "Select a folder of audio files to diagnose.",
            )
            return
        if host._worker_busy():
            messagebox.showinfo(
                host.title,
                "A run or diagnosis is already in progress.\n\n"
                "Wait for it to finish before diagnosing.",
            )
            return
        try:
            stage = host._control_stage()
        except (AudioConfigurationError, TypeError, ValueError) as exc:
            messagebox.showwarning(host.title, str(exc))
            return
        self.set_busy(True)
        try:
            self._start_worker(
                self.diagnose_worker,
                (folder, bool(host.recursive.get()), stage),
            )
        except RuntimeError as exc:
            self.set_busy(False)
            messagebox.showerror(host.title, f"Could not start the diagnosis: {exc}")

    def diagnose_worker(self, folder: str, recursive: bool, stage: Stage) -> None:
        """Measure *folder* off the Tk thread and queue the result.

        Args:
            folder: The folder to scan, snapshotted on the Tk thread.
            recursive: Whether discovery walks sub-folders, snapshotted too.
            stage: The current stage's settings, snapshotted too.
        """
        try:
            batch = diagnose_directory(
                folder,
                recursive=recursive,
                threshold=stage.threshold,
                max_run_ms=stage.max_run_ms,
                ratio=stage.crackle_ratio,
                max_width_ms=stage.crackle_max_ms,
                drift_cents=stage.wow_drift_cents,
                rt60_s=stage.dereverb_rt60,
            )
        except Exception as exc:  # noqa: BLE001 - keep the failure on the Tk thread
            logger.exception("Diagnosis failed for %s", folder)
            message = str(exc) or type(exc).__name__
            self._host._ui_updates.put(("diagnosis_error", message))
            return
        self._host._ui_updates.put(("diagnosis", batch))

    def show_diagnosis_error(self, text: str) -> None:
        """Report a failed folder scan on the Tk thread."""
        messagebox.showerror(self._host.title, text)

    def show_diagnosis(self, batch: DiagnosisBatch) -> None:
        """Report a finished diagnosis and replace the chain on Yes (Tk thread).

        Args:
            batch: The measured diagnosis for every file in the folder.
        """
        host = self._host
        if batch.error:
            messagebox.showerror(host.title, batch.error)
            return
        report = "\n".join(batch.text_lines())
        recommended: list[Stage] = []
        seen: set[str] = set()
        for entry in batch.entries:
            if entry.diagnosis is None:
                continue
            for rec in entry.diagnosis.recommended_stages:
                if rec.mode not in seen:
                    seen.add(rec.mode)
                    recommended.append(rec)
        ordered = tuple(
            next(stage for stage in recommended if stage.mode == mode)
            for mode in RECOMMENDATION_ORDER
            if mode in seen
        )
        if not ordered:
            messagebox.showinfo(
                host.title,
                f"{report}\n\nNo repairs recommended.",
            )
            return
        names = ", ".join(stage.mode for stage in ordered)
        if messagebox.askyesno(
            host.title,
            f"{report}\n\nRecommended chain: {names}\n\n"
            "Replace the current chain with these stages? Nothing is written "
            "until you start a run.",
        ):
            host._set_chain(ordered)
