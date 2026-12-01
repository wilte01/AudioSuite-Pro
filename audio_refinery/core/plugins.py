"""core/plugins.py — the Refinery's plugin stage (F-M1 order #3).

The plugin host (``audio_suite_shared.plugin_host``) knows how to scan, validate,
save and render a chain; this module is what turns that into a Refinery stage:

* :func:`render_chain` renders one decoded file through the run's chain in the
  render worker, so a plugin that crashes costs this file and not the batch;
* :class:`PluginRunState` remembers which plugins failed during the run, so the
  remaining files skip them instead of failing one by one, and the run's
  outcome carries one caveat naming them (:meth:`PluginRunState.caveat`);
* :func:`chain_for_run` is the one resolver behind ``--plugin``,
  ``--plugin-state`` and ``--no-plugins``, so the command line and the Driver
  describe the same chain;
* :func:`save_chain_preset` / :func:`load_chain_preset` keep the chain the GUI
  built in a file the Driver hands to the child process, because a chain's
  saved state and parameter overrides cannot be spelled as flags.

Every plugin named in a message or a caveat is the plugin's display name, never
its bundle path (§2.3: no plugin path leaks into a log line or report).

Changed in 3.0.0: new module — the Refinery's plugin stage and its per-run
stability record (F-M1 order-of-work #3).
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from pydub import AudioSegment

from audio_suite_shared.audio_conversion import numpy_to_segment, segment_to_numpy
from audio_suite_shared.plugin_host.chain import (
    ChainPresetError,
    PluginChain,
    PluginSlot,
)
from audio_suite_shared.plugin_host.runner import (
    DEFAULT_TIMEOUT_SECONDS,
    RenderOutcome,
    render_file,
)
from audio_suite_shared.plugin_host.scan import AU_SUFFIX, VST3_SUFFIX

logger = logging.getLogger(__name__)

#: The stage name every report line uses.
PLUGIN_STAGE = "Plugins"

#: The live chain preset the Driver writes before launching the child.  It lives
#: under ``~/.audiosuite`` beside the live settings file, never in the checkout.
CHAIN_PRESET_FILENAME = "refinery_chain.json"

#: The renderer seam: the shipped default runs the worker; a test passes a fake
#: one, the same way the plugin host's runner documents its ``worker=`` seam.
Renderer = Callable[..., RenderOutcome]


class PluginChainError(ValueError):
    """A chain the command line or the panel described could not be built."""


class PluginStageFailure(RuntimeError):
    """One file's plugin render failed; the run may continue with the plugin skipped.

    Attributes
    ----------
    plugin : str
        The failing plugin's display name, never its path.
    reason : str
        One clause naming the failure, with no filesystem path in it.
    """

    def __init__(self, plugin: str, reason: str) -> None:
        """Build the failure from the plugin it belongs to.

        Parameters
        ----------
        plugin : str
            The plugin's display name.
        reason : str
            One path-free clause naming the failure.
        """
        detail = reason.strip() or "it failed"
        # The parent runner's reason is already a full clause naming the plugin;
        # prefixing it again would read "plugin 'X' failed: plugin 'X' failed".
        message = (
            detail
            if detail.startswith(f"plugin {plugin!r}")
            else f"plugin {plugin!r} failed: {detail}"
        )
        super().__init__(message)
        self.plugin = plugin
        self.reason = reason


@dataclass
class PluginRunState:
    """What one batch run learned about the plugins in its chain.

    A plugin that fails or times out is recorded once, and every later file
    renders with that slot bypassed.  The record is thread-safe because the
    batch's files run in several worker threads at once.

    Attributes
    ----------
    failed : dict[str, str]
        Plugin display name -> the path-free reason it was recorded.
    chain_failure : str
        Why the whole chain was recorded as unsafe, or ``""``.  A worker that
        times out or dies without a status line names no plugin (F-M1 §2.1), so
        there is nothing finer to skip: every active slot is skipped for the
        remaining files.
    """

    failed: dict[str, str] = field(default_factory=dict)
    chain_failure: str = ""
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def note_failure(self, plugin: str, reason: str) -> None:
        """Record a plugin that failed, keeping the first reason.

        Parameters
        ----------
        plugin : str
            The plugin's display name.
        reason : str
            One path-free clause naming the failure.
        """
        with self._lock:
            self.failed.setdefault(plugin, reason or "it failed")

    def note_chain_failure(self, reason: str) -> None:
        """Record that the chain itself failed without naming a plugin.

        Parameters
        ----------
        reason : str
            One path-free clause: the worker timed out, or it died before it
            could report which plugin it was running.
        """
        with self._lock:
            if not self.chain_failure:
                self.chain_failure = reason or "it failed"

    def bypass(self, chain: PluginChain) -> tuple[PluginChain, tuple[str, ...]]:
        """Return *chain* with every recorded plugin's slot bypassed.

        Parameters
        ----------
        chain : PluginChain
            The chain a file would render through.

        Returns
        -------
        tuple[PluginChain, tuple[str, ...]]
            The effective chain, and the names of the slots this call bypassed
            that were not already bypassed in *chain*.
        """
        with self._lock:
            failed = dict(self.failed)
            chain_failed = bool(self.chain_failure)
        if not failed and not chain_failed:
            return chain, ()
        skipped: list[str] = []
        slots: list[PluginSlot] = []
        for slot in chain.slots:
            if not slot.bypass and (chain_failed or slot.plugin_name in failed):
                slots.append(replace(slot, bypass=True))
                skipped.append(slot.plugin_name)
            else:
                slots.append(slot)
        return PluginChain(tuple(slots)), tuple(skipped)

    def caveat(self) -> str:
        """Return the run's one-line caveat, or ``""`` when nothing failed.

        Returns
        -------
        str
            ``"plugin 'Name' failed and was skipped for the remaining files"``,
            joined with ``"; "`` for several plugins.
        """
        with self._lock:
            names = sorted(self.failed)
            chain_failed = bool(self.chain_failure)
        phrases = [
            f"plugin {name!r} failed and was skipped for the remaining files"
            for name in names
        ]
        if chain_failed:
            phrases.append(
                "the plugin chain failed and was skipped for the remaining files"
            )
        return "; ".join(phrases)


def render_chain(
    audio: AudioSegment,
    chain: PluginChain | None,
    *,
    state: PluginRunState | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    renderer: Renderer = render_file,
) -> tuple[AudioSegment, str, bool]:
    """Render *audio* through *chain* in the render worker.

    Parameters
    ----------
    audio : AudioSegment
        The decoded file, as the in-memory pipeline holds it.
    chain : PluginChain | None
        The run's chain; ``None`` or an empty chain is a no-op.
    state : PluginRunState | None
        The run's stability record.  Its failed plugins are bypassed for this
        file, and a failure here is recorded into it.
    timeout : int
        Per-file wall clock, in seconds.
    renderer : Renderer
        The render seam; shipped callers leave it alone.

    Returns
    -------
    tuple[AudioSegment, str, bool]
        ``(audio, message, modified)``.  A fully bypassed chain returns the
        caller's own segment, so its samples are untouched by construction
        (F-M1 D-12).

    Raises
    ------
    PluginStageFailure
        The worker reported a plugin failure or did not finish.
    """
    if chain is None or not len(chain):
        return audio, "No plugins in the chain - signal unchanged", False

    effective = chain
    skipped: tuple[str, ...] = ()
    if state is not None:
        effective, skipped = state.bypass(chain)

    active = effective.active_slots()
    if not active:
        if skipped:
            names = ", ".join(skipped)
            return (
                audio,
                f"Every plugin is unstable - signal unchanged (skipped: {names})",
                False,
            )
        return audio, "All plugins bypassed - signal unchanged", False

    rendered = _render_in_worker(
        audio, effective, timeout=timeout, renderer=renderer, state=state
    )
    names = ", ".join(slot.plugin_name for slot in active)
    message = f"Rendered through {len(active)} plugin(s): {names}"
    if skipped:
        message += f" (skipped unstable: {', '.join(skipped)})"
    modified = rendered.raw_data != audio.raw_data
    if not modified:
        message += " - signal unchanged"
    return rendered, message, modified


def _render_in_worker(
    audio: AudioSegment,
    chain: PluginChain,
    *,
    timeout: int,
    renderer: Renderer,
    state: PluginRunState | None,
) -> AudioSegment:
    """Write *audio* to a float WAV, render it, and read the result back.

    Parameters
    ----------
    audio : AudioSegment
        The decoded file.
    chain : PluginChain
        The chain to render through; at least one slot is active.
    timeout : int
        Per-file wall clock, in seconds.
    renderer : Renderer
        The render seam.
    state : PluginRunState | None
        Receives a recorded failure, when one happens.

    Returns
    -------
    AudioSegment
        The rendered audio, at the source's rate, channel count and depth.

    Raises
    ------
    PluginStageFailure
        The worker reported a plugin failure or did not finish.
    """
    from pedalboard.io import AudioFile

    samples, sample_rate = segment_to_numpy(audio)
    with tempfile.TemporaryDirectory(prefix="refinery_plugins_") as folder:
        source = Path(folder) / "input.wav"
        destination = Path(folder) / "output.wav"
        # A 32-bit float WAV is the one intermediate that round-trips every
        # sample, which is what lets a bypassed chain come back bit-identical
        # across the process boundary (F-M1 D-12).
        with AudioFile(
            str(source), "w", sample_rate, samples.shape[0], bit_depth=32
        ) as sink:
            sink.write(samples)
        outcome = renderer(chain, source, destination, timeout=timeout)
        if not outcome.ok:
            reason = outcome.reason or "it failed to render"
            if not outcome.plugin:
                # A timeout or a worker that died before reporting: F-M1 §2.1
                # treats it as a crash, and there is no plugin to name, so the
                # whole chain is what the rest of the run skips.
                if state is not None:
                    state.note_chain_failure(reason)
                raise PluginStageFailure("the plugin chain", reason)
            if state is not None:
                state.note_failure(outcome.plugin, reason)
            raise PluginStageFailure(outcome.plugin, reason)
        with AudioFile(str(destination), "r") as rendered_file:
            rendered = rendered_file.read(rendered_file.frames)
            rendered_rate = int(rendered_file.samplerate)
    return numpy_to_segment(
        rendered,
        sample_rate=rendered_rate,
        sample_width=audio.sample_width,
        num_channels=audio.channels,
    )


def _bundle(path_text: str) -> Path:
    """Return *path_text* as an existing bundle path, or refuse it.

    Parameters
    ----------
    path_text : str
        The path the user typed or chose.

    Returns
    -------
    Path
        The expanded, absolute bundle path.

    Raises
    ------
    PluginChainError
        The path has no bundle suffix or does not exist.  The message names the
        file, never its folder.
    """
    path = Path(path_text).expanduser()
    lowered = path.name.lower()
    if not lowered.endswith((VST3_SUFFIX, AU_SUFFIX)):
        raise PluginChainError(
            f"{path.name or path_text!r} is not a .vst3 or .component bundle"
        )
    if not path.exists():
        raise PluginChainError(f"{path.name} does not exist")
    return path


def load_chain_preset(path: str | Path) -> PluginChain:
    """Read a chain preset :meth:`PluginChain.to_preset` wrote.

    Parameters
    ----------
    path : str | Path
        The preset file.

    Returns
    -------
    PluginChain
        The chain it describes.

    Raises
    ------
    PluginChainError
        The file cannot be read, is not JSON, or is not a valid chain preset.
        The message names the file's base name only.
    """
    preset_path = Path(path).expanduser()
    try:
        document = json.loads(preset_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise PluginChainError(
            f"the chain preset {preset_path.name} could not be read"
        ) from exc
    except json.JSONDecodeError as exc:
        raise PluginChainError(
            f"the chain preset {preset_path.name} is not JSON ({exc.msg})"
        ) from exc
    if not isinstance(document, dict):
        raise PluginChainError(f"the chain preset {preset_path.name} is not an object")
    try:
        return PluginChain.from_preset(document)
    except (ChainPresetError, ValueError, TypeError) as exc:
        raise PluginChainError(
            f"the chain preset {preset_path.name} is invalid: {exc}"
        ) from exc


def chain_for_run(
    plugin_paths: Sequence[str] = (),
    preset_path: str | Path | None = None,
    *,
    disabled: bool = False,
) -> PluginChain | None:
    """Build the chain ``--plugin``, ``--plugin-state`` and ``--no-plugins`` describe.

    Parameters
    ----------
    plugin_paths : Sequence[str]
        Bundle paths, in the order they should render.
    preset_path : str | Path | None
        A saved chain preset whose slots render first.
    disabled : bool
        ``--no-plugins``: the run has no chain at all.

    Returns
    -------
    PluginChain | None
        The chain, or ``None`` when the run asked for no plugins.

    Raises
    ------
    PluginChainError
        ``--no-plugins`` is combined with another plugin flag, or one of the
        paths is not an existing bundle.
    """
    if disabled:
        if plugin_paths or preset_path is not None:
            raise PluginChainError(
                "--no-plugins cannot be combined with --plugin or --plugin-state"
            )
        return None
    slots: list[PluginSlot] = []
    if preset_path is not None:
        slots.extend(load_chain_preset(preset_path).slots)
    for raw in plugin_paths:
        slots.append(PluginSlot(str(_bundle(raw).resolve())))
    return PluginChain(tuple(slots)) if slots else None


def chain_preset_path() -> Path:
    """Return where the live chain preset lives.

    Returns
    -------
    Path
        ``~/.audiosuite/refinery_chain.json``, whether or not it exists.
    """
    return Path.home() / ".audiosuite" / CHAIN_PRESET_FILENAME


def save_chain_preset(chain: PluginChain | None) -> Path | None:
    """Write *chain* where the Driver hands it to the child, or remove it.

    Parameters
    ----------
    chain : PluginChain | None
        The chain the GUI built, or ``None``/an empty chain for no plugin stage.

    Returns
    -------
    Path | None
        The file written, or ``None`` when there is no chain to save or the file
        could not be written.  A failed write is a warning, not a launch error:
        the run still starts, without plugins.
    """
    path = chain_preset_path()
    if chain is None or not len(chain):
        try:
            path.unlink(missing_ok=True)
        except OSError:  # pragma: no cover - defensive on a locked file
            logger.debug("Could not remove the saved chain preset", exc_info=True)
        return None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f"{path.name}.tmp")
        temporary.write_text(
            json.dumps(chain.to_preset(), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        os.replace(temporary, path)
    except OSError as exc:
        logger.warning("Could not save the plugin chain for the Driver: %s", exc)
        return None
    return path


def load_saved_chain() -> PluginChain | None:
    """Return the saved chain preset, or ``None`` when there is none.

    Returns
    -------
    PluginChain | None
        The saved chain; an unreadable or invalid file reads as no chain, so a
        damaged preset cannot stop a run that never asked for plugins.
    """
    path = chain_preset_path()
    if not path.is_file():
        return None
    try:
        return load_chain_preset(path)
    except PluginChainError as exc:
        logger.warning("Ignoring the saved plugin chain: %s", exc)
        return None


def parameter_rows(
    slot: PluginSlot, record: Any | None
) -> tuple[tuple[str, float], ...]:
    """Return the parameter rows a panel shows for one slot.

    Parameters
    ----------
    slot : PluginSlot
        The slot being edited.
    record : Any | None
        The slot's ``PluginRecord`` from the last scan, when one was found.

    Returns
    -------
    tuple[tuple[str, float], ...]
        ``(name, value)`` pairs: every override the slot pins, then any
        parameter the scan reported that is not pinned (at the value the scan
        read).  The slot's overrides always come first, so a parameter the scan
        never saw is still editable.
    """
    rows: list[tuple[str, float]] = list(slot.parameter_overrides.items())
    seen = set(slot.parameter_overrides)
    parameters = getattr(record, "parameters", ()) if record is not None else ()
    for parameter in parameters:
        name = getattr(parameter, "name", None)
        if not isinstance(name, str) or name in seen:
            continue
        value = getattr(parameter, "value", 0.0)
        rows.append((name, float(value) if isinstance(value, (int, float)) else 0.0))
        seen.add(name)
    return tuple(rows)


__all__ = [
    "CHAIN_PRESET_FILENAME",
    "PLUGIN_STAGE",
    "PluginChainError",
    "PluginRunState",
    "PluginStageFailure",
    "chain_for_run",
    "chain_preset_path",
    "load_chain_preset",
    "load_saved_chain",
    "parameter_rows",
    "render_chain",
    "save_chain_preset",
]
