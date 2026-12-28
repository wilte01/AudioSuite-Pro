# Changed in 4.1.0: the shared saved values for width, source and invert (CT-5).
# Changed in 3.2.0: the saved sub-folder scope (REC-2).
"""config.py — Channel Tools' saved preferences.

The operation, scope, width, dual-mono source and invert target the last run
used are saved in the shared ``audio_suite_config.json`` under the five
``channel_tools_*`` keys the parameter definitions name.  The window, the
Master Driver card and ``audiosuite channels`` all read them here, so a surface
opens on the value the other surface saved.

Changed in 3.1.0: new file. The last-applied operation resolves here for the window and
``audiosuite channels``, so ``channel_tools_operation`` has one reader and a stored
value this build no longer knows is ignored.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

from audio_suite_shared import channel_ops, suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

from ..core import parameters

#: Shared-config keys holding the operation id, scope and three parameters.
_OPERATION_KEY = parameters.OPERATION.saved_key
RECURSIVE_KEY = parameters.SCOPE.saved_key
WIDTH_KEY = parameters.WIDTH.saved_key
SOURCE_CHANNEL_KEY = parameters.SOURCE_CHANNEL.saved_key
INVERT_KEY = parameters.INVERT_TARGET.saved_key

#: Default width text, so a fresh profile shows ``100`` like the slider does.
_DEFAULT_WIDTH_TEXT = f"{channel_ops.DEFAULT_WIDTH_PERCENT:g}"


def load_operation() -> str:
    """Return the operation the last run used, or the tool's default.

    Returns:
        An id from ``channel_ops.OPERATIONS``.  A stored value this build no
        longer knows is ignored rather than handed to the processor, which
        would refuse every file.
    """
    stored = suite_config.load_shared_preference(
        _OPERATION_KEY, channel_ops.DEFAULT_OPERATION
    )
    if isinstance(stored, str) and stored in channel_ops.OPERATIONS:
        return stored
    return channel_ops.DEFAULT_OPERATION


def save_operation(operation: str) -> None:
    """Persist the operation a run applied.

    Args:
        operation: The id the run used, one of ``channel_ops.OPERATIONS``.
    """
    suite_config.save_value(_OPERATION_KEY, operation)


def load_recursive() -> bool:
    """Return the sub-folder scope the last run used.

    Returns:
        True when the saved run read sub-folders, the shared default when
        nothing is saved.
    """
    stored = suite_config.load_shared_preference(RECURSIVE_KEY, DEFAULT_RECURSIVE_SCAN)
    if isinstance(stored, bool):
        return stored
    return bool(DEFAULT_RECURSIVE_SCAN)


def save_recursive(recursive: bool) -> None:
    """Persist the sub-folder scope a run used.

    Args:
        recursive: Whether the run read sub-folders.
    """
    suite_config.save_value(RECURSIVE_KEY, bool(recursive))


def normalize_width(value: object) -> str:
    """Return a width percentage as canonical text on its 5 percent step."""
    if isinstance(value, bool) or value is None:
        return _DEFAULT_WIDTH_TEXT
    text = str(value).strip()
    if not text:
        return _DEFAULT_WIDTH_TEXT
    try:
        number = Decimal(text)
    except InvalidOperation:
        return _DEFAULT_WIDTH_TEXT
    if not number.is_finite():
        return _DEFAULT_WIDTH_TEXT
    minimum = Decimal(str(channel_ops.MIN_WIDTH_PERCENT))
    maximum = Decimal(str(channel_ops.MAX_WIDTH_PERCENT))
    if not minimum <= number <= maximum:
        return _DEFAULT_WIDTH_TEXT
    step = Decimal(str(parameters.WIDTH.step or 1))
    stops = ((number - minimum) / step).to_integral_value(rounding=ROUND_HALF_EVEN)
    number = min(maximum, max(minimum, minimum + stops * step))
    return format(number.normalize(), "f")


def load_width() -> str:
    """Return the saved width as canonical text, or the default width text.

    Returns:
        A numeric percentage inside ``MIN_WIDTH_PERCENT``..``MAX_WIDTH_PERCENT``
        as text, or ``"100"`` when the stored value is missing or unusable.
    """
    stored = suite_config.load_shared_preference(WIDTH_KEY, _DEFAULT_WIDTH_TEXT)
    return normalize_width(stored)


def save_width(width: str | float) -> None:
    """Persist the stereo width as canonical text.

    Args:
        width: The width percentage the surface shows, as text or a number.
    """
    suite_config.save_value(WIDTH_KEY, normalize_width(width))


def load_source_channel() -> str:
    """Return the saved dual-mono source id, or the default ``left``.

    Returns:
        One of ``channel_ops.CHANNEL_SIDES``.
    """
    stored = suite_config.load_shared_preference(
        SOURCE_CHANNEL_KEY, parameters.SOURCE_CHANNEL.default
    )
    if isinstance(stored, str) and stored in channel_ops.CHANNEL_SIDES:
        return stored
    return str(parameters.SOURCE_CHANNEL.default)


def save_source_channel(source_channel: str) -> None:
    """Persist the dual-mono source channel id.

    Args:
        source_channel: ``left`` or ``right``.
    """
    suite_config.save_value(SOURCE_CHANNEL_KEY, str(source_channel))


def load_invert_target() -> str:
    """Return the saved phase-invert target id, or the default ``both``.

    Returns:
        One of ``channel_ops.INVERT_TARGETS``.
    """
    stored = suite_config.load_shared_preference(
        INVERT_KEY, parameters.INVERT_TARGET.default
    )
    if isinstance(stored, str) and stored in channel_ops.INVERT_TARGETS:
        return stored
    return str(parameters.INVERT_TARGET.default)


def save_invert_target(invert_target: str) -> None:
    """Persist the phase-invert target id.

    Args:
        invert_target: ``both``, ``left`` or ``right``.
    """
    suite_config.save_value(INVERT_KEY, str(invert_target))
