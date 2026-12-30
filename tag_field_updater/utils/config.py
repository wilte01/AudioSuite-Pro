"""config.py — Action-group persistence for the filename source (F-01).

An *action group* is a named set of filename patterns plus the write mode they
were agreed with.  It is what makes a filename run repeatable: the library's
naming convention is recorded once and reloaded by name instead of retyped.

Storage follows the suite's shared-config rule (``AGENTS.md``, *Shared Config
Pattern*): the groups live in ``audio_suite_config.json`` under one key, via
``audio_suite_shared.suite_config``.  There is deliberately no tool-local JSON
file, and the feature needs none of the documented exceptions.

Reading is defensive — a hand-edited or older config must not break the GUI —
while writing is exact, so a malformed entry that was never saved by this
module cannot replace a good one.

Changed in 2.2.0: new — the action-group half of F-01.

Changed in 3.8.0: rule templates (named ordered lists of conditional field
rules) are stored next to the action groups under
``tag_field_updater_rule_templates``; the action-group format and functions
are unchanged (plan WP-8).

Changed in 4.1.0: the five surface settings (rule template, saved group,
filename mode, pattern text and blank-fill mode) live in one top-level shared
store; an old nested ``card_settings`` copy is read through
``suite_config.load_shared_preference`` until a shared value is saved (W4-3).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from audio_suite_shared import suite_config
from audio_suite_shared.parameter_spec import ParameterSpec

from ..core import parameters
from ..core.rule_templates import (
    FieldRule,
    RuleTemplate,
    RuleTemplateError,
    validate_rule,
)

logger = logging.getLogger(__name__)

#: Single config key holding every saved group.
ACTION_GROUPS_KEY = "tag_field_updater_action_groups"
#: Config key holding saved rule templates (WP-8).
RULE_TEMPLATES_KEY = "tag_field_updater_rule_templates"


@dataclass(frozen=True)
class ActionGroup:
    """A named filename pattern set.

    Attributes:
        name: The name the group is saved under.
        patterns: Patterns in the order they are tried.
        only_fill_blanks: Whether a parsed field may overwrite an existing tag.
    """

    name: str
    patterns: tuple[str, ...]
    only_fill_blanks: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-ready form stored in the shared config."""
        return {
            "patterns": list(self.patterns),
            "only_fill_blanks": self.only_fill_blanks,
        }


def _coerce_group(name: str, raw: Any) -> ActionGroup | None:
    """Build a group from one stored entry, or None if it is unusable.

    A stored group that cannot be read is ignored rather than guessed at: a
    half-parsed pattern list would tag files the user never described.
    """
    if not isinstance(raw, dict):
        return None
    patterns = raw.get("patterns")
    if not isinstance(patterns, list) or not patterns:
        return None
    if not all(isinstance(pattern, str) and pattern.strip() for pattern in patterns):
        return None
    fill = raw.get("only_fill_blanks", True)
    return ActionGroup(
        name=name,
        patterns=tuple(patterns),
        only_fill_blanks=bool(fill) if isinstance(fill, bool) else True,
    )


def load_action_groups() -> dict[str, ActionGroup]:
    """Read every saved group, skipping unusable entries.

    Returns:
        Group name → :class:`ActionGroup`, in stored order.  An absent or
        malformed config value yields an empty dict rather than raising, so a
        damaged config cannot stop the tool from starting.
    """
    raw = suite_config.load_value(ACTION_GROUPS_KEY, {})
    if not isinstance(raw, dict):
        logger.warning(
            "Ignoring %s: expected an object, found %s",
            ACTION_GROUPS_KEY,
            type(raw).__name__,
        )
        return {}
    groups: dict[str, ActionGroup] = {}
    for name, entry in raw.items():
        if not isinstance(name, str) or not name.strip():
            continue
        group = _coerce_group(name, entry)
        if group is None:
            logger.warning("Ignoring unusable action group %r", name)
            continue
        groups[name] = group
    return groups


