"""AcoustID API-key storage — encrypted persistence + environment fallback.

The key is stored at the top level of ``audio_suite_config.json`` under
``acoustid_api_key``, encrypted with the suite's shared ``KeyManager``.
Resolution order is:

    ``ACOUSTID_API_KEY`` env var  >  decrypted ``acoustid_api_key`` config value

Changed in 2.9.0: the credential store is the shared SecretStore (A6).
Changed in 4.1.0: ``describe_source`` gives both surfaces one status caption.
"""

from __future__ import annotations

import logging
import os

from audio_suite_shared.exceptions import handle_audio_errors
from audio_suite_shared.secret_store import SecretStore
from audio_suite_shared.security.key_manager import KeyManager
from audio_suite_shared.suite_config import CONFIG_PATH, load_value, save_value

logger = logging.getLogger(__name__)

CONFIG_KEY = "acoustid_api_key"
ENV_VAR = "ACOUSTID_API_KEY"
#: Old plaintext card setting that held the Master Driver's AcoustID key.
LEGACY_CARD_KEY = "fingerprinter_api_key"

#: The resolution order and the encryption live in ``audio_suite_shared``; this
#: module only names which credential it is and where the config accessors come
#: from, so the fingerprinter's two secrets cannot drift apart.
_STORE = SecretStore(config_key=CONFIG_KEY, env_var=ENV_VAR, label="AcoustID API key")


def get_key_manager() -> KeyManager:
    """Return a KeyManager bound to the suite config file.

    Returns:
        A fresh ``KeyManager`` instance.
    """
    return KeyManager(str(CONFIG_PATH))


@handle_audio_errors(reraise=False, context="load_api_key")
def load_api_key() -> str:
    """Return the configured AcoustID API key, if any.

    Resolution order: ``ACOUSTID_API_KEY`` environment variable, then the
    encrypted ``acoustid_api_key`` value in the suite config.

    Returns:
        The key string, or ``""`` when none is configured.
    """
    return _STORE.load(get_key_manager(), load_value)


def save_api_key(api_key: str) -> None:
    """Encrypt and persist the AcoustID API key.

    Args:
        api_key: The key to store.  An empty string clears the stored key.

    Raises:
        AudioProcessingError: If encryption fails.
    """
    _STORE.save(api_key, get_key_manager(), save_value)


def clear_api_key() -> None:
    """Remove the stored AcoustID API key from the config."""
    _STORE.clear(save_value)


def has_api_key() -> bool:
    """Return whether an API key is available via env var or config."""
    return bool(load_api_key())


def adopt_legacy_card_key() -> bool:
    """Move an old plaintext card key into the encrypted store once.

    Older Master Driver cards saved the AcoustID key in nested
    ``card_settings``.  The card now stores it only encrypted, so a non-empty
    legacy value is encrypted here unless a stored key already exists, and
    the plaintext copy is then removed.  If encryption fails the legacy copy
    is kept and ``False`` is returned, so startup still succeeds.

    Returns:
        Whether a legacy card key was found and handled.
    """
    cards = load_value("card_settings", None)
    if not isinstance(cards, dict) or LEGACY_CARD_KEY not in cards:
        return False
    legacy = cards.get(LEGACY_CARD_KEY)
    value = legacy.strip() if isinstance(legacy, str) else ""
    if value and not load_value(CONFIG_KEY, ""):
        try:
            _STORE.save(value, get_key_manager(), save_value)
        # BLE001 boundary: keep the legacy copy when encryption fails
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not migrate legacy AcoustID API key: %s", exc)
            return False
    cleaned = {key: item for key, item in cards.items() if key != LEGACY_CARD_KEY}
    save_value("card_settings", cleaned)
    return True


def describe_source() -> str:
    """Return a caption naming where the API key resolves from.

    Returns:
        One line for the Setup tab and the card, mirroring the MusicBrainz
        token caption.
    """
    if os.environ.get(ENV_VAR, "").strip():
        return f"API key: set via the {ENV_VAR} environment variable."
    if load_api_key():
        return "API key: stored (encrypted) in the suite config."
    return "No API key configured — lookup will be skipped."
