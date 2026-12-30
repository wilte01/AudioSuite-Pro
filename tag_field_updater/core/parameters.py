"""core/parameters.py — Tag Field Updater's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W4-3).
The standalone window, the Master Driver card, the launcher parser and the
``audiosuite tag-update`` command build every parameter from this definition,
so its label, control, default, order and saved key cannot drift apart.  The
rule-template and saved-group rows are dynamic lists of saved names, so their
specs carry text labels and the default name while the rows fill their
read-only comboboxes from ``utils/config.py``.  ``ParameterSpec(kind="choice")``
cannot describe those rows because it requires a fixed non-empty choice list
with the default inside it; the parity lock therefore checks their spec kinds
as ``text`` and pinned widget controls as ``choice``.  Both surfaces use the
same multi-line pattern editor and default pattern set, the same required hint
and the same dry-run note.  The window, the card and the command line share one
saved value for each of the five settings through ``utils/config.py``.
"""

from __future__ import annotations

from collections.abc import Callable

from audio_suite_shared.parameter_spec import ParameterSpec

from .filename_patterns import DEFAULT_PATTERNS

#: The default patterns, one per line, shown by both surfaces when no value is
#: saved.
DEFAULT_PATTERNS_TEXT: str = "\n".join(DEFAULT_PATTERNS)

#: Defaults for the two dynamic saved-name rows and the switches.
DEFAULT_RULE_TEMPLATE: str = ""
DEFAULT_ACTION_GROUP: str = ""
DEFAULT_FILENAME_MODE: bool = False
DEFAULT_ONLY_FILL_BLANKS: bool = True

#: Shared config keys, one per saved preference; the old nested card copies
#: used the same names.
RULE_TEMPLATE_KEY = "tag_field_updater_rule_template"
ACTION_GROUP_KEY = "tag_field_updater_action_group"
FILENAME_MODE_KEY = "tag_field_updater_filename_mode"
PATTERNS_KEY = "tag_field_updater_patterns"
ONLY_FILL_BLANKS_KEY = "tag_field_updater_only_fill_blanks"

#: The required hint shown while filename mode is ticked with an empty box.
REQUIRED_HINT = (
    "Required when Tag from filenames is ticked \u2014 at least one filename pattern:"
)

#: The dry-run note shown on both surfaces.
DRY_RUN_NOTE = (
    "Filename parses and rule templates start in Dry Run; choose Live Update to write."
)

#: Button texts on the shared group/template management rows.
MANAGEMENT_BUTTONS: tuple[str, ...] = ("Load", "Save as...", "Edit...")

RULE_TEMPLATE = ParameterSpec(
    key="rule_template",
    label="Rule template:",
    kind="text",
    default=DEFAULT_RULE_TEMPLATE,
    saved_key=RULE_TEMPLATE_KEY,
)

ACTION_GROUP = ParameterSpec(
    key="action_group",
    label="Saved group:",
    kind="text",
    default=DEFAULT_ACTION_GROUP,
    saved_key=ACTION_GROUP_KEY,
)

FILENAME_MODE = ParameterSpec(
    key="filename_mode",
    label="Tag from filenames",
    kind="switch",
    default=DEFAULT_FILENAME_MODE,
    saved_key=FILENAME_MODE_KEY,
)

PATTERNS = ParameterSpec(
    key="patterns",
    label="Filename patterns:",
    kind="multiline",
    default=DEFAULT_PATTERNS_TEXT,
    required_hint=REQUIRED_HINT,
    visible_when=FILENAME_MODE.key,
    saved_key=PATTERNS_KEY,
)

ONLY_FILL_BLANKS = ParameterSpec(
    key="only_fill_blanks",
    label="Only fill blank tags",
    kind="switch",
    default=DEFAULT_ONLY_FILL_BLANKS,
    saved_key=ONLY_FILL_BLANKS_KEY,
)

#: The five parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RULE_TEMPLATE,
    ACTION_GROUP,
    FILENAME_MODE,
    PATTERNS,
    ONLY_FILL_BLANKS,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "rule_template": "tag_field_updater_rule_template",
    "action_group": "tag_field_updater_action_group",
    "filename_mode": "tag_field_updater_filename_mode",
    "patterns": "tag_field_updater_patterns",
    "only_fill_blanks": "tag_field_updater_only_fill_blanks",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "rule_template": "rule_template",
    "action_group": "action_group",
    "filename_mode": "filename_mode",
    "patterns": "patterns",
    "only_fill_blanks": "only_fill_blanks",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def _name_normalizer(default: str) -> Callable[[object], str]:
    """Return a normalizer for a saved name, or *default* when unusable."""

    def _normalize(value: object) -> str:
        if isinstance(value, str):
            return value.strip()
        return default

    return _normalize


def _switch_normalizer(default: bool) -> Callable[[object], bool]:
    """Return a normalizer that keeps a real bool, or *default*."""

    def _normalize(value: object) -> bool:
        return value if isinstance(value, bool) else default

    return _normalize


def split_pattern_lines(value: object) -> tuple[str, ...]:
    """Return the non-blank pattern lines in *value*, in order.

    Args:
        value: A pattern box's text, or an unusable object.

    Returns:
        The stripped, non-blank lines; empty when there are none.
    """
    if not isinstance(value, str):
        return ()
    return tuple(line.strip() for line in value.splitlines() if line.strip())


def normalize_patterns(value: object) -> str:
    """Return *value* as canonical pattern lines, or the shared defaults.

    Args:
        value: Saved pattern text or an unusable object.

    Returns:
        One pattern per line, or the default pattern set when the value is
        missing, blank or malformed.
    """
    lines = split_pattern_lines(value)
    if not lines:
        return DEFAULT_PATTERNS_TEXT
    return "\n".join(lines)


normalize_rule_template = _name_normalizer(DEFAULT_RULE_TEMPLATE)
normalize_action_group = _name_normalizer(DEFAULT_ACTION_GROUP)
normalize_filename_mode = _switch_normalizer(DEFAULT_FILENAME_MODE)
normalize_only_fill_blanks = _switch_normalizer(DEFAULT_ONLY_FILL_BLANKS)
