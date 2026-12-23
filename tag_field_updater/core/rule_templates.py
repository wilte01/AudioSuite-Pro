"""rule_templates.py — conditional field rules and saved rule templates (WP-8).

A **condition** is a predicate attached to one field rule.  It decides whether
the rule runs: the field is empty or not empty, equals/contains/matches a
regular expression, or the filename matches a glob pattern.

A **rule template** is a named, ordered list of conditional field rules.  Each
rule performs one operation — set, replace, prefix, suffix, change case or the
existing slash rule — and can carry one condition.  Rules run in order against
a working copy of the file's editable tags, so a later rule sees the value an
earlier rule produced, and a preview uses the same evaluation as a live run.

Rule templates are stored in the suite's shared configuration next to the
existing filename action groups (``tag_field_updater_rule_templates``).  The
older action groups keep their format and behaviour; nothing in this module
changes them.

Changed in 3.8.0: new module — conditions and rule templates for WP-8.
"""

from __future__ import annotations

import fnmatch
import json
import logging
import re
import string
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path
from typing import Any

from audio_suite_shared.tag_field_engine import split_slash_genre
from audio_suite_shared.tag_helper import (
    EDITABLE_FIELDS,
    read_editable_tags,
    write_editable_tag,
)

logger = logging.getLogger(__name__)

#: Operations one field rule can perform.
RULE_OPERATIONS: tuple[str, ...] = (
    "set",
    "replace",
    "prefix",
    "suffix",
    "case",
    "slash_rule",
)
OPERATION_LABELS: dict[str, str] = {
    "set": "Set Value",
    "replace": "Replace Text",
    "prefix": "Add Prefix",
    "suffix": "Add Suffix",
    "case": "Change Case",
    "slash_rule": "Slash Rule",
}

#: Case modes for the ``case`` operation.
CASE_MODES: tuple[str, ...] = ("title", "upper", "lower")
CASE_LABELS: dict[str, str] = {
    "title": "Title Case",
    "upper": "Upper Case",
    "lower": "Lower Case",
}

#: Condition kinds a rule can carry.
CONDITION_KINDS: tuple[str, ...] = (
    "always",
    "field_is_empty",
    "field_is_not_empty",
    "field_equals",
    "field_contains",
    "field_regex",
    "filename_matches",
)
CONDITION_LABELS: dict[str, str] = {
    "always": "Always",
    "field_is_empty": "Field is empty",
    "field_is_not_empty": "Field is not empty",
    "field_equals": "Field equals",
    "field_contains": "Field contains",
    "field_regex": "Field matches regex",
    "filename_matches": "Filename matches pattern",
}

#: Condition kinds that need a comparison value.
_VALUED_CONDITIONS: frozenset[str] = frozenset(
    {"field_equals", "field_contains", "field_regex", "filename_matches"}
)


class RuleTemplateError(ValueError):
    """A rule, condition or template that cannot be used as written."""


@dataclass(frozen=True)
class RuleCondition:
    """Predicate deciding whether a field rule runs.

    Attributes:
        kind: One of :data:`CONDITION_KINDS`.
        field: Field the condition reads; empty means the rule's own field.
        value: Comparison text, regex or filename glob, depending on ``kind``.
    """

    kind: str = "always"
    field: str = ""
    value: str = ""

    def to_dict(self) -> dict[str, str]:
        """Return the JSON-ready form, omitting empty optional parts."""
        data: dict[str, str] = {"kind": self.kind}
        if self.field:
            data["field"] = self.field
        if self.value:
            data["value"] = self.value
        return data

    @classmethod
    def from_dict(cls, raw: object) -> RuleCondition:
        """Build a condition from stored JSON, raising on an invalid shape."""
        if raw is None:
            return cls()
        if not isinstance(raw, Mapping):
            raise RuleTemplateError("A rule condition must be an object.")
        return cls(
            kind=_text(raw.get("kind")) or "always",
            field=_text(raw.get("field")),
            value=_text(raw.get("value")),
        )

    def describe(self, rule_field: str) -> str:
        """Return a short human-readable description of this condition."""
        target = self.field or rule_field
        if self.kind == "always":
            return ""
        if self.kind == "field_is_empty":
            return f"{target} is empty"
        if self.kind == "field_is_not_empty":
            return f"{target} is not empty"
        if self.kind == "field_equals":
            return f"{target} equals {self.value!r}"
        if self.kind == "field_contains":
            return f"{target} contains {self.value!r}"
        if self.kind == "field_regex":
            return f"{target} matches /{self.value}/"
        if self.kind == "filename_matches":
            return f"filename matches {self.value!r}"
        return self.kind


