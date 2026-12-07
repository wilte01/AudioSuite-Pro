"""
setup_tab.py — Setup tab for Audio Fingerprinter.

Opens with the shared DriverControlsPanel mirroring the Master Driver's
source bar and control strip, followed by AcoustID-specific options: the
API key (encrypted persistence), lookup toggle, tag-writing toggle, score
threshold, fpcalc max-length, and the fpcalc binary path.

Changed in 1.2.0: adds the MusicBrainz enrichment and ISRC tag-write toggles
(Sprint 2 Item 2.1) and the ISRC submission toggle with its encrypted OAuth
token (Sprint 2 Item 2.3).

Changed in 3.2.0: renders the shared *Include subfolders* switch below the
options, off by default (REC-2).

Changed in 3.3.0: the tab scrolls its settings.  The AcoustID and MusicBrainz
controls need 949 px of a 857 px notebook at the shipped 850x950 window, so the
start button was clipped off-screen; they now pack into the shared scrolling
column.  The *Include subfolders* switch stays outside the column, and the
**START FINGERPRINTING** button sits at the bottom of the tab below both, so
the page is read top to bottom.
"""

import tkinter as tk
from typing import Any, Callable, cast

from audio_suite_shared import styles
from audio_suite_shared.ui_common import BaseSetupFrame


def build(
    parent: tk.Frame,
    folder_path: tk.StringVar,
    run_mode: tk.StringVar,
    auto_start_var: tk.BooleanVar,
    auto_end_var: tk.BooleanVar,
    clear_logs_var: tk.BooleanVar | None,
    parallel_var: tk.BooleanVar | None,
    lookup_enabled: tk.BooleanVar,
    write_tags: tk.BooleanVar,
    write_mbids: tk.BooleanVar,
    mbid_region: tk.StringVar,
    musicbrainz: tk.BooleanVar,
    write_isrc: tk.BooleanVar,
    submit_isrc: tk.BooleanVar,
    album_mode: tk.BooleanVar,
    threshold: tk.StringVar,
    max_length: tk.StringVar,
    fpcalc_path: tk.StringVar,
    api_key: tk.StringVar,
    api_key_status: tk.StringVar,
    on_browse: Callable[[], None] | None,
    on_browse_fpcalc: Callable[[], None] | None,
    on_save_api_key: Callable[[], None] | None,
    on_clear_api_key: Callable[[], None] | None,
    mb_token: tk.StringVar,
    mb_token_status: tk.StringVar,
    on_save_mb_token: Callable[[], None] | None,
    on_clear_mb_token: Callable[[], None] | None,
    on_start: Callable[..., Any],
    driver_locked: bool = False,
    recursive: tk.BooleanVar | None = None,
) -> dict[str, Any]:
    """Populate the Setup tab.

    Returns:
        Dict with keys: start_btn, fpcalc_status_label, update_fpcalc_status,
        controls_panel.
    """
    frame = _SetupFrame(
        parent,
        title="Audio Fingerprinter",
        start_text="START FINGERPRINTING",
        on_start=on_start,
        folder_path=folder_path,
        run_mode=run_mode,
        auto_start_var=auto_start_var,
        auto_end_var=auto_end_var,
        clear_logs_var=clear_logs_var,
        parallel_var=parallel_var,
        on_browse=on_browse,
        driver_locked=driver_locked,
        pady=15,
        title_pady=(0, 10),
        lookup_enabled=lookup_enabled,
        write_tags=write_tags,
        write_mbids=write_mbids,
        mbid_region=mbid_region,
        musicbrainz=musicbrainz,
        write_isrc=write_isrc,
        submit_isrc=submit_isrc,
        album_mode=album_mode,
        recursive=recursive,
        threshold=threshold,
        max_length=max_length,
        fpcalc_path=fpcalc_path,
        api_key=api_key,
        api_key_status=api_key_status,
        on_browse_fpcalc=on_browse_fpcalc,
        on_save_api_key=on_save_api_key,
        on_clear_api_key=on_clear_api_key,
        mb_token=mb_token,
        mb_token_status=mb_token_status,
        on_save_mb_token=on_save_mb_token,
        on_clear_mb_token=on_clear_mb_token,
    )
    return {
        "start_btn": frame.start_btn,
        "fpcalc_status_label": frame.fpcalc_status_label,
        "update_fpcalc_status": frame.update_fpcalc_status,
        "controls_panel": frame.controls_panel,
    }


