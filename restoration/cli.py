"""CLI command for the Restoration tool (declip and de-crackle).

Changed in 2.3.0: initial version (``PLAN_functional_backlog.md`` item F-08a).
Changed in 2.9.0: CLI output goes through ``cli_base._echo`` instead of
``click.echo``, whose Windows console writer rejects every write in a
PowerShell console; a ``--json`` document that cannot be written now
exits 1.

Changed in 3.0.0: ``--mode`` selects the repair (``declip`` stays the
default), with the de-crackle settings and their own validation (F-M4
order #6).
Changed in 3.2.0: the ``--recursive``/``--no-recursive`` scan pair (REC-2).
Changed in 3.6.0: ``--stages`` runs an ordered chain and ``--diagnose``
reports measured recommendations without writing (WP-3).
"""

from __future__ import annotations

import json as _json_mod

import click

from audio_suite_shared.batch_undo import active_batch
from audio_suite_shared.cli_base import (
    _echo,
    _opt_dir,
    _opt_dry_run,
    _opt_json,
    _run_tool,
    cli,
    finish_batch,
    finish_run,
)
from audio_suite_shared.cli_schema import build_payload
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.exceptions import AudioConfigurationError

from .core.chain import Stage, stages_from_names
from .core.declipper import DEFAULT_MAX_RUN_MS, DEFAULT_THRESHOLD
from .core.decrackle import DEFAULT_MAX_WIDTH_MS, DEFAULT_RATIO
from .core.dereverb import DEFAULT_RT60_S
from .core.file_processor import CHAIN_OPERATION, MODES, diagnose_directory
from .core.file_processor import run_restoration as _run_restoration
from .core.wow_flutter import DEFAULT_DRIFT_CENTS