@dataclass(frozen=True)
class FieldRule:
    """One operations plus optional condition on an editable tag field.

    Attributes:
        operation: One of :data:`RULE_OPERATIONS`.
        field: Editable field the operation changes.
        value: Operation argument: set value, prefix/suffix text, replacement
            text or case mode.
        find: Text to search for in a ``replace`` rule.
        condition: Predicate deciding whether the rule runs.
    """

    operation: str
    field: str
    value: str = ""
    find: str = ""
    condition: RuleCondition = dataclass_field(default_factory=RuleCondition)

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-ready form stored in the shared config."""
        return {
            "operation": self.operation,
            "field": self.field,
            "value": self.value,
            "find": self.find,
            "condition": self.condition.to_dict(),
        }

    @classmethod
    def from_dict(cls, raw: object) -> FieldRule:
        """Build a rule from stored JSON, raising on an invalid shape."""
        if not isinstance(raw, Mapping):
            raise RuleTemplateError("A rule must be an object.")
        rule = cls(
            operation=_text(raw.get("operation")).lower(),
            field=_text(raw.get("field")).lower(),
            value=_text(raw.get("value")),
            find=_text(raw.get("find")),
            condition=RuleCondition.from_dict(raw.get("condition")),
        )
        validate_rule(rule)
        return rule

    def describe(self) -> str:
        """Return a short human-readable description of this rule."""
        field_name = self.field
        if self.operation == "set":
            text = f"set {field_name} to {self.value!r}"
        elif self.operation == "replace":
            text = f"replace {self.find!r} with {self.value!r} in {field_name}"
        elif self.operation == "prefix":
            text = f"prefix {field_name} with {self.value!r}"
        elif self.operation == "suffix":
            text = f"suffix {field_name} with {self.value!r}"
        elif self.operation == "case":
            mode = CASE_LABELS.get(self.value, self.value)
            text = f"change {field_name} case to {mode}"
        elif self.operation == "slash_rule":
            text = f"apply slash rule to {field_name}"
        else:
            text = f"{self.operation} {field_name}"
        condition_text = self.condition.describe(field_name)
        return f"{text} if {condition_text}" if condition_text else text


@dataclass(frozen=True)
class RuleTemplate:
    """A named ordered list of conditional field rules."""

    name: str
    rules: tuple[FieldRule, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-ready form stored in the shared config."""
        return {"rules": [rule.to_dict() for rule in self.rules]}


@dataclass(frozen=True)
class RuleOutcome:
    """Result of evaluating one rule against one file.

    Attributes:
        file_path: The file the rule was evaluated on.
        field: The rule's editable field.
        rule_index: One-based position of the rule in the template.
        rule_text: Description of the rule that fired (or was skipped).
        before: Value before the rule, or ``None``.
        after: Value after the rule (equal to ``before`` when unchanged).
        fired: Whether the condition matched.
        changed: Whether the rule changed the value.
    """

    file_path: Path
    field: str
    rule_index: int
    rule_text: str
    before: str | None
    after: str | None
    fired: bool
    changed: bool


def _text(value: object) -> str:
    """Return *value* as stripped text, or ``""`` for None."""
    if value is None:
        return ""
    return str(value)


