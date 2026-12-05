"""
ui/results_tab.py
The Results tab's album report table.

Changed in 2.7.0: the tab shows the album plan's per-track table, the same rows
``refinery_album.csv`` records, so a run's numbers can be read without leaving
the window (F-S6).  The table is built here rather than in the shared builder
because it is the Refinery's own: no other tool plans an album.
Changed in 2.9.0: the shared Results tab is the shell's, so this module keeps
only the album table and the window adds it to the tab the shell built (C1).
Changed in 3.2.0: a recursive album run plans several folders, so the table
adds a ``folder`` column - only when the run planned more than one album - and
the window reconfigures the tree for each run (REC-3).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from audio_suite_shared import styles

#: The album table's columns, in the order ``refinery_album.csv`` writes them.
ALBUM_COLUMNS: tuple[tuple[str, str], ...] = (
    ("file", "File"),
    ("album_lufs", "Album LUFS"),
    ("track_lufs", "Track LUFS"),
    ("track_tp", "True peak dBTP"),
    ("applied_gain_db", "Gain dB"),
    ("limited", "Limited"),
    ("deviation_lu", "From target LU"),
)

#: The column a multi-album run puts first, because a bare file name is then
#: ambiguous between two folders.
FOLDER_COLUMN: tuple[str, str] = ("folder", "Folder")


def album_columns(with_folder: bool) -> tuple[tuple[str, str], ...]:
    """Return the table's columns for a run that planned one or more albums.

    Changed in 3.2.0: a recursive album run plans each discovered folder, so
    *with_folder* adds the ``folder`` column first (REC-3).  A run that planned
    one album keeps the seven columns 2.7.0 built, so its table is unchanged.
    """
    return (FOLDER_COLUMN, *ALBUM_COLUMNS) if with_folder else ALBUM_COLUMNS


def apply_album_columns(tree: ttk.Treeview, with_folder: bool) -> None:
    """Give *tree* the columns and headings *with_folder* asks for.

    The window builds the tree once and every run reconfigures it, so a
    single-album run after a multi-album one drops the folder column instead of
    leaving a blank one.
    """
    columns = album_columns(with_folder)
    tree.configure(columns=[key for key, _heading in columns])
    for key, heading in columns:
        tree.heading(key, text=heading)
        # The true-peak column is wider because its heading is the longest one:
        # at 110 px it was clipped to "True peak dBT", which reads as a
        # different unit.  The folder column is wider still, because its values
        # are paths, not numbers.
        tree.column(
            key,
            width=(
                200
                if key == "file"
                else 160
                if key == "folder"
                else 120
                if key == "track_tp"
                else 110
            ),
            anchor="w" if key in {"file", "folder"} else "e",
            stretch=key == "file",
        )


def build_album_table(parent: tk.Frame) -> dict[str, Any]:
    """Build the album report table under the standard results widgets.

    Args:
        parent: The notebook's Results tab frame.

    Returns:
        ``album_frame``, ``album_tree`` and ``album_caption``.  The frame is not
        packed: a run that planned no album has nothing to show, and the
        completion handler packs it only when it has rows.
    """
    panel = tk.Frame(parent, bg=styles.BG_WHITE, padx=40)

    caption = tk.Label(
        panel,
        text=(
            "Album report — every track measured once, before the run.  "
            "The same table is written to refinery_album.csv."
        ),
        font=styles.FONT_CAPTION,
        bg=styles.BG_WHITE,
        fg=styles.FG_SUB,
        justify=tk.LEFT,
        anchor="w",
    )
    caption.pack(fill="x")

    tree = ttk.Treeview(
        panel,
        columns=[key for key, _heading in ALBUM_COLUMNS],
        show="headings",
        height=6,
    )
    apply_album_columns(tree, False)
    scroll = ttk.Scrollbar(panel, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)

    tree.pack(side=tk.LEFT, fill="x", expand=True)
    scroll.pack(side=tk.RIGHT, fill="y")

    return {"album_frame": panel, "album_tree": tree, "album_caption": caption}
