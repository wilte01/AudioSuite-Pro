# Changed in 2.6.0: adds the Exact matching control (F-E9).
# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""Setup tab for the Duplicate Finder.

The shared ``BaseSetupFrame`` supplies the title, the Run Controls strip (source
row, Mode combobox, Browse, the driver's orchestration display) and the
full-width start button; this module adds the controls the tool owns: exact
matching, the similarity threshold, the disposition and the quarantine folder.

Changed in 2.3.0: new duplicate-detection tool (backlog F-02): fingerprint distance,
clustering, cache and quarantine.

Changed in 3.3.0: the tab scrolls its settings.  The comparison group and the
trailing caption need 797 px of a 857 px notebook at the shipped 850x950
window, so a shorter saved window clipped the start button; both now sit in the
shared scrolling column.

Changed in 3.4.0: the slider reads ``THRESHOLD_MIN``/``THRESHOLD_MAX`` from the
core models, the same pair the Master Driver card reads, so the card cannot
offer a range this window does not.

Changed in 3.5.1: the threshold, exact-matching, quarantine and safety
explanations become Guide links (Phase 5).

Changed in 3.7.0: Exact matching sits above Similarity threshold, since the
mode decides whether the fingerprint threshold is used (D42).

Changed in 4.1.0: W4-8 removes the Comparison group heading, builds the four
rows with the shared window/card helpers and the canonical labels, and keeps
the shared preference traces and disposition greying in ``ui/rows.py``.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from audio_suite_shared import styles, ui_common
from audio_suite_shared.ui_common import BaseSetupFrame

from . import rows


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
    threshold: tk.DoubleVar,
    quarantine_dir: tk.StringVar,
    disposition: tk.StringVar,
    exact_mode: tk.StringVar,
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar,
    parallel_var: tk.BooleanVar,
    on_browse: Callable[[], None],
    on_browse_quarantine: Callable[[], None],
    on_disposition_changed: Callable[[str], None],
    on_start: Callable[[], None],
    preset_names: list[str] | None = None,
    on_save_preset: Callable[[str], None] | None = None,
    on_delete_preset: Callable[[str], None] | None = None,
    on_preset_selected: Callable[[str], None] | None = None,
    driver_locked: bool = False,
) -> dict[str, Any]:
    """Populate the Setup tab and return the widgets the window drives.

    Args:
        parent: The notebook frame to build into.
        folder_path: Bound to the source directory entry in the strip.
        run_mode: Bound to the strip's Mode combobox.
        threshold: Bound to the similarity slider (``THRESHOLD_MIN`` to
            ``THRESHOLD_MAX``).
        quarantine_dir: Bound to the quarantine folder entry.
        disposition: Bound to the duplicate-handling combobox (raw values).
        exact_mode: Bound to the exact-matching combobox (``off``/``only``/
            ``also``).
        auto_start_var: Mirror of the driver's Auto Start.
        auto_end_var: Mirror of the driver's Auto End.
        clear_logs_var: Mirror of Clear Logs (display only).
        parallel_var: Mirror of Parallel (display only).
        on_browse: Callback for the strip's Browse button.
        on_browse_quarantine: Callback for the quarantine folder's Browse.
        on_disposition_changed: Called with the selected disposition value
            whenever the combobox changes; the window applies the dependent
            control state through one function.
        on_start: Callback for the start button.
        preset_names: Saved preset names for the combobox.
        on_save_preset: Callback to save the current settings as a preset.
        on_delete_preset: Callback to delete a named preset.
        on_preset_selected: Callback when a preset is picked.
        driver_locked: True when the Master Driver launched this window.

    Returns:
        The widget dict from ``BaseSetupFrame.get_widgets`` plus ``setup_frame``.
    """
    frame = _SetupFrame(
        parent,
        title="Duplicate Finder",
        start_text="SCAN FOR DUPLICATES",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse,
        driver_locked=driver_locked,
        preset_names=preset_names,
        on_save_preset=on_save_preset,
        on_delete_preset=on_delete_preset,
        on_preset_selected=on_preset_selected,
        threshold=threshold,
        quarantine_dir=quarantine_dir,
        disposition=disposition,
        exact_mode=exact_mode,
        on_browse_quarantine=on_browse_quarantine,
        on_disposition_changed=on_disposition_changed,
    )
    widgets = frame.get_widgets()
    widgets["setup_frame"] = frame
    return widgets


class _SetupFrame(BaseSetupFrame):
    """Duplicate Finder Setup tab on the shared ``BaseSetupFrame``."""

    def __init__(
        self,
        parent: tk.Frame,
        *,
        threshold: tk.DoubleVar,
        quarantine_dir: tk.StringVar,
        disposition: tk.StringVar,
        exact_mode: tk.StringVar,
        on_browse_quarantine: Callable[[], None],
        on_disposition_changed: Callable[[str], None],
        **kwargs: Any,
    ) -> None:
        # Bound before super().__init__, which calls _layout() -> _build_options().
        self._threshold = threshold
        self._quarantine_dir = quarantine_dir
        self._disposition = disposition
        self._exact_mode = exact_mode
        self._on_browse_quarantine = on_browse_quarantine
        self._on_disposition_changed = on_disposition_changed
        super().__init__(parent, scrollable_options=True, **kwargs)

    def _build_options(self) -> None:
        """Emit the four shared parameter rows in their canonical order."""
        target = self.options_target

        rows.exact_mode_row(
            target,
            self._exact_mode,
            label_width=18,
            combo_width=12,
            pady=1,
        )
        ui_common.GuideLink(
            target,
            "duplicate_finder.setup.exact",
            text="Guide: Exact matching",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        rows.threshold_row(
            target,
            self._threshold,
            label_width=18,
            length=120,
        )
        ui_common.GuideLink(
            target,
            "duplicate_finder.setup.threshold",
            text="Guide: Similarity threshold",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(4, 6))

        disposition_combo = rows.disposition_row(
            target,
            self._disposition,
            label_width=18,
            combo_width=12,
            pady=(4, 1),
        )
        disposition_combo.bind(
            "<<ComboboxSelected>>",
            lambda _event: self._on_disposition_changed(self._disposition.get()),
        )
        self._disposition_hint = rows.disposition_hint(target)

        (
            self._quarantine_entry,
            self._quarantine_browse,
            self._quarantine_caption,
        ) = rows.quarantine_row(
            target,
            self._quarantine_dir,
            self._on_browse_quarantine,
            label_width=18,
            entry_width=10,
            pady=(2, 0),
        )
        self._quarantine_hint = rows.quarantine_hint(target)
        rows.bind_disposition(
            self._disposition,
            entry=self._quarantine_entry,
            browse=self._quarantine_browse,
            caption=self._quarantine_caption,
            hint=self._disposition_hint,
        )

        ui_common.GuideLink(
            target,
            "duplicate_finder.setup.quarantine",
            text="Guide: Quarantine folder",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 4))
        ui_common.GuideLink(
            target,
            "duplicate_finder.safety",
            text="Guide: Safety and Recovery",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(2, 4))

    def apply_disposition(self, value: str) -> None:
        """Apply the dependent control state for *value*.

        Called by the window's single update function after the variable is
        set, so a pre-fill route and the user's own selection leave the tab in
        the same state.

        Args:
            value: The canonical disposition value now selected.
        """
        rows.apply_disposition(
            value,
            entry=self._quarantine_entry,
            browse=self._quarantine_browse,
            caption=self._quarantine_caption,
            hint=self._disposition_hint,
        )