def validate_condition(condition: RuleCondition, rule_field: str) -> None:
    """Check a rule condition against the rule's field.

    Raises:
        RuleTemplateError: If the kind is unknown, the field is not editable,
            a valued condition has no value, or a regex does not compile.
    """
    if condition.kind not in CONDITION_KINDS:
        raise RuleTemplateError(
            f"Unknown condition {condition.kind!r}; expected one of "
            f"{', '.join(CONDITION_KINDS)}."
        )
    if condition.field and condition.field not in EDITABLE_FIELDS:
        raise RuleTemplateError(
            f"Condition field {condition.field!r} is not editable; expected one "
            f"of {', '.join(EDITABLE_FIELDS)}."
        )
    if condition.kind in _VALUED_CONDITIONS and not condition.value:
        label = CONDITION_LABELS.get(condition.kind, condition.kind)
        raise RuleTemplateError(
            f"Condition {label!r} needs a comparison value (field: {rule_field})."
        )
    if condition.kind == "field_regex":
        try:
            re.compile(condition.value)
        except re.error as exc:
            raise RuleTemplateError(
                f"Invalid regular expression {condition.value!r}: {exc}"
            ) from exc


def validate_rule(rule: FieldRule) -> None:
    """Check one rule, raising :class:`RuleTemplateError` if it is unusable."""
    if rule.operation not in RULE_OPERATIONS:
        raise RuleTemplateError(
            f"Unknown rule operation {rule.operation!r}; expected one of "
            f"{', '.join(RULE_OPERATIONS)}."
        )
    if rule.field not in EDITABLE_FIELDS:
        raise RuleTemplateError(
            f"Rule field {rule.field!r} is not editable; expected one of "
            f"{', '.join(EDITABLE_FIELDS)}."
        )
    if rule.operation in ("set", "prefix", "suffix") and not rule.value:
        raise RuleTemplateError(
            f"Operation {rule.operation!r} on {rule.field!r} needs a value."
        )
    if rule.operation == "replace" and not rule.find:
        raise RuleTemplateError(
            f"Operation 'replace' on {rule.field!r} needs search text to find."
        )
    if rule.operation == "case" and rule.value not in CASE_MODES:
        raise RuleTemplateError(
            f"Case mode {rule.value!r} is not supported; expected one of "
            f"{', '.join(CASE_MODES)}."
        )
    validate_condition(rule.condition, rule.field)


def make_rule(raw: Mapping[str, object]) -> FieldRule:
    """Build and validate one :class:`FieldRule` from a mapping."""
    return FieldRule.from_dict(raw)


def parse_rule_specs(specs: Sequence[str]) -> tuple[FieldRule, ...]:
    """Parse CLI ``--rule`` JSON objects into validated field rules.

    Args:
        specs: One JSON object per rule, for example
            ``{"operation": "set", "field": "genre", "value": "Rock"}``.

    Returns:
        The validated rules in input order.

    Raises:
        RuleTemplateError: If a spec is blank, is not valid JSON or fails
            validation.
    """
    rules: list[FieldRule] = []
    for position, spec in enumerate(specs, start=1):
        text = spec.strip()
        if not text:
            raise RuleTemplateError(f"Rule {position} is empty.")
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RuleTemplateError(
                f"Rule {position} is not valid JSON: {exc.msg}"
            ) from exc
        if not isinstance(raw, Mapping):
            raise RuleTemplateError(f"Rule {position} must be a JSON object.")
        rules.append(FieldRule.from_dict(raw))
    return tuple(rules)


def evaluate_condition(
    condition: RuleCondition,
    rule_field: str,
    values: Mapping[str, str | None],
    filename: str,
) -> bool:
    """Return whether *condition* matches the current values and filename."""
    if condition.kind == "always":
        return True
    target_field = condition.field or rule_field
    current = values.get(target_field)
    if condition.kind == "field_is_empty":
        return current is None or not current.strip()
    if condition.kind == "field_is_not_empty":
        return current is not None and bool(current.strip())
    if condition.kind == "field_equals":
        return (current or "") == condition.value
    if condition.kind == "field_contains":
        return condition.value in (current or "")
    if condition.kind == "field_regex":
        return re.search(condition.value, current or "") is not None
    if condition.kind == "filename_matches":
        return fnmatch.fnmatch(filename.lower(), condition.value.lower())
    return False


