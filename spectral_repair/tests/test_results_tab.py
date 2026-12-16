"""Locks for ``ui/results_tab.py``: the report names every measured figure.

Changed in 3.0.0: new locks for the repair report pane (F-M2 order #5).

Changed in 3.5.1: Phase 4 locks the SP-01 empty-state status string.
"""

from __future__ import annotations

from spectral_repair.core.file_processor import RepairSettings
from spectral_repair.core.ops import RenderedBand, RepairReport
from spectral_repair.ui.results_tab import build_results, format_report


def test_the_empty_state_status_stays(parent) -> None:
    pane = build_results(parent)
    assert str(pane.status_label.cget("text")) == "Open an audio file to begin."


def test_the_report_prints_what_was_measured() -> None:
    report = RepairReport(
        operation="attenuate",
        cells_changed=850,
        bins_changed=10,
        frames_changed=85,
        band_before_db=-31.4,
        band_after_db=-43.4,
        neighbour_change_db=0.0,
    )
    settings = RepairSettings(
        operation="attenuate", band_low_hz=900.0, band_high_hz=1100.0
    )

    text = format_report(report, settings)

    assert "Attenuate 900-1100 Hz" in text
    assert "Cells changed: 850 (10 bins x 85 frames)" in text
    assert "Band in the mask: -31.4 dB -> -43.4 dB (-12.0 dB written)" in text
    assert "Neighbouring cells: +0.0 dB" in text
    # No audio measurement was supplied, so no audio line is invented.
    assert "Band in the audio" not in text


def test_the_audio_figure_is_printed_beside_the_mask_figure() -> None:
    """A listener hears less than the mask wrote, and the pane says both."""
    report = RepairReport(
        operation="attenuate",
        cells_changed=850,
        bins_changed=10,
        frames_changed=85,
        band_before_db=67.3,
        band_after_db=49.3,
        neighbour_change_db=0.0,
        rendered=RenderedBand(before_db=67.4, after_db=52.7),
    )
    settings = RepairSettings(
        operation="attenuate", band_low_hz=900.0, band_high_hz=1100.0
    )

    text = format_report(report, settings)

    assert "Band in the mask: 67.3 dB -> 49.3 dB (-18.0 dB written)" in text
    assert "Band in the audio: 67.4 dB -> 52.7 dB (-14.7 dB heard)" in text
    # The mask line comes first: the request, then what it sounded like.
    assert text.index("in the mask") < text.index("in the audio")


def test_a_neighbour_change_is_signed() -> None:
    report = RepairReport(
        operation="heal",
        cells_changed=4,
        bins_changed=2,
        frames_changed=2,
        band_before_db=-20.0,
        band_after_db=-40.0,
        neighbour_change_db=-3.5,
    )
    settings = RepairSettings(operation="heal", band_low_hz=50.0, band_high_hz=60.0)

    text = format_report(report, settings)

    assert "Neighbouring cells: -3.5 dB" in text
    assert "Heal 50-60 Hz" in text