class _SetupFrame(BaseSetupFrame):
    """Audio Fingerprinter Setup tab built on the shared BaseSetupFrame."""

    def __init__(
        self,
        parent: tk.Frame,
        lookup_enabled: tk.BooleanVar,
        write_tags: tk.BooleanVar,
        write_mbids: tk.BooleanVar,
        mbid_region: tk.StringVar,
        musicbrainz: tk.BooleanVar,
        write_isrc: tk.BooleanVar,
        submit_isrc: tk.BooleanVar,
        album_mode: tk.BooleanVar,
        threshold: tk.StringVar,
        max_length: tk.StringVar,
        fpcalc_path: tk.StringVar,
        api_key: tk.StringVar,
        api_key_status: tk.StringVar,
        on_browse_fpcalc: Callable[[], None] | None,
        on_save_api_key: Callable[[], None] | None,
        on_clear_api_key: Callable[[], None] | None,
        mb_token: tk.StringVar,
        mb_token_status: tk.StringVar,
        on_save_mb_token: Callable[[], None] | None,
        on_clear_mb_token: Callable[[], None] | None,
        recursive: tk.BooleanVar | None = None,
        **kwargs: Any,
    ) -> None:
        self._recursive_var = recursive
        self._lookup_enabled_var = lookup_enabled
        self._write_tags_var = write_tags
        self._write_mbids_var = write_mbids
        self._mbid_region_var = mbid_region
        self._musicbrainz_var = musicbrainz
        self._write_isrc_var = write_isrc
        self._submit_isrc_var = submit_isrc
        self._album_mode_var = album_mode
        self._threshold_var = threshold
        self._max_length_var = max_length
        self._fpcalc_path_var = fpcalc_path
        self._api_key_var = api_key
        self._api_key_status_var = api_key_status
        self._on_browse_fpcalc = on_browse_fpcalc
        self._on_save_api_key = on_save_api_key
        self._on_clear_api_key = on_clear_api_key
        self._mb_token_var = mb_token
        self._mb_token_status_var = mb_token_status
        self._on_save_mb_token = on_save_mb_token
        self._on_clear_mb_token = on_clear_mb_token
        super().__init__(parent, scrollable_options=True, **kwargs)

    def _build_options(self) -> None:
        # ── fpcalc binary ─────────────────────────────────────────────────────
        tk.Label(
            self.options_target,
            text="fpcalc Binary (auto-detected if empty):",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(8, 0))
        bin_frame = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        bin_frame.pack(fill="x", pady=3)
        tk.Entry(
            bin_frame,
            textvariable=self._fpcalc_path_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
        tk.Button(
            bin_frame,
            text="Browse",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=cast("Callable[..., Any]", self._on_browse_fpcalc),
        ).pack(side=tk.RIGHT)

        self._fpcalc_status = tk.Label(
            self.options_target,
            text="",
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            wraplength=700,
        )
        self._fpcalc_status.pack(anchor="w")

        # ── AcoustID API key ──────────────────────────────────────────────────
        tk.Label(
            self.options_target,
            text="AcoustID API Key:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(8, 0))
        key_frame = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        key_frame.pack(fill="x", pady=3)
        tk.Entry(
            key_frame,
            textvariable=self._api_key_var,
            show="*",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
        tk.Button(
            key_frame,
            text="Save Key",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=cast("Callable[..., Any]", self._on_save_api_key),
        ).pack(side=tk.LEFT, padx=(0, 5))
        tk.Button(
            key_frame,
            text="Clear",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=cast("Callable[..., Any]", self._on_clear_api_key),
        ).pack(side=tk.RIGHT)

        tk.Label(
            self.options_target,
            textvariable=self._api_key_status_var,
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            wraplength=700,
        ).pack(anchor="w")
        tk.Label(
            self.options_target,
            text=(
                "Get a free application key by registering an application at "
                "https://acoustid.org/my-applications (the key shown at "
                "acoustid.org/api-key is the per-user key, only for fingerprint "
                "submission). Keys are stored encrypted in the suite config; the "
                "ACOUSTID_API_KEY environment variable overrides the stored value."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(2, 0))

        # ── Lookup + write options ────────────────────────────────────────────
        tk.Checkbutton(
            self.options_target,
            text="Look up tracks in the AcoustID database",
            variable=self._lookup_enabled_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(anchor="w", pady=(8, 0))
        tk.Checkbutton(
            self.options_target,
            text="Write AcoustID tags to matched files (requires Live Update)",
            variable=self._write_tags_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(anchor="w", pady=2)
        tk.Checkbutton(
            self.options_target,
            text=(
                "Also write MusicBrainz identifiers (track / artist / album) "
                "on a match — needs the option above and Live Update. The album "
                "ID is written only when one release is unambiguous"
            ),
            variable=self._write_mbids_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=2)
        tk.Checkbutton(
            self.options_target,
            text=(
                "Query MusicBrainz directly — retrieve the recording's ISRCs "
                "and release facts, and let MusicBrainz break an AcoustID "
                "near-tie the file's own tags could not settle (one request "
                "per second)"
            ),
            variable=self._musicbrainz_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=2)
        tk.Checkbutton(
            self.options_target,
            text=(
                "Also write the retrieved ISRCs — needs MusicBrainz lookup and "
                "tag writing above, and Live Update"
            ),
            variable=self._write_isrc_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=2)
        tk.Checkbutton(
            self.options_target,
            text=(
                "Submit the files' own ISRCs to MusicBrainz — needs the "
                "MusicBrainz lookup above; a Dry Run shows the exact XML "
                "payload instead of posting it"
            ),
            variable=self._submit_isrc_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=2)

        # ── MusicBrainz submission token ─────────────────────────────────────
        tk.Label(
            self.options_target,
            text="MusicBrainz Token (OAuth, scope submit_isrc):",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(8, 0))
        token_frame = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        token_frame.pack(fill="x", pady=3)
        tk.Entry(
            token_frame,
            textvariable=self._mb_token_var,
            show="*",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
        tk.Button(
            token_frame,
            text="Save Token",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=cast("Callable[..., Any]", self._on_save_mb_token),
        ).pack(side=tk.LEFT, padx=(0, 5))
        tk.Button(
            token_frame,
            text="Clear",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=cast("Callable[..., Any]", self._on_clear_mb_token),
        ).pack(side=tk.RIGHT)

        tk.Label(
            self.options_target,
            textvariable=self._mb_token_status_var,
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            wraplength=700,
        ).pack(anchor="w")
        tk.Label(
            self.options_target,
            text=(
                "A submission creates a pending edit in your MusicBrainz "
                "account: new edits stay open for review for 7 days and the "
                "account's email must be verified. Only ISRCs the files' tags "
                "already carry are sent, minus those already registered. The "
                "token is stored encrypted; the MUSICBRAINZ_TOKEN environment "
                "variable overrides it."
            ),
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(2, 0))

        tk.Checkbutton(
            self.options_target,
            text=(
                "Album Match — cluster each folder's lookups by MusicBrainz "
                "release group; tag only when the album is decided "
                "(ambiguous albums are left untagged)"
            ),
            variable=self._album_mode_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectcolor=styles.BG_WHITE,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            wraplength=700,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=2)

        row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        row.pack(fill="x", pady=(8, 0))

        tk.Label(
            row,
            text="Min Score:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(0, 5))
        tk.Entry(
            row,
            textvariable=self._threshold_var,
            width=8,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=(0, 15))

        tk.Label(
            row,
            text="Max Length (sec):",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(0, 5))
        tk.Entry(
            row,
            textvariable=self._max_length_var,
            width=8,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT, padx=(15, 5))

        tk.Label(
            row,
            text="MBID Region:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(0, 5))
        tk.Entry(
            row,
            textvariable=self._mbid_region_var,
            width=5,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)

        def update_fpcalc_status(text: str, ok: bool) -> None:
            self._fpcalc_status.config(
                text=text, fg=styles.get_main() if ok else "#cc0000"
            )

        self.update_fpcalc_status = update_fpcalc_status
        self.fpcalc_status_label = self._fpcalc_status

        if self._recursive_var is not None:
            self.add_recursive_row(self._recursive_var)