@cli.command()
@_opt_dir
@_opt_dry_run
@_opt_json
@click.option(
    "--threshold",
    default=DEFAULT_THRESHOLD,
    show_default=True,
    type=float,
    help="Fraction of a file's own peak that counts as clipped.",
)
@click.option(
    "--max-run-ms",
    default=DEFAULT_MAX_RUN_MS,
    show_default=True,
    type=int,
    help="Longest clipped plateau to reconstruct, in milliseconds (declip mode).",
)
@click.option(
    "--mode",
    "mode",
    default="declip",
    show_default=True,
    type=click.Choice(list(MODES)),
    help="Which repair to apply: declip, decrackle, wowflutter or dereverb.",
)
@click.option(
    "--crackle-ratio",
    default=DEFAULT_RATIO,
    show_default=True,
    type=float,
    help="How far above the local median a sample must sit to be a click.",
)
@click.option(
    "--crackle-max-ms",
    default=DEFAULT_MAX_WIDTH_MS,
    show_default=True,
    type=float,
    help="Longest run still treated as a click, in milliseconds.",
)
@click.option(
    "--wow-drift-cents",
    default=DEFAULT_DRIFT_CENTS,
    show_default=True,
    type=float,
    help="Pitch drift below which a file is left alone, in cents.",
)
@click.option(
    "--recursive/--no-recursive",
    "recursive",
    default=DEFAULT_RECURSIVE_SCAN,
    help="Also read the selected folder's sub-folders.",
)
@click.option(
    "--dereverb-rt60",
    default=DEFAULT_RT60_S,
    show_default=True,
    type=float,
    help="Reverberation time the correction assumes, in seconds (dereverb mode).",
)
@click.option(
    "--stages",
    default=None,
    help="Ordered stages to run, e.g. declip,decrackle; overrides --mode.",
)
@click.option(
    "--diagnose",
    is_flag=True,
    default=False,
    help="Measure each file and print recommended stages without writing.",
)
def declip(
    directory: str,
    dry_run: bool,
    json: bool,
    threshold: float,
    max_run_ms: int,
    mode: str,
    crackle_ratio: float,
    crackle_max_ms: float,
    wow_drift_cents: float,
    dereverb_rt60: float,
    recursive: bool,
    stages: str | None,
    diagnose: bool,
) -> None:
    """Rebuild clipped peaks, remove clicks, correct wow or reduce reverb.

    ``--mode declip`` (the default) rebuilds flat-topped peaks lost to a
    limiter; ``--mode decrackle`` removes impulse clicks and reports the
    impulse count and the residual peak measured before and after;
    ``--mode wowflutter`` corrects pitch drift and reports the drift in cents
    before and after; ``--mode dereverb`` removes a room's tail and reports the
    late/early ratio, the tilt and the pre-echo it measured.  ``--stages``
    runs an ordered chain in one undoable batch; ``--diagnose`` measures and
    recommends stages, writing nothing.
    """
    if not 0.0 < threshold <= 1.0:
        # The DSP refuses these too (AudioConfigurationError), but raising there
        # would surface as a traceback instead of Click's exit-2 usage message.
        raise click.BadParameter(
            "must be greater than 0 and at most 1", param_hint="'--threshold'"
        )
    if max_run_ms < 1:
        raise click.BadParameter("must be at least 1", param_hint="'--max-run-ms'")
    if crackle_ratio <= 1.0:
        raise click.BadParameter(
            "must be greater than 1", param_hint="'--crackle-ratio'"
        )
    if crackle_max_ms <= 0.0:
        raise click.BadParameter(
            "must be greater than 0", param_hint="'--crackle-max-ms'"
        )
    if wow_drift_cents <= 0.0:
        raise click.BadParameter(
            "must be greater than 0", param_hint="'--wow-drift-cents'"
        )
    if dereverb_rt60 <= 0.0:
        raise click.BadParameter(
            "must be greater than 0", param_hint="'--dereverb-rt60'"
        )

    chosen_stages = (
        _parse_stages(
            stages,
            threshold=threshold,
            max_run_ms=max_run_ms,
            crackle_ratio=crackle_ratio,
            crackle_max_ms=crackle_max_ms,
            wow_drift_cents=wow_drift_cents,
            dereverb_rt60=dereverb_rt60,
        )
        if stages is not None
        else None
    )

    if diagnose:
        batch = diagnose_directory(
            directory,
            recursive=recursive,
            threshold=threshold,
            max_run_ms=max_run_ms,
            ratio=crackle_ratio,
            max_width_ms=crackle_max_ms,
            drift_cents=wow_drift_cents,
            rt60_s=dereverb_rt60,
        )
        lines = batch.text_lines()
        if batch.error:
            lines = [f"ERROR: {batch.error}"]
        log_entries = [line + "\n" for line in lines]
        payload_extras: dict[str, object] = {
            "diagnosis": batch.payload_entries(),
        }
        if batch.error:
            payload_extras["error"] = batch.error
        if json:
            payload = build_payload(
                "declip",
                dry_run=True,
                total=batch.total,
                processed=batch.total,
                skipped=0,
                errors=batch.errors,
                duration_secs=batch.duration_secs,
                log_entries=log_entries,
                **payload_extras,
            )
            _echo(_json_mod.dumps(payload, indent=2), required=True)
        else:
            for line in lines:
                _echo(line)
            _echo(
                f"  Summary: {batch.total} files, "
                f"{batch.recommended_count} with recommendations, "
                f"{batch.errors} errors in {batch.duration_secs:.1f}s"
            )
        finish_batch(batch.errors)
        return

    run_modes = (
        tuple(stage.mode for stage in chosen_stages)
        if chosen_stages is not None
        else (mode,)
    )
    if len(run_modes) == 1:
        tag = {
            "decrackle": "decrackle_edit",
            "wowflutter": "wowflutter_edit",
            "dereverb": "dereverb_edit",
        }.get(run_modes[0], "declip_edit")
    else:
        tag = CHAIN_OPERATION
    label = ",".join(run_modes)
    with active_batch("restoration", tag):
        run_kwargs: dict[str, object] = {
            "dir_path": directory,
            "is_dry_run": dry_run,
            "mode": mode,
            "threshold": threshold,
            "max_run_ms": max_run_ms,
            "crackle_ratio": crackle_ratio,
            "crackle_max_ms": crackle_max_ms,
            "wow_drift_cents": wow_drift_cents,
            "dereverb_rt60": dereverb_rt60,
            "recursive": recursive,
        }
        if chosen_stages is not None:
            run_kwargs["stages"] = chosen_stages
        result = _run_tool(
            f"Restoration ({label})",
            _run_restoration,
            **run_kwargs,
        )
    if json:
        _echo(
            _json_mod.dumps(result.to_payload("declip", dry_run=dry_run), indent=2),
            required=True,
        )
    else:
        succeeded = result.extra.get("succeeded", 0)
        _echo(
            f"  Summary: {result.processed} files, {succeeded} repaired, "
            f"{result.skipped} clean, {result.errors} errors "
            f"in {result.duration_secs:.1f}s"
        )
    finish_run(result)


def _parse_stages(
    raw: str,
    *,
    threshold: float,
    max_run_ms: int,
    crackle_ratio: float,
    crackle_max_ms: float,
    wow_drift_cents: float,
    dereverb_rt60: float,
) -> tuple[Stage, ...]:
    """Validate ``--stages`` and return its stages.

    Args:
        raw: Comma-separated stage names.
        threshold: Declip clipping threshold.
        max_run_ms: Declip maximum plateau width.
        crackle_ratio: De-crackle ratio over the local median.
        crackle_max_ms: De-crackle maximum click width.
        wow_drift_cents: Wow/flutter minimum drift.
        dereverb_rt60: De-reverb time in seconds.

    Returns:
        The validated stage tuple.

    Raises:
        click.BadParameter: If the list is empty or names an unknown mode.
    """
    try:
        return stages_from_names(
            raw,
            threshold=threshold,
            max_run_ms=max_run_ms,
            crackle_ratio=crackle_ratio,
            crackle_max_ms=crackle_max_ms,
            wow_drift_cents=wow_drift_cents,
            dereverb_rt60=dereverb_rt60,
        )
    except AudioConfigurationError as exc:
        raise click.BadParameter(str(exc), param_hint="'--stages'") from exc
