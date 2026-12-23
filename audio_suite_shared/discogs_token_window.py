"""discogs_token_window.py — shared Discogs API token window (D50).

The Tag Editor's Lookup panel and the CD Ripper's Discogs Fallback both need
the free Discogs API token.  They open this one window instead of each asking
in its own private prompt, so a token can be added and stored from whichever
program needs it first.  The token is masked while typed, stored encrypted in
the suite config, and never shown again; the caption only names where the
token resolves from.

Changed in 3.8.0: new module — shared Discogs token window for the Tag Editor
and the CD Ripper.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

from audio_suite_shared import styles
from audio_suite_shared.exceptions import AudioSuiteError, user_message_for
from audio_suite_shared.metadata_providers import (
    clear_discogs_token,
    describe_discogs_token_state,
    discogs_token_env_active,
    has_stored_discogs_token,
    load_discogs_token,
    save_discogs_token,
)

#: Short labels in the shared window; details live in the program guides.
HELP_TEXT = "Paste a free Discogs API token from discogs.com."
HELP_STEPS_TEXT = "Account Settings > Developers > Generate new token."
HELP_STORAGE_TEXT = "Stored encrypted and never shown again."
#: Result messages passed to the caller's on_change callback.
SAVED_MESSAGE = "Discogs token stored (encrypted)."
SAVED_ENV_MESSAGE = "Token stored, but DISCOGS_TOKEN is still active."
CLEARED_MESSAGE = "Discogs token cleared."
CLEARED_ENV_MESSAGE = "Saved token cleared. DISCOGS_TOKEN is still active."


class DiscogsTokenWindow(tk.Toplevel):
    """Shared modal window that stores or clears the Discogs API token."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        on_change: Callable[[str], None] | None = None,
    ) -> None:
        owner = parent.winfo_toplevel()
        super().__init__(owner)
        self._owner = owner
        self._on_change = on_change
        self.title("Discogs API Token")
        self.configure(bg=styles.BG_WHITE)
        self.resizable(False, False)
        self.transient(owner)
        self.token_var = tk.StringVar(self)
        self.status_var = tk.StringVar(self, value=describe_discogs_token_state())
        self.hint_var = tk.StringVar(self)
        self.clear_button: tk.Button | None = None
        self._grab_after_id = ""
        self._build()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())
        self._center_over(owner)
        self.entry.focus_set()
        self._grab_after_id = self.after_idle(self._grab_modal)

    def _build(self) -> None:
        body = tk.Frame(self, bg=styles.BG_WHITE, padx=18, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(
            body,
            text="Discogs API Token",
            font=styles.FONT_HEADER,
            fg=styles.get_main(),
            bg=styles.BG_WHITE,
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            body,
            text=HELP_TEXT,
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            justify="left",
            anchor="w",
            wraplength=520,
        ).pack(fill="x", pady=(6, 2))
        tk.Label(
            body,
            text=HELP_STEPS_TEXT,
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            justify="left",
            anchor="w",
            wraplength=520,
        ).pack(fill="x")
        tk.Label(
            body,
            textvariable=self.status_var,
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            justify="left",
            anchor="w",
            wraplength=520,
        ).pack(fill="x", pady=(8, 10))
        tk.Label(
            body,
            text="Discogs API token:",
            font=styles.FONT_LABEL,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
            anchor="w",
        ).pack(fill="x")
        self.entry = tk.Entry(
            body,
            textvariable=self.token_var,
            show="*",
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
            relief=tk.SOLID,
            borderwidth=1,
            width=56,
        )
        self.entry.pack(fill="x", pady=(3, 0))
        self.entry.bind("<Return>", lambda _event: self.save_token())
        tk.Label(
            body,
            text=HELP_STORAGE_TEXT,
            font=styles.FONT_CAPTION,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            justify="left",
            anchor="w",
            wraplength=520,
        ).pack(fill="x", pady=(4, 0))
        tk.Label(
            body,
            textvariable=self.hint_var,
            font=styles.FONT_CAPTION,
            fg=styles.COLOR_ERROR,
            bg=styles.BG_WHITE,
            justify="left",
            anchor="w",
            wraplength=520,
        ).pack(fill="x", pady=(5, 0))
        actions = tk.Frame(body, bg=styles.BG_WHITE)
        actions.pack(fill="x", pady=(12, 0))
        if has_stored_discogs_token():
            self.clear_button = tk.Button(
                actions,
                text="Clear Saved Token",
                command=self.clear_saved_token,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_SUB,
                activebackground=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
                relief=tk.FLAT,
                borderwidth=0,
                cursor="hand2",
            )
            self.clear_button.pack(side="left")
        # Right-aligned like the suite's other dialogs: Save Token, then Cancel.
        self.cancel_button = tk.Button(
            actions,
            text="Cancel",
            command=self.close,
            font=styles.FONT_BUTTON,
        )
        self.cancel_button.pack(side="right")
        self.save_button = tk.Button(
            actions,
            text="Save Token",
            command=self.save_token,
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
        )
        self.save_button.pack(side="right", padx=(0, 8))

    def _center_over(self, owner: tk.Misc) -> None:
        """Place the window over its owner, clamped to the top-left corner."""
        self.update_idletasks()
        width = max(self.winfo_reqwidth(), 560)
        height = self.winfo_reqheight()
        try:
            x = owner.winfo_rootx() + max(0, (owner.winfo_width() - width) // 2)
            y = owner.winfo_rooty() + max(0, (owner.winfo_height() - height) // 2)
        except tk.TclError:
            x, y = 0, 0
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _fit_height(self) -> None:
        """Grow or shrink the window after a hint wraps to another line."""
        self.update_idletasks()
        width = max(self.winfo_reqwidth(), 560)
        height = self.winfo_reqheight()
        self.geometry(f"{width}x{height}+{self.winfo_x()}+{self.winfo_y()}")

    def _show_hint(self, text: str) -> None:
        """Show a validation or error message and keep all of it visible."""
        self.hint_var.set(text)
        self._fit_height()

    def _grab_modal(self) -> None:
        """Take the input grab once the window is mapped."""
        self._grab_after_id = ""
        try:
            if self.winfo_exists():
                self.grab_set()
        except tk.TclError:
            pass

    def save_token(self) -> None:
        """Store the stripped token encrypted, then report and close."""
        token = self.token_var.get().strip()
        if not token:
            self._show_hint("Paste a Discogs API token, then click Save Token.")
            self.entry.focus_set()
            return
        try:
            save_discogs_token(token)
        except AudioSuiteError as exc:
            self._show_hint(user_message_for(exc))
            self.entry.focus_set()
            return
        message = SAVED_ENV_MESSAGE if discogs_token_env_active() else SAVED_MESSAGE
        self.token_var.set("")
        self.close()
        self._notify(message)

    def clear_saved_token(self) -> None:
        """Clear the stored token, then report and close."""
        try:
            clear_discogs_token()
        except AudioSuiteError as exc:
            self._show_hint(user_message_for(exc))
            return
        message = CLEARED_ENV_MESSAGE if discogs_token_env_active() else CLEARED_MESSAGE
        self.token_var.set("")
        self.close()
        self._notify(message)

    def destroy(self) -> None:
        """Cancel a pending modal-grab callback, then destroy the window."""
        if self._grab_after_id:
            try:
                self.after_cancel(self._grab_after_id)
            except tk.TclError:
                pass
            self._grab_after_id = ""
        super().destroy()

    def close(self) -> None:
        """Close the window without changing the stored token."""
        try:
            self.token_var.set("")
        except tk.TclError:
            pass
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()

    def _notify(self, message: str) -> None:
        if self._on_change is not None:
            self._on_change(message)


def open_discogs_token_window(
    parent: tk.Misc,
    *,
    on_change: Callable[[str], None] | None = None,
) -> DiscogsTokenWindow:
    """Open the shared Discogs token window on *parent*'s toplevel.

    Args:
        parent: Any widget in the program that needs the token.
        on_change: Callback invoked with a short result message after the
            token is stored or cleared; not called on Cancel.

    Returns:
        The non-blocking modal window, for tests and callers that need it.
    """
    return DiscogsTokenWindow(parent, on_change=on_change)


def ensure_discogs_token(
    parent: tk.Misc,
    *,
    on_change: Callable[[str], None] | None = None,
    on_saved: Callable[[], None] | None = None,
) -> bool:
    """Return True when a Discogs token is available, else open the window.

    This is the shared "first program to need the token opens it" check: a
    caller that gets ``False`` shows its own waiting status; when the user
    saves a token in the shared window, *on_saved* runs so the waiting search
    can continue.  Clear or Cancel never runs *on_saved*.

    Args:
        parent: Any widget in the program that needs the token.
        on_change: Callback invoked with the result message after a change.
        on_saved: Callback invoked after *on_change* when a save now makes a
            token available.

    Returns:
        True when a token already resolves; False when the window was opened
        instead.
    """
    if load_discogs_token():
        return True

    def _changed(message: str) -> None:
        if on_change is not None:
            on_change(message)
        if on_saved is not None and load_discogs_token():
            on_saved()

    open_discogs_token_window(parent, on_change=_changed)
    return False