def apply_operation(rule: FieldRule, current: str | None) -> str | None:
    """Return the value *rule* produces from *current*."""
    if rule.operation == "set":
        return rule.value
    if rule.operation == "replace":
        if current is None:
            return None
        return current.replace(rule.find, rule.value)
    if rule.operation == "prefix":
        return rule.value + (current or "")
    if rule.operation == "suffix":
        return (current or "") + rule.value
    if rule.operation == "case":
        if not current:
            return current
        if rule.value == "upper":
            return current.upper()
        if rule.value == "lower":
            return current.lower()
        return string.capwords(current)
    if rule.operation == "slash_rule":
        return split_slash_genre(current) if current is not None else None
    raise RuleTemplateError(f"Unknown rule operation {rule.operation!r}")


def plan_rules(
    rules: Sequence[FieldRule],
    stored: Mapping[str, str | None],
    filename: str,
    *,
    file_path: Path | None = None,
) -> list[RuleOutcome]:
    """Evaluate *rules* in order against a working copy of *stored* values.

    Args:
        rules: Rules in template order.
        stored: Current editable tag values for the file.
        filename: The file's name (with extension), used by the filename
            condition.
        file_path: Optional path reported in outcome records.

    Returns:
        One :class:`RuleOutcome` per rule, in order.  Rules whose condition
        does not match have ``fired=False`` and leave the working copy alone.
    """
    path = file_path or Path(filename)
    working: dict[str, str | None] = dict(stored)
    outcomes: list[RuleOutcome] = []
    for index, rule in enumerate(rules, start=1):
        before = working.get(rule.field)
        fired = evaluate_condition(rule.condition, rule.field, working, filename)
        if not fired:
            outcomes.append(
                RuleOutcome(
                    file_path=path,
                    field=rule.field,
                    rule_index=index,
                    rule_text=rule.describe(),
                    before=before,
                    after=before,
                    fired=False,
                    changed=False,
                )
            )
            continue
        after = apply_operation(rule, before)
        changed = after != before
        working[rule.field] = after
        outcomes.append(
            RuleOutcome(
                file_path=path,
                field=rule.field,
                rule_index=index,
                rule_text=rule.describe(),
                before=before,
                after=after,
                fired=True,
                changed=changed,
            )
        )
    return outcomes


def apply_rules(
    file_path: Path,
    rules: Sequence[FieldRule],
    *,
    dry_run: bool = False,
) -> list[RuleOutcome]:
    """Run a rule template on one file, writing only when *dry_run* is False.

    Args:
        file_path: Audio file to read and (unless dry) write.
        rules: Rules in template order.
        dry_run: Compute outcomes without writing any tag.

    Returns:
        One :class:`RuleOutcome` per rule, in order.
    """
    stored = read_editable_tags(str(file_path))
    outcomes = plan_rules(rules, stored, file_path.name, file_path=file_path)
    if dry_run:
        return outcomes
    for outcome in outcomes:
        if outcome.fired and outcome.changed:
            write_editable_tag(str(file_path), outcome.field, outcome.after)
            logger.info(
                "Rule %d on %s set %s: %r -> %r",
                outcome.rule_index,
                file_path.name,
                outcome.field,
                outcome.before,
                outcome.after,
            )
    return outcomes


def format_preview_row(outcome: RuleOutcome) -> str:
    """Return one preview-table row: file, field, before, after, rule."""
    before = "(empty)" if outcome.before is None else repr(outcome.before)
    after = "(empty)" if outcome.after is None else repr(outcome.after)
    state = "" if outcome.changed else " [unchanged]"
    return (
        f"{outcome.file_path.name} | {outcome.field} | {before} -> {after} | "
        f"rule {outcome.rule_index}: {outcome.rule_text}{state}"
    )


__all__ = [
    "CASE_LABELS",
    "CASE_MODES",
    "CONDITION_KINDS",
    "CONDITION_LABELS",
    "OPERATION_LABELS",
    "RULE_OPERATIONS",
    "FieldRule",
    "RuleCondition",
    "RuleOutcome",
    "RuleTemplate",
    "RuleTemplateError",
    "apply_operation",
    "apply_rules",
    "evaluate_condition",
    "format_preview_row",
    "make_rule",
    "parse_rule_specs",
    "plan_rules",
    "validate_condition",
    "validate_rule",
]
