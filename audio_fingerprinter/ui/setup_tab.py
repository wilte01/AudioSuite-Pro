# Changed in 3.5.1: the shared caption becomes a Guide link to this tool's
# guide (Phase 1).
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
column.  The preset row and the *Include subfolders* switch stay outside it,
above it, so the page reads control strip, global options, local options,
then the **START FINGERPRINTING** button at the bottom.  The match score and
audio length are sliders, each bounded by the range the command accepts.

Changed in 3.7.0: field order follows dependencies (D42).  The AcoustID lookup
switch moves above the API key controls it governs, and MBID Region moves
directly below the MusicBrainz-identifier switch whose tie-breaking it does.
"""

import tkinter as tk
from typing import Any, Callable, cast

from audio_suite_shared import styles, ui_common
from audio_suite_shared.ui_common import BaseSetupFrame, GuideLink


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
        super().__init__(
            parent,
            recursive_var=self._recursive_var,
            recursive_target="audio_fingerprinter.setup.recursive",
            scrollable_options=True,
            **kwargs,
        )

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

        # ── Lookup switch ─────────────────────────────────────────────────────
        # The lookup switch decides whether an AcoustID key is needed, so it
        # sits above the key controls it governs (D42 field-order rule).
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
        GuideLink(
            self.options_target,
            "audio_fingerprinter.setup.api_key",
            text="Guide: API key",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(2, 0))

        # ── Write options ─────────────────────────────────────────────────────
        def add_guide_checkbutton(
            text: str,
            variable: tk.Variable,
            target_key: str,
            link_text: str,
            wraplength: int = 0,
        ) -> None:
            row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
            row.pack(fill="x", pady=2)
            tk.Checkbutton(
                row,
                text=text,
                variable=variable,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                selectcolor=styles.BG_WHITE,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
                font=styles.FONT_BODY,
                wraplength=wraplength,
                justify=tk.LEFT,
            ).pack(side=tk.LEFT)
            GuideLink(
                row,
                target_key,
                text=link_text,
                bg=styles.BG_WHITE,
            ).pack(side=tk.LEFT, padx=(8, 0))

        add_guide_checkbutton(
            "Write AcoustID tags to matched files",
            self._write_tags_var,
            "audio_fingerprinter.setup.write_tags",
            "Guide: Tag writing",
        )
        add_guide_checkbutton(
            "Also write MusicBrainz identifiers (track / artist / album) on a match",
            self._write_mbids_var,
            "audio_fingerprinter.setup.mbids",
            "Guide: MusicBrainz tags",
            wraplength=520,
        )
        # MBID Region breaks ties between releases when writing those MBIDs, so
        # it follows the switch that enables the writing (D42 field-order rule).
        region_row = tk.Frame(self.options_target, bg=styles.BG_WHITE)
        region_row.pack(fill="x", pady=(2, 0))
        tk.Label(
            region_row,
            text="MBID Region:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side=tk.LEFT, padx=(0, 5))
        tk.Entry(
            region_row,
            textvariable=self._mbid_region_var,
            width=5,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).pack(side=tk.LEFT)
        add_guide_checkbutton(
            "Query MusicBrainz directly",
            self._musicbrainz_var,
            "audio_fingerprinter.setup.musicbrainz",
            "Guide: MusicBrainz lookup",
        )
        add_guide_checkbutton(
            "Also write the retrieved ISRCs",
            self._write_isrc_var,
            "audio_fingerprinter.setup.write_isrc",
            "Guide: ISRC write",
        )
        add_guide_checkbutton(
            "Submit the files' own ISRCs to MusicBrainz",
            self._submit_isrc_var,
            "audio_fingerprinter.setup.submit_isrc",
            "Guide: ISRC submission",
        )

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
        GuideLink(
            self.options_target,
            "audio_fingerprinter.setup.isrc_rules",
            text="Guide: Submission rules",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(2, 0))

        add_guide_checkbutton(
            "Album Match",
            self._album_mode_var,
            "audio_fingerprinter.setup.album_match",
            "Guide: Album Match",
        )

        ui_common.slider_row(
            self.options_target,
            "Min Score",
            self._threshold_var,
            0.0,
            1.0,
            0.05,
            label_width=22,
        )
        # Step 1: Tk aligns a scale's stops to its resolution from ``from_``,
        # so a step of 5 would offer 601 and the command refuses it.
        ui_common.slider_row(
            self.options_target,
            "Max Length (sec)",
            self._max_length_var,
            1,
            600,
            1,
            label_width=22,
        )

        def update_fpcalc_status(text: str, ok: bool) -> None:
            self._fpcalc_status.config(
                text=text, fg=styles.get_main() if ok else "#cc0000"
            )

        self.update_fpcalc_status = update_fpcalc_status
        self.fpcalc_status_label = self._fpcalc_status