def get_action_group(name: str) -> ActionGroup | None:
    """Return the saved group called *name*, or None if it is not saved.

    Args:
        name: Group name to look up.
    """
    return load_action_groups().get(name)


def save_action_group(
    name: str, patterns: tuple[str, ...] | list[str], *, only_fill_blanks: bool = True
) -> ActionGroup:
    """Store a group under *name*, replacing any group already saved there.

    Args:
        name: Group name; whitespace-trimmed.
        patterns: Patterns in the order they are tried.
        only_fill_blanks: Whether the run only fills empty fields.

    Returns:
        The group as saved.

    Raises:
        ValueError: If the name is blank or the pattern list is empty.
    """
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("an action group needs a name")
    clean_patterns = tuple(pattern.strip() for pattern in patterns if pattern.strip())
    if not clean_patterns:
        raise ValueError(
            f"action group {clean_name!r} needs at least one filename pattern"
        )

    group = ActionGroup(
        name=clean_name,
        patterns=clean_patterns,
        only_fill_blanks=only_fill_blanks,
    )
    stored = {
        existing_name: existing.to_dict()
        for existing_name, existing in load_action_groups().items()
    }
    stored[clean_name] = group.to_dict()
    suite_config.save_value(ACTION_GROUPS_KEY, stored)
    return group


def delete_action_group(name: str) -> bool:
    """Remove the group called *name*.

    Args:
        name: Group name to remove.

    Returns:
        True if a group was removed, False if it was not saved.  ``save_value``
        failures propagate — a delete that silently did nothing would leave the
        GUI listing a group the config no longer has.
    """
    groups = load_action_groups()
    if name not in groups:
        return False
    stored = {
        existing_name: existing.to_dict()
        for existing_name, existing in groups.items()
        if existing_name != name
    }
    suite_config.save_value(ACTION_GROUPS_KEY, stored)
    return True


def load_rule_templates() -> dict[str, RuleTemplate]:
    """Read every saved rule template, skipping unusable entries.

    Returns:
        Template name → :class:`RuleTemplate`, in stored order.  An absent or
        malformed config value yields an empty dict rather than raising.
    """
    raw = suite_config.load_value(RULE_TEMPLATES_KEY, {})
    if not isinstance(raw, dict):
        logger.warning(
            "Ignoring %s: expected an object, found %s",
            RULE_TEMPLATES_KEY,
            type(raw).__name__,
        )
        return {}
    templates: dict[str, RuleTemplate] = {}
    for name, entry in raw.items():
        if not isinstance(name, str) or not name.strip():
            continue
        template = _coerce_rule_template(name, entry)
        if template is None:
            logger.warning("Ignoring unusable rule template %r", name)
            continue
        templates[name] = template
    return templates


def _coerce_rule_template(name: str, raw: Any) -> RuleTemplate | None:
    """Build a rule template from one stored entry, or None if unusable."""
    if not isinstance(raw, dict):
        return None
    rules_raw = raw.get("rules")
    if not isinstance(rules_raw, list) or not rules_raw:
        return None
    rules: list[FieldRule] = []
    for item in rules_raw:
        try:
            rules.append(FieldRule.from_dict(item))
        except RuleTemplateError as exc:
            logger.warning("Ignoring unusable rule in template %r: %s", name, exc)
            return None
    return RuleTemplate(name=name, rules=tuple(rules))


def get_rule_template(name: str) -> RuleTemplate | None:
    """Return the saved rule template called *name*, or None."""
    return load_rule_templates().get(name)


def save_rule_template(
    name: str, rules: tuple[FieldRule, ...] | list[FieldRule]
) -> RuleTemplate:
    """Store a rule template under *name*, replacing any template there.

    Args:
        name: Template name; whitespace-trimmed.
        rules: Ordered rules; every rule is validated before saving.

    Returns:
        The template as saved.

    Raises:
        RuleTemplateError: If the name is blank, the rule list is empty or a
            rule is invalid.
    """
    clean_name = name.strip()
    if not clean_name:
        raise RuleTemplateError("a rule template needs a name")
    clean_rules = tuple(rules)
    if not clean_rules:
        raise RuleTemplateError(f"rule template {clean_name!r} needs at least one rule")
    for rule in clean_rules:
        validate_rule(rule)
    template = RuleTemplate(name=clean_name, rules=clean_rules)
    stored = {
        existing_name: existing.to_dict()
        for existing_name, existing in load_rule_templates().items()
    }
    stored[clean_name] = template.to_dict()
    suite_config.save_value(RULE_TEMPLATES_KEY, stored)
    return template


