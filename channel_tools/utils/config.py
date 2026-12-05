# Changed in 3.2.0: the saved sub-folder scope (REC-2).
"""config.py — Channel Tools' saved preferences.

The operation the last run used is the one preference this tool keeps, and it
lives in the shared ``audio_suite_config.json`` under ``channel_tools_operation``.
Both the window and ``audiosuite channels`` read it here, so a headless run
applies the rule the user last chose instead of the documented fallback.

Changed in 3.1.0: new file. The last-applied operation resolves here for the window and
``audiosuite channels``, so ``channel_tools_operation`` has one reader and a stored
value this build no longer knows is ignored.
"""

from __future__ import annotations

from audio_suite_shared import channel_ops, suite_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

#: Shared-config key holding the operation id the last run used.
_OPERATION_KEY = "channel_tools_operation"

#: Shared-config key holding the run's sub-folder scope.
RECURSIVE_KEY = "channel_tools_recursive"


def load_operation() -> str:
    """Return the operation the last run used, or the tool's default.

    Returns:
        An id from ``channel_ops.OPERATIONS``.  A stored value this build no
        longer knows is ignored rather than handed to the processor, which
        would refuse every file.
    """
    stored = suite_config.load_value(_OPERATION_KEY, channel_ops.DEFAULT_OPERATION)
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
    return bool(suite_config.load_value(RECURSIVE_KEY, DEFAULT_RECURSIVE_SCAN))


def save_recursive(recursive: bool) -> None:
    """Persist the sub-folder scope a run used.

    Args:
        recursive: Whether the run read sub-folders.
    """
    suite_config.save_value(RECURSIVE_KEY, bool(recursive))
