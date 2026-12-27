"""core/parameters.py — Tag-Based File Reorganizer's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W2-2).
The standalone window and the Master Driver card both build their rows from
these specifications, so the label, order, displayed choices, required caption
and saved key cannot drift apart.  The default pattern templates still come
from :mod:`file_reorganizer.core.defaults`.
"""

from __future__ import annotations

from audio_suite_shared.parameter_spec import Choice, ParameterSpec

from .defaults import DEFAULT_SPECIFIC, DEFAULT_VARIOUS

#: Browse dialog title shown by both surfaces.
DESTINATION_DIR_DIALOG_TITLE = "Select Destination Directory"

DESTINATION_DIR = ParameterSpec(
    key="dest_dir",
    label="Destination Directory:",
    kind="folder",
    default="",
    required_hint=(
        "Required \u2014 a run copies or moves files into this folder. "
        "Choose a destination before you start the batch."
    ),
    saved_key="file_reorganizer_dest_dir",
)

#: Caption shown while the required destination folder is empty.
DESTINATION_REQUIRED: str = DESTINATION_DIR.required_hint

ACTION = ParameterSpec(
    key="action",
    label="Action:",
    kind="choice",
    default="copy",
    choices=(Choice(label="Copy", stored="copy"), Choice(label="Move", stored="move")),
    saved_key="file_reorganizer_action",
)

SPECIFIC_PATTERN = ParameterSpec(
    key="specific_pattern",
    label="Specific Artists Pattern:",
    kind="multiline",
    default=DEFAULT_SPECIFIC,
    saved_key="file_reorganizer_specific_pattern",
)

VARIOUS_PATTERN = ParameterSpec(
    key="various_pattern",
    label="Various Artists Pattern:",
    kind="multiline",
    default=DEFAULT_VARIOUS,
    saved_key="file_reorganizer_various_pattern",
)

#: The four parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    DESTINATION_DIR,
    ACTION,
    SPECIFIC_PATTERN,
    VARIOUS_PATTERN,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "dest_dir": "file_reorg_output_dir",
    "action": "file_reorg_action",
    "specific_pattern": "file_reorg_specific_pattern",
    "various_pattern": "file_reorg_various_pattern",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(STATE_VARIABLES.values())

#: Shared config key -> old nested card_settings variable name.
LEGACY_CARD_KEYS: dict[str, str] = {
    spec.saved_key: STATE_VARIABLES[spec.key] for spec in PARAMETERS
}

#: Card state variable -> shared config key, for legacy nested card migration.
CARD_SETTING_ALIASES: dict[str, str] = {
    card_name: saved_key for saved_key, card_name in LEGACY_CARD_KEYS.items()
}


def destination_caption(destination: str) -> str:
    """Return the required caption for a destination folder.

    Args:
        destination: The destination the user typed or picked.

    Returns:
        The required caption while the destination is blank, otherwise ``""``.
    """
    if not destination.strip():
        return DESTINATION_REQUIRED
    return ""


def action_label(action: str) -> str:
    """Return the displayed label for a stored action id.

    Args:
        action: ``copy`` or ``move``.

    Returns:
        The friendly action label, or the default's label for an unknown id.
    """
    return ACTION.display_for_stored(action)
