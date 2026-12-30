"""parameter_spec.py — the one description of a tool parameter for both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md P0-2).
Each parameter is described once as a frozen :class:`ParameterSpec` so the
standalone window and the Master Driver card can render the same label, choice
order, bounds, step, default and saved key.  The module holds data and pure
lookup helpers only; it builds no widgets and reads no files.

Changed in 4.1.0: adds the ``choice_slider`` control kind: a fixed choice list
shown as a slider that snaps to its stops while storing each choice's id
(W2-4).

Changed in 4.1.0: adds the shared slider value checks and canonical text helper
used by saved preferences, command-line arguments and launcher values, plus the
slider normalizer factory shared by the Phase 4 tools.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from typing import Any

#: Control kinds a specification may describe.
CONTROL_KINDS: frozenset[str] = frozenset(
    {
        "switch",
        "choice",
        "choice_slider",
        "slider",
        "number",
        "text",
        "folder",
        "multiline",
        "ordered_list",
    }
)


@dataclass(frozen=True)
class Choice:
    """One displayed choice and the stored id behind it.

    Attributes:
        label: The exact text the user sees in the control.
        stored: The stable id saved, validated and passed to the tool.
    """

    label: str
    stored: str

    def __post_init__(self) -> None:
        """Refuse an empty label or stored id.

        Raises:
            ValueError: When the label or the stored id is blank.
        """
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("Choice.label must not be empty.")
        if not isinstance(self.stored, str) or not self.stored.strip():
            raise ValueError("Choice.stored must not be empty.")


@dataclass(frozen=True)
class ParameterSpec:
    """One tool parameter shared by the standalone window and its card.

    Attributes:
        key: Stable name of the parameter within its tool.
        label: Exact display label, including any trailing colon.
        kind: One of :data:`CONTROL_KINDS`.
        default: Stored default value.
        choices: Display choices in display order, for a ``choice`` control.
        minimum: Lowest accepted value, for a ``slider`` control.
        maximum: Highest accepted value, for a ``slider`` control.
        step: Step between accepted values, for a ``slider`` control.
        required_hint: Sentence shown while a required field is empty.
        visible_when: Key of the parameter this one depends on, or ``""``.
        saved_key: Shared config key, or ``""`` when the value is not saved.
    """

    key: str
    label: str
    kind: str
    default: Any
    choices: tuple[Choice, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    required_hint: str = ""
    visible_when: str = ""
    saved_key: str = ""

    def __post_init__(self) -> None:
        """Validate the description so a broken spec fails at import.

        Raises:
            ValueError: When a field cannot describe its control.
        """
        if not isinstance(self.key, str) or not self.key.strip():
            raise ValueError("ParameterSpec.key must not be empty.")
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("ParameterSpec.label must not be empty.")
        if self.kind not in CONTROL_KINDS:
            raise ValueError(
                f"ParameterSpec.kind {self.kind!r} is not one of "
                f"{sorted(CONTROL_KINDS)}."
            )
        if self.kind in {"choice", "choice_slider"} and not self.choices:
            raise ValueError(
                f"ParameterSpec {self.key!r} is a choice and needs choices."
            )
        labels = [choice.label for choice in self.choices]
        stored = [choice.stored for choice in self.choices]
        if len(set(labels)) != len(labels):
            raise ValueError(f"ParameterSpec {self.key!r} has duplicate choice labels.")
        if len(set(stored)) != len(stored):
            raise ValueError(
                f"ParameterSpec {self.key!r} has duplicate choice stored ids."
            )
        if self.kind in {"choice", "choice_slider"} and self.default not in stored:
            raise ValueError(
                f"ParameterSpec {self.key!r} default {self.default!r} is not "
                "one of its stored choices."
            )
        if self.kind == "slider":
            if self.minimum is None or self.maximum is None:
                raise ValueError(
                    f"ParameterSpec {self.key!r} is a slider and needs bounds."
                )
            if self.minimum > self.maximum:
                raise ValueError(
                    f"ParameterSpec {self.key!r} has bounds in the wrong "
                    "order (minimum above maximum)."
                )
            if self.step is not None and self.step <= 0:
                raise ValueError(
                    f"ParameterSpec {self.key!r} must have a positive step."
                )
            try:
                default_number = float(self.default)
            except (TypeError, ValueError):
                raise ValueError(
                    f"ParameterSpec {self.key!r} slider default must be numeric."
                ) from None
            if not math.isfinite(default_number) or not (
                self.minimum <= default_number <= self.maximum
            ):
                raise ValueError(
                    f"ParameterSpec {self.key!r} default {self.default!r} is "
                    "outside its slider bounds."
                )
            if self.step is not None:
                steps = (default_number - self.minimum) / self.step
                if not math.isclose(steps, round(steps), rel_tol=0.0, abs_tol=1e-9):
                    raise ValueError(
                        f"ParameterSpec {self.key!r} default {self.default!r} "
                        "is not on its slider step."
                    )

    def display_values(self) -> tuple[str, ...]:
        """Return the displayed choices in display order.

        Returns:
            One label per choice, in declaration order.
        """
        return tuple(choice.label for choice in self.choices)

    def stored_values(self) -> tuple[str, ...]:
        """Return the stored ids in display order.

        Returns:
            One stored id per choice, in declaration order.
        """
        return tuple(choice.stored for choice in self.choices)

    def to_stored(self, display: str) -> str | None:
        """Return the stored id for a displayed label, or None.

        Args:
            display: Text the user sees in the control.

        Returns:
            The matching stored id, or ``None`` when the text is unknown.
        """
        for choice in self.choices:
            if choice.label == display:
                return choice.stored
        return None

    def to_display(self, stored: str) -> str | None:
        """Return the displayed label for a stored id, or None.

        Args:
            stored: Stored id saved by the tool.

        Returns:
            The matching display label, or ``None`` when the id is unknown.
        """
        for choice in self.choices:
            if choice.stored == stored:
                return choice.label
        return None

    def default_display(self) -> str:
        """Return the displayed text for the declared default.

        Returns:
            The default's display label, or its text when it has no choice.
        """
        return self.to_display(str(self.default)) or str(self.default)

    def display_for_stored(self, stored: str) -> str:
        """Return the label to show for a stored id, falling back to the default.

        Args:
            stored: Stored id read from a state variable or a saved file.

        Returns:
            The matching label, or the default's label for an unknown id.
        """
        return self.to_display(stored) or self.default_display()


def canonical_slider_text(spec: ParameterSpec, value: object) -> str:
    """Return a slider value as canonical text inside its bounds and on step.

    Args:
        spec: Slider specification that supplies bounds, step and default.
        value: Raw value from a saved preference or a launcher argument.

    Returns:
        Canonical text on the slider's step, or the default text when *value*
        is not a finite number inside the slider bounds.

    Raises:
        ValueError: When *spec* is not a slider specification.
    """
    if spec.kind != "slider":
        raise ValueError(f"ParameterSpec {spec.key!r} is not a slider.")
    default_text = f"{spec.default:g}"
    if isinstance(value, bool) or value is None:
        return default_text
    text = str(value).strip()
    if not text:
        return default_text
    try:
        number = Decimal(text)
    except InvalidOperation:
        return default_text
    if not number.is_finite():
        return default_text
    minimum = Decimal(str(spec.minimum if spec.minimum is not None else 0))
    maximum = Decimal(str(spec.maximum if spec.maximum is not None else 0))
    if not minimum <= number <= maximum:
        return default_text
    step = Decimal(str(spec.step)) if spec.step else Decimal(0)
    if step > 0:
        stops = ((number - minimum) / step).to_integral_value(rounding=ROUND_HALF_EVEN)
        number = min(maximum, max(minimum, minimum + stops * step))
    return format(number.normalize(), "f")


def slider_normalizer(spec: ParameterSpec) -> Callable[[object], str]:
    """Return a normalizer that keeps *spec*'s value on canonical text.

    Args:
        spec: Slider specification that supplies bounds, step and default.

    Returns:
        A callable that maps a raw value to :func:`canonical_slider_text`.
    """

    def _normalize(value: object) -> str:
        return canonical_slider_text(spec, value)

    return _normalize


def slider_value_error(spec: ParameterSpec, value: object) -> str:
    """Return a user-facing error for a slider value, or an empty string.

    Args:
        spec: Slider specification that supplies bounds and step.
        value: Numeric value parsed from a command-line argument.

    Returns:
        A sentence naming the failed rule, or ``""`` when the value is valid.

    Raises:
        ValueError: When *spec* is not a slider specification.
    """
    if spec.kind != "slider":
        raise ValueError(f"ParameterSpec {spec.key!r} is not a slider.")
    label = spec.label.rstrip(":").strip()
    if isinstance(value, bool) or value is None:
        return f"{label} must be a number."
    try:
        number = Decimal(str(value).strip())
    except InvalidOperation:
        return f"{label} must be a number."
    if not number.is_finite():
        return f"{label} must be a number."
    minimum = Decimal(str(spec.minimum if spec.minimum is not None else 0))
    maximum = Decimal(str(spec.maximum if spec.maximum is not None else 0))
    if not minimum <= number <= maximum:
        return f"{label} must be between {minimum:g} and {maximum:g}."
    if spec.step:
        step = Decimal(str(spec.step))
        steps = (number - minimum) / step
        if steps != steps.to_integral_value():
            return f"{label} must be in steps of {step:g}."
    return ""
