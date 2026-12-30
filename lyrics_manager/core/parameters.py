"""core/parameters.py — Lyrics Manager's one parameter definition.

Changed in 4.1.0: new module (PLAN_2026-12-26_parameter_consistency.md W3-8).
The standalone Setup tab and the Master Driver card build the scan scope,
lyric source, request timeout, skip-existing rule, unsynced fallback,
parallel switch and worker count from these definitions, so their labels,
order, controls, bounds, defaults and saved keys cannot drift apart.  The
window, the card and the command line share one saved value for each setting.
"""

from __future__ import annotations

from dataclasses import replace

from audio_suite_shared.constants import (
    DEFAULT_RECURSIVE_SCAN,
    MAX_WORKERS_CEILING,
    default_max_workers,
)
from audio_suite_shared.parameter_spec import (
    Choice,
    ParameterSpec,
    canonical_slider_text,
)

from .providers import get_provider_names

#: Shared config keys holding the seven settings.
PROVIDER_KEY = "lyrics_provider"
REQUEST_TIMEOUT_KEY = "lyrics_request_timeout"
SKIP_EXISTING_KEY = "lyrics_skip_existing"
PLAIN_FALLBACK_KEY = "lyrics_plain_fallback"
RECURSIVE_KEY = "lyrics_recursive"
PARALLEL_KEY = "lyrics_parallel_mode"
WORKERS_KEY = "lyrics_max_workers"

#: The canonical timeout bounds and step both surfaces show.
TIMEOUT_FLOOR = 1
TIMEOUT_CEILING = 60
TIMEOUT_STEP = 1

#: The canonical worker bounds and step both surfaces show.
WORKERS_FLOOR = 1
WORKERS_STEP = 1

RECURSIVE = ParameterSpec(
    key="recursive",
    label="Include subfolders",
    kind="switch",
    default=DEFAULT_RECURSIVE_SCAN,
    saved_key=RECURSIVE_KEY,
)


def provider_choices(extra: str = "") -> tuple[Choice, ...]:
    """Return the registered lyric providers as choice entries.

    Args:
        extra: Optional saved provider name to keep visible even when no
            provider with that name is currently registered.

    Returns:
        The registry names in sorted order as label/id pairs, plus *extra*
        at the end when it is non-empty and not already registered.
    """
    names = list(get_provider_names())
    if extra and extra not in names:
        names.append(extra)
    return tuple(Choice(name, name) for name in names)


PROVIDER = ParameterSpec(
    key="provider",
    label="Lyric Source:",
    kind="choice",
    default="lrclib",
    choices=provider_choices(),
    saved_key=PROVIDER_KEY,
)

TIMEOUT = ParameterSpec(
    key="request_timeout",
    label="Request Timeout (s):",
    kind="slider",
    default=10.0,
    minimum=TIMEOUT_FLOOR,
    maximum=TIMEOUT_CEILING,
    step=TIMEOUT_STEP,
    saved_key=REQUEST_TIMEOUT_KEY,
)

SKIP_EXISTING = ParameterSpec(
    key="skip_existing",
    label="Skip files that already have lyrics",
    kind="switch",
    default=True,
    saved_key=SKIP_EXISTING_KEY,
)

PLAIN_FALLBACK = ParameterSpec(
    key="plain_fallback",
    label="Store unsynced lyrics when no synced lyrics are available",
    kind="switch",
    default=True,
    saved_key=PLAIN_FALLBACK_KEY,
)

PARALLEL = ParameterSpec(
    key="parallel_mode",
    label="Parallel Processing",
    kind="switch",
    default=False,
    saved_key=PARALLEL_KEY,
)

WORKERS = ParameterSpec(
    key="max_workers",
    label="Workers:",
    kind="slider",
    default=default_max_workers(),
    minimum=WORKERS_FLOOR,
    maximum=MAX_WORKERS_CEILING,
    step=WORKERS_STEP,
    saved_key=WORKERS_KEY,
)

#: The seven parameters in the order both surfaces show them.
PARAMETERS: tuple[ParameterSpec, ...] = (
    RECURSIVE,
    PROVIDER,
    TIMEOUT,
    SKIP_EXISTING,
    PLAIN_FALLBACK,
    PARALLEL,
    WORKERS,
)

#: Parameter key -> Master Driver card state variable name.
STATE_VARIABLES: dict[str, str] = {
    "recursive": "lyrics_recursive",
    "provider": "lyrics_provider",
    "request_timeout": "lyrics_request_timeout",
    "skip_existing": "lyrics_skip_existing",
    "plain_fallback": "lyrics_plain_fallback",
    "parallel_mode": "lyrics_parallel",
    "max_workers": "lyrics_workers",
}

#: Parameter key -> standalone window attribute holding its Tk variable.
WINDOW_VARIABLES: dict[str, str] = {
    "recursive": "recursive",
    "provider": "provider",
    "request_timeout": "request_timeout",
    "skip_existing": "skip_existing",
    "plain_fallback": "plain_fallback",
    "parallel_mode": "parallel_mode",
    "max_workers": "max_workers",
}

#: Card state variables saved in the shared tool store, not card_settings.
EXTERNAL_CARD_SETTINGS: tuple[str, ...] = tuple(
    STATE_VARIABLES[spec.key] for spec in PARAMETERS
)

#: Card state variable -> shared config key for legacy nested card copies.
CARD_SETTING_ALIASES: dict[str, str] = {
    STATE_VARIABLES[spec.key]: spec.saved_key for spec in PARAMETERS
}


def provider_spec(current: str = "") -> ParameterSpec:
    """Return the provider spec with choices read from the live registry.

    Args:
        current: Saved provider name to keep visible in the list when it is
            not currently registered, so the control never shows a different
            provider than the stored value.

    Returns:
        The shared ``PROVIDER`` spec unchanged when the registry matches its
        choices, otherwise a replacement with the current registry choices.
    """
    extra = current.strip() if isinstance(current, str) else ""
    choices = provider_choices(extra)
    if choices == PROVIDER.choices:
        return PROVIDER
    return replace(PROVIDER, choices=choices)


def normalize_provider(value: object) -> str:
    """Return a saved lyric-source name as trimmed non-empty text.

    Args:
        value: Saved lyric-source name in any spelling.

    Returns:
        The trimmed name, or the default ``"lrclib"`` when *value* is not a
        non-empty string.
    """
    if isinstance(value, str):
        text = value.strip()
        if text:
            return text
    return str(PROVIDER.default)


def normalize_timeout(value: object) -> str:
    """Return a saved request timeout as canonical seconds text.

    Args:
        value: Saved or entered timeout in any numeric spelling.

    Returns:
        Canonical text on the 1-second step from 1 to 60, or the default
        ``"10"`` when *value* is unusable.
    """
    return canonical_slider_text(TIMEOUT, value)


def normalize_workers(value: object) -> str:
    """Return a saved worker count as canonical text inside its bounds.

    Args:
        value: Saved or entered worker count in any numeric spelling.

    Returns:
        Canonical whole-worker text from 1 to 8, or the default when *value*
        is unusable.
    """
    return canonical_slider_text(WORKERS, value)
