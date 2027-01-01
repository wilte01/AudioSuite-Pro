"""The Library Statistics card's M3U and HTML exports reach the run.

Changed in 3.4.0: the window's Export dialog writes M3U and HTML, and its Setup
tab now lists both, but the Master Driver card offered CSV and JSON only.  This
test finds both new rows on the card and reads the built argv back through the
tool's parser.

Changed in 4.1.0: W4-9 locks the card's explicit ``--no-camelot`` override so
a saved true tick cannot leak into a batch run.
"""

from __future__ import annotations

import tkinter as tk

from library_stats.utils import cli_args as stats_cli
from master_driver.runner.arg_builder import _build_utility_tool_args
from master_driver.ui.cards import library_stats_card


class _State:
    """The card's variables plus the two the builder reads for display flags."""

    def __init__(self, parent: tk.Misc) -> None:
        self.module_toggles = {
            "library_stats": tk.BooleanVar(master=parent, value=True)
        }
        self.library_stats_toggle = tk.BooleanVar(master=parent, value=True)
        self.library_stats_incremental = tk.StringVar(
            master=parent, value=stats_cli.INCREMENTAL_SCAN
        )
        self.library_stats_camelot = tk.BooleanVar(master=parent, value=False)
        self.library_stats_export_csv = tk.StringVar(master=parent, value="")
        self.library_stats_export_json = tk.StringVar(master=parent, value="")
        self.library_stats_export_m3u = tk.StringVar(master=parent, value="")
        self.library_stats_export_html = tk.StringVar(master=parent, value="")
        # Changed in 3.8.0: the Rekordbox XML collection export (WP-10).
        self.library_stats_export_rekordbox = tk.StringVar(master=parent, value="")
        self.util_clear_logs_var = tk.BooleanVar(master=parent, value=False)
        self.parallel_var = tk.BooleanVar(master=parent, value=False)


def _find(widget: tk.Misc, cls: type) -> list[tk.Misc]:
    """Return every descendant of *cls* under *widget*."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        if isinstance(child, cls):
            found.append(child)
        found.extend(_find(child, cls))
    return found


def test_the_card_offers_every_export_path(parent: tk.Frame) -> None:
    """Each export path has its own field, wired to its own variable."""
    frame = tk.Frame(parent)
    frame.pack()
    state = _State(parent)
    library_stats_card.build(frame, state)

    bound = {str(entry.cget("textvariable")) for entry in _find(frame, tk.Entry)}
    assert str(state.library_stats_export_m3u) in bound
    assert str(state.library_stats_export_html) in bound
    assert str(state.library_stats_export_rekordbox) in bound


def test_the_m3u_and_html_paths_reach_the_run(parent: tk.Frame, tmp_path) -> None:
    """Both paths travel as their own flag and survive the tool's parser."""
    state = _State(parent)
    m3u = tmp_path / "library.m3u"
    html = tmp_path / "library.html"
    state.library_stats_export_m3u.set(str(m3u))
    state.library_stats_export_html.set(str(html))

    argv = _build_utility_tool_args(
        "library_stats", str(tmp_path), "--dry", "--no-start", "--no-end", state
    )

    parsed = stats_cli.parse(["Library_Stats.pyw", *argv])
    assert parsed.export_m3u == str(m3u)
    assert parsed.export_html == str(html)


def test_the_card_sends_camelot_off_explicitly(parent: tk.Frame, tmp_path) -> None:
    """A false card switch overrides a saved true tick for one run."""
    state = _State(parent)
    state.library_stats_camelot.set(False)

    argv = _build_utility_tool_args(
        "library_stats", str(tmp_path), "--dry", "--no-start", "--no-end", state
    )

    parsed = stats_cli.parse(["Library_Stats.pyw", *argv])
    assert "--no-camelot" in argv
    assert parsed.camelot is False
    assert parsed.camelot_given is True


def test_the_rekordbox_path_reaches_the_run(parent: tk.Frame, tmp_path) -> None:
    """The XML path travels as its own flag and survives the tool's parser."""
    state = _State(parent)
    target = tmp_path / "collection.xml"
    state.library_stats_export_rekordbox.set(str(target))

    argv = _build_utility_tool_args(
        "library_stats", str(tmp_path), "--dry", "--no-start", "--no-end", state
    )

    parsed = stats_cli.parse(["Library_Stats.pyw", *argv])
    assert parsed.export_rekordbox == str(target)
