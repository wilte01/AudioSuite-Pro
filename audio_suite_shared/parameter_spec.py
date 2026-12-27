"""parameter_spec.py — the one description of a tool parameter for both surfaces.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md P0-2).
Each parameter is described once as a frozen :class:`ParameterSpec` so the
standalone window and the Master Driver card can render the same label, choice
order, bounds, step, default and saved key.  The module holds data and pure
lookup helpers only; it builds no widgets and reads no files.

Changed in 4.1.0: adds the ``choice_slider`` control kind: a fixed choice list
shown as a slider that snaps to its stops while storing each choice's id
(W2-4).
"""

from __future__ import annotations

from dataclasses import dataclass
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
