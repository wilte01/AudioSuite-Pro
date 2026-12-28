"""Audio Fingerprinter card for Master Driver UI.

Changed in 1.2.0: adds the MusicBrainz enrichment and ISRC tag-write
toggles.

Changed in 2.3.1: the widget's text colours follow the suite theme instead of
Tk's symbolic defaults (PLAN_restoration_2026-10-31.md T-02).

Changed in 3.2.0: the card carries the batch's *Include subfolders* switch,
built from the shared default (REC-2).

Changed in 3.3.0: the scope switch leads the body, above the description, and
the score threshold and analysis window are sliders bounded by the parser's own
accepted ranges.
Changed in 3.5.1: the description becomes a Guide link to the Overview, and the
ISRC switch keeps its control words without the parenthetical hint (Phase 6).
Changed in 3.7.0: the fpcalc Path row leads the options as in the window, and
the AcoustID API Key row follows the Lookup switch it serves (D43).

Changed in 4.1.0: every row comes from the tool's one parameter definition and
the shared row builders, matching the window's labels, order, masking and
slider steps.  The card gains the MusicBrainz identifier region, the ISRC
submission switch and the MusicBrainz token row, offers Browse for fpcalc, and
saves the shared scope, region and maximum-length preferences
(PLAN_2026-12-26_parameter_consistency.md W2-6).
Changed in 4.1.0: all twelve non-credential card settings save to the tool's
shared store on change, so the window opens on what the card showed (audit).
"""

import tkinter as tk
from tkinter import filedialog, messagebox
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...state.app_state import AppState

from audio_fingerprinter.core import parameters
from audio_fingerprinter.ui import rows as fingerprinter_rows
from audio_fingerprinter.utils import api_key as api_key_store
from audio_fingerprinter.utils import musicbrainz_token as mb_token_store
from audio_fingerprinter.utils import prefs as fingerprinter_preferences
from audio_suite_shared import styles
from audio_suite_shared.exceptions import map_to_audio_error, user_message_for
from audio_suite_shared.ui_common import GuideLink
from audio_suite_shared.ui_rows import spec_text_row
from master_driver.ui.cards._card_base import (
    add_scope_row,
    add_spec_slider_row,
    build_card_shell,
)


def _browse_fpcalc(state: "AppState") -> None:
    """Pick the fpcalc binary with the dialog both surfaces share."""
    path = filedialog.askopenfilename(
        title=parameters.FPCALC_DIALOG_TITLE,
        filetypes=list(parameters.FPCALC_FILETYPES),
    )
    if path:
        state.fingerprinter_fpcalc.set(path)


def _save_api_key(state: "AppState") -> None:
    """Encrypt and store the typed AcoustID key, then refresh the caption."""
    value = state.fingerprinter_api_key.get().strip()
    if not value:
        messagebox.showwarning("Empty API Key", "Enter the key before saving it.")
        return
    try:
        api_key_store.save_api_key(value)
    # BLE001 boundary: a save failure is shown in a dialog
    except Exception as exc:  # noqa: BLE001
        mapped = map_to_audio_error(exc)
        messagebox.showerror(
            "Save Failed",
            f"Could not save the API key:\n{user_message_for(mapped)}",
        )
        return
    state.fingerprinter_api_key.set("")
    state.fingerprinter_api_key_status.set(api_key_store.describe_source())


def _clear_api_key(state: "AppState") -> None:
    """Remove the stored AcoustID key, clear the entry and refresh the caption."""
    api_key_store.clear_api_key()
    state.fingerprinter_api_key.set("")
    state.fingerprinter_api_key_status.set(api_key_store.describe_source())


def _save_mb_token(state: "AppState") -> None:
    """Encrypt and store the typed MusicBrainz token, then refresh the caption."""
    value = state.fingerprinter_mb_token.get().strip()
    if not value:
        messagebox.showwarning(
            "Empty Token", "Enter the MusicBrainz token before saving it."
        )
        return
    try:
        mb_token_store.save_token(value)
    # BLE001 boundary: a save failure is shown in a dialog
    except Exception as exc:  # noqa: BLE001
        mapped = map_to_audio_error(exc)
        messagebox.showerror(
            "Save Failed",
            f"Could not save the MusicBrainz token:\n{user_message_for(mapped)}",
        )
        return
    state.fingerprinter_mb_token.set("")
    state.fingerprinter_mb_token_status.set(mb_token_store.describe_source())


def _clear_mb_token(state: "AppState") -> None:
    """Remove the stored token, clear the entry and refresh the caption."""
    mb_token_store.clear_token()
    state.fingerprinter_mb_token.set("")
    state.fingerprinter_mb_token_status.set(mb_token_store.describe_source())


