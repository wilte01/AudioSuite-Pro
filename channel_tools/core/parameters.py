"""core/parameters.py — Channel Tools' one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md CT-2).
The standalone window and the Master Driver card both build their rows from
these specifications, so the label, order, displayed choices, bounds, step and
saved key cannot drift apart.  Every value read here comes from
``audio_suite_shared.channel_ops``; this module keeps no copy of the operation
list.
"""

from __future__ import annotations

from audio_suite_shared import channel_ops
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.parameter_spec import Choice, ParameterSpec

#: Message shown when the width text cannot be read as a number.
WIDTH_NUMBER_MESSAGE = "The width must be a number."

SCOPE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key="channel_tools_recursive",
)

OPERATION = ParameterSpec(
    key="operation",
    label="Operation:",
    kind="choice",
    default=channel_ops.DEFAULT_OPERATION,
    choices=tuple(
        Choice(label=spec.label, stored=spec.id)
        for spec in channel_ops.OPERATIONS.values()
    ),
    saved_key="channel_tools_operation",
)

WIDTH = ParameterSpec(
    key="width",
    label="Width (percent):",
    kind="slider",
    default=channel_ops.DEFAULT_WIDTH_PERCENT,
    minimum=channel_ops.MIN_WIDTH_PERCENT,
    maximum=channel_ops.MAX_WIDTH_PERCENT,
    step=channel_ops.WIDTH_STEP_PERCENT,
    saved_key="channel_tools_width",
)

SOURCE_CHANNEL = ParameterSpec(
    key="source_channel",
    label="Dual-mono source:",
    kind="choice",
    default="left",
    choices=(
        Choice(label="Left", stored="left"),
        Choice(label="Right", stored="right"),
    ),
    visible_when="operation",
    saved_key="channel_tools_source_channel",
)

INVERT_TARGET = ParameterSpec(
    key="invert_target",
    label="Invert target:",
    kind="choice",
    default="both",
    choices=(
        Choice(label="Both sides", stored="both"),
        Choice(label="Left only", stored="left"),
        Choice(label="Right only", stored="right"),
    ),
    visible_when="operation",
    saved_key="channel_tools_invert",
)

#: The five parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    SCOPE,
    OPERATION,
    WIDTH,
    SOURCE_CHANNEL,
    INVERT_TARGET,
)

#: Display label -> stored id maps, derived from the one definitions above.
OPERATION_LABELS: dict[str, str] = {
    choice.label: choice.stored for choice in OPERATION.choices
}
CHANNEL_LABELS: dict[str, str] = {
    choice.label: choice.stored for choice in SOURCE_CHANNEL.choices
}
INVERT_LABELS: dict[str, str] = {
    choice.label: choice.stored for choice in INVERT_TARGET.choices
}

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "channel_tools_recursive",
    "operation": "channel_tools_operation",
    "width": "channel_tools_width",
    "source_channel": "channel_tools_source_channel",
    "invert_target": "channel_tools_invert",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)


def operation_label(operation: str) -> str:
    """Return the displayed rule label for a stored operation id.

    Args:
        operation: A stored operation id.

    Returns:
        The rule label, or the default rule's label for an unknown id.
    """
    return OPERATION.display_for_stored(operation)


def source_channel_label(source_channel: str) -> str:
    """Return the displayed label for a stored dual-mono source id.

    Args:
        source_channel: ``left`` or ``right``.

    Returns:
        ``Left``, ``Right``, or the default label for an unknown id.
    """
    return SOURCE_CHANNEL.display_for_stored(source_channel)


def invert_target_label(invert_target: str) -> str:
    """Return the displayed label for a stored invert target id.

    Args:
        invert_target: ``both``, ``left`` or ``right``.

    Returns:
        The friendly target label, or the default label for an unknown id.
    """
    return INVERT_TARGET.display_for_stored(invert_target)