def delete_rule_template(name: str) -> bool:
    """Remove the saved rule template called *name*.

    Returns:
        True if a template was removed, False if it was not saved.
    """
    templates = load_rule_templates()
    if name not in templates:
        return False
    stored = {
        existing_name: existing.to_dict()
        for existing_name, existing in templates.items()
        if existing_name != name
    }
    suite_config.save_value(RULE_TEMPLATES_KEY, stored)
    return True


def _load_stored(spec: ParameterSpec) -> object:
    """Return a saved surface setting from the shared or legacy store."""
    legacy_name = parameters.STATE_VARIABLES[spec.key]
    return suite_config.load_shared_preference(
        spec.saved_key, None, legacy_key=legacy_name
    )


def _save_value(
    spec: ParameterSpec, value: object, normalizer: Callable[[object], object]
) -> None:
    """Persist one normalized surface setting, keeping a failed write non-fatal."""
    try:
        suite_config.save_value(spec.saved_key, normalizer(value))
    except Exception as exc:  # noqa: BLE001 - a failed preference write is harmless
        logger.warning("Could not save %s config: %s", spec.key, exc, exc_info=True)


def load_selected_template() -> str:
    """Return the saved rule-template name, or blank when unset."""
    return parameters.normalize_rule_template(_load_stored(parameters.RULE_TEMPLATE))


def save_selected_template(value: object) -> None:
    """Persist the selected rule-template name."""
    _save_value(parameters.RULE_TEMPLATE, value, parameters.normalize_rule_template)


def load_selected_group() -> str:
    """Return the saved action-group name, or blank when unset."""
    return parameters.normalize_action_group(_load_stored(parameters.ACTION_GROUP))


def save_selected_group(value: object) -> None:
    """Persist the selected action-group name."""
    _save_value(parameters.ACTION_GROUP, value, parameters.normalize_action_group)


def load_filename_mode() -> bool:
    """Return whether the filename source is switched on, default off."""
    return bool(
        parameters.normalize_filename_mode(_load_stored(parameters.FILENAME_MODE))
    )


def save_filename_mode(value: object) -> None:
    """Persist the filename-source switch."""
    _save_value(parameters.FILENAME_MODE, value, parameters.normalize_filename_mode)


def load_patterns() -> str:
    """Return the saved pattern lines, or the shared default pattern set."""
    return parameters.normalize_patterns(_load_stored(parameters.PATTERNS))


def save_patterns(value: object) -> None:
    """Persist the pattern box's text in canonical line form."""
    _save_value(parameters.PATTERNS, value, parameters.normalize_patterns)


def load_only_fill_blanks() -> bool:
    """Return whether tags are only filled when blank, default on."""
    return bool(
        parameters.normalize_only_fill_blanks(_load_stored(parameters.ONLY_FILL_BLANKS))
    )


def save_only_fill_blanks(value: object) -> None:
    """Persist the blank-fill write mode."""
    _save_value(
        parameters.ONLY_FILL_BLANKS, value, parameters.normalize_only_fill_blanks
    )


#: Parameter key -> saver for the surface that traces a variable.
PREFERENCE_SAVERS: dict[str, Callable[[object], None]] = {
    parameters.RULE_TEMPLATE.key: save_selected_template,
    parameters.ACTION_GROUP.key: save_selected_group,
    parameters.FILENAME_MODE.key: save_filename_mode,
    parameters.PATTERNS.key: save_patterns,
    parameters.ONLY_FILL_BLANKS.key: save_only_fill_blanks,
}