def _persist_preferences(state: "AppState") -> None:
    """Save every shared setting when the card changes it (D3).

    Args:
        state: The Master Driver state holding the card variables.
    """
    savers = {
        "fingerprinter_recursive": fingerprinter_preferences.save_recursive,
        "fingerprinter_fpcalc": fingerprinter_preferences.save_fpcalc,
        "fingerprinter_lookup": fingerprinter_preferences.save_lookup,
        "fingerprinter_write_tags": fingerprinter_preferences.save_write_tags,
        "fingerprinter_write_mbids": fingerprinter_preferences.save_write_mbids,
        "fingerprinter_mbid_region": fingerprinter_preferences.save_mbid_region,
        "fingerprinter_musicbrainz": fingerprinter_preferences.save_musicbrainz,
        "fingerprinter_write_isrc": fingerprinter_preferences.save_write_isrc,
        "fingerprinter_submit_isrc": fingerprinter_preferences.save_submit_isrc,
        "fingerprinter_album_mode": fingerprinter_preferences.save_album_mode,
        "fingerprinter_threshold": fingerprinter_preferences.save_threshold,
        "fingerprinter_max_length": fingerprinter_preferences.save_max_length,
    }
    for attr, saver in savers.items():
        variable: tk.Variable = getattr(state, attr)
        variable.trace_add(
            "write",
            lambda *_args, _v=variable, _s=saver: _s(_v.get()),
        )


def build(parent: tk.Frame, state: "AppState") -> None:
    """Build the card's body and its module toggle."""

    def _body(body: tk.Frame) -> None:
        add_scope_row(body, state, "fingerprinter_recursive")

        GuideLink(
            body,
            "audio_fingerprinter.overview",
            text="Guide: Overview",
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(0, 6))

        fingerprinter_rows.fpcalc_row(
            body,
            parameters.FPCALC,
            state.fingerprinter_fpcalc,
            lambda: _browse_fpcalc(state),
            pady=1,
        )

        fingerprinter_rows.switch_row(
            body,
            parameters.LOOKUP,
            state.fingerprinter_lookup,
            pady=1,
        )

        state.fingerprinter_api_key_status.set(api_key_store.describe_source())
        fingerprinter_rows.secret_row(
            body,
            parameters.API_KEY.label,
            state.fingerprinter_api_key,
            state.fingerprinter_api_key_status,
            lambda: _save_api_key(state),
            lambda: _clear_api_key(state),
            save_text="Save Key",
            pady=1,
        )

        fingerprinter_rows.switch_row(
            body,
            parameters.WRITE_TAGS,
            state.fingerprinter_write_tags,
            pady=1,
        )
        write_mbids_button = fingerprinter_rows.switch_row(
            body,
            parameters.WRITE_MBIDS,
            state.fingerprinter_write_mbids,
            pady=1,
        )
        spec_text_row(
            body,
            parameters.MBID_REGION,
            state.fingerprinter_mbid_region,
            label_width=22,
            entry_width=5,
            pady=1,
        )
        fingerprinter_rows.switch_row(
            body,
            parameters.MUSICBRAINZ,
            state.fingerprinter_musicbrainz,
            pady=1,
        )
        write_isrc_button = fingerprinter_rows.switch_row(
            body,
            parameters.WRITE_ISRC,
            state.fingerprinter_write_isrc,
            pady=1,
        )
        submit_isrc_button = fingerprinter_rows.switch_row(
            body,
            parameters.SUBMIT_ISRC,
            state.fingerprinter_submit_isrc,
            pady=1,
        )
        fingerprinter_rows.bind_dependency_rows(
            state.fingerprinter_write_tags,
            state.fingerprinter_write_mbids,
            state.fingerprinter_musicbrainz,
            state.fingerprinter_write_isrc,
            state.fingerprinter_submit_isrc,
            write_mbids_button,
            write_isrc_button,
            submit_isrc_button,
        )

        state.fingerprinter_mb_token_status.set(mb_token_store.describe_source())
        fingerprinter_rows.secret_row(
            body,
            parameters.MB_TOKEN.label,
            state.fingerprinter_mb_token,
            state.fingerprinter_mb_token_status,
            lambda: _save_mb_token(state),
            lambda: _clear_mb_token(state),
            save_text="Save Token",
            pady=1,
        )

        fingerprinter_rows.switch_row(
            body,
            parameters.ALBUM_MATCH,
            state.fingerprinter_album_mode,
            pady=1,
        )

        add_spec_slider_row(
            body,
            state,
            parameters.MIN_SCORE,
            parameters.MIN_SCORE.saved_key,
            label_width=22,
        )
        add_spec_slider_row(
            body,
            state,
            parameters.MAX_LENGTH,
            parameters.MAX_LENGTH.saved_key,
            label_width=22,
        )

        _persist_preferences(state)

    build_card_shell(
        parent,
        title="Audio Fingerprinter",
        toggle_var=state.module_toggles["fingerprinter"],
        body_builder=_body,
    )
