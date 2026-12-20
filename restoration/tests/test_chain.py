# Changed in 3.6.0: new ordered chain, diagnosis and chain preset tests (WP-3).
"""Tests for ordered restoration chains, diagnosis and chain presets.

The order cases measure the returned audio, not the settings: a clipped file
with clicks loses its clicks before the declipper so the clipped ceiling is
found, while the reverse order leaves the ceiling clipped.  Every stage's
report comes from the audio that stage returned.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from click.testing import CliRunner
from pydub import AudioSegment

from audio_suite_shared import suite_config
from audio_suite_shared.exceptions import AudioConfigurationError
from restoration.cli import declip
from restoration.core import chain as chain_module
from restoration.core.chain import (
    CHAIN_PRESETS_KEY,
    Stage,
    apply_chain,
    delete_chain_preset,
    diagnose,
    list_chain_presets,
    load_chain_preset,
    parse_stage_names,
    save_chain_preset,
    stage_from_dict,
    stages_from_names,
    validate_chain,
)
from restoration.core.file_processor import (
    diagnose_directory,
    operation_for_stages,
    run_chain,
    run_restoration,
)
from restoration.tests.conftest import SR, channel, sine, to_segment
from restoration.tests.test_decrackle import CLICK_TIMES

CLIPPED_CEILING = 0.25


def _damaged_mono() -> np.ndarray:
    """Return a low-level clipped tone with loud clicks on zero crossings.

    The clicks' peak sets the file's own peak to 1.0.  Removing the clicks
    lowers it to the clipped ceiling, so the declipper's own-peak threshold
    finds the plateaus only when de-crackle runs first.
    """
    damaged = np.clip(sine(0.3), -CLIPPED_CEILING, CLIPPED_CEILING).copy()
    for index, seconds in enumerate(CLICK_TIMES):
        position = int(round(seconds * SR))
        damaged[position] += 1.2 * (1.0 if index % 2 == 0 else -1.0)
    return damaged


def _combined_mono() -> np.ndarray:
    """Return a loud clipped tone followed by a quiet clicked tone."""
    clipped = np.clip(sine(0.95, 0.6), -0.8, 0.8)
    quiet = sine(0.05, 0.8).copy()
    for index, seconds in enumerate(CLICK_TIMES):
        quiet[int(round(seconds * SR))] += 0.7 * (1.0 if index % 2 == 0 else -1.0)
    return np.concatenate([clipped, quiet])


def _sha(path: Path) -> str:
    """Return the file's SHA-256 digest."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestStageValidation:
    """A chain is non-empty and each stage validates its own settings."""

    def test_empty_chain_is_refused(self) -> None:
        with pytest.raises(AudioConfigurationError, match="at least one stage"):
            validate_chain(())

    def test_unknown_mode_is_refused(self) -> None:
        with pytest.raises(AudioConfigurationError, match="unknown restoration mode"):
            Stage(mode="dereverbing")

    @pytest.mark.parametrize(
        ("kwargs", "match"),
        [
            ({"mode": "declip", "threshold": 0.0}, "threshold"),
            ({"mode": "declip", "max_run_ms": 0}, "max_run_ms"),
            ({"mode": "decrackle", "crackle_ratio": 1.0}, "crackle_ratio"),
            ({"mode": "decrackle", "crackle_max_ms": 0.0}, "crackle_max_ms"),
            ({"mode": "wowflutter", "wow_drift_cents": 0.0}, "wow_drift_cents"),
            ({"mode": "dereverb", "dereverb_rt60": 0.0}, "dereverb_rt60"),
        ],
    )
    def test_invalid_stage_setting_is_refused(
        self, kwargs: dict[str, Any], match: str
    ) -> None:
        with pytest.raises(AudioConfigurationError, match=match):
            Stage(**kwargs)

    @pytest.mark.parametrize(
        "raw",
        [
            {"mode": "declip", "threshold": True},
            {"mode": "declip", "threshold": "0.9"},
            {"mode": "declip", "max_run_ms": 2.9},
            {"mode": "declip", "max_run_ms": "12"},
            {"mode": "declip", "crackle_ratio": float("nan")},
        ],
    )
    def test_stored_stage_refuses_coerced_settings(self, raw: dict[str, Any]) -> None:
        with pytest.raises(AudioConfigurationError):
            stage_from_dict(raw)

    def test_parse_names_keeps_order(self) -> None:
        assert parse_stage_names("declip, decrackle") == ("declip", "decrackle")

    def test_parse_names_refuses_empty_or_unknown(self) -> None:
        with pytest.raises(AudioConfigurationError):
            parse_stage_names("")
        with pytest.raises(AudioConfigurationError, match="unknown"):
            parse_stage_names("declip,nope")

    def test_stages_from_names_carry_the_settings(self) -> None:
        stages = stages_from_names(
            "declip,decrackle",
            threshold=0.9,
            max_run_ms=12,
            crackle_ratio=5.0,
            crackle_max_ms=3.0,
            wow_drift_cents=4.0,
            dereverb_rt60=0.9,
        )
        assert [stage.mode for stage in stages] == ["declip", "decrackle"]
        assert stages[0].threshold == 0.9
        assert stages[0].max_run_ms == 12
        assert stages[1].crackle_ratio == 5.0
        assert stages[1].crackle_max_ms == 3.0
        assert stages[1].dereverb_rt60 == 0.9


class TestApplyChain:
    """Stages run in order on the previous stage's output and report it."""

    def test_order_measurably_changes_the_audio(self) -> None:
        segment = to_segment(_damaged_mono())
        crackle_first = [Stage(mode="decrackle"), Stage(mode="declip")]
        declip_first = [Stage(mode="declip"), Stage(mode="decrackle")]

        output_a, report_a = apply_chain(segment, crackle_first)
        output_b, report_b = apply_chain(segment, declip_first)

        diff = np.abs(channel(output_a) - channel(output_b))
        assert float(diff.max()) > 0.01
        assert report_a.stages[1].modified is True
        assert report_b.stages[0].modified is False
        assert "Restored" in report_a.action_text()
        assert "Clean - no clipping found" in report_b.action_text()

    def test_every_stage_report_holds_measured_values(self) -> None:
        segment = to_segment(_damaged_mono())
        _output, report = apply_chain(
            segment, [Stage(mode="decrackle"), Stage(mode="declip")]
        )

        assert len(report.stages) == 2
        assert report.stages[0].position == 1
        assert report.stages[1].position == 2
        assert [type(metric).__name__ for metric in report.metrics] == [
            "ImpulseMetrics",
            "DeclipMetrics",
        ]
        impulse = report.stages[0].metrics
        assert impulse is not None and impulse.impulses_before == 20
        assert impulse.impulses_after == 0
        declip_metric = report.stages[1].metrics
        assert declip_metric is not None and declip_metric.runs_found > 0
        payloads = report.stage_payloads()
        assert payloads[0]["measured"].startswith("20 click(s) -> 0")
        assert "Restored" in payloads[1]["action"]

    def test_one_stage_keeps_single_mode_wording(self) -> None:
        segment = to_segment(np.clip(sine(0.95), -0.8, 0.8))
        _output, report = apply_chain(segment, [Stage(mode="declip")])

        assert report.action_text().startswith("Restored")
        assert "Stage 1 of" not in report.action_text()

    def test_single_stage_undo_tag_keeps_the_mode_operation(self) -> None:
        assert operation_for_stages((Stage(mode="declip"),)) == "declip_edit"
        assert operation_for_stages((Stage(mode="decrackle"),)) == "decrackle_edit"
        assert operation_for_stages((Stage(mode="wowflutter"),)) == "wowflutter_edit"
        assert operation_for_stages((Stage(mode="dereverb"),)) == "dereverb_edit"
        assert (
            operation_for_stages((Stage(mode="decrackle"), Stage(mode="declip")))
            == "restoration_chain_edit"
        )

    def test_clean_audio_returns_the_input_and_no_modification(self) -> None:
        segment = to_segment(sine(0.2))
        output, report = apply_chain(
            segment, [Stage(mode="declip"), Stage(mode="decrackle")]
        )

        assert output is segment
        assert report.was_modified is False

    def test_callback_names_each_stage_before_it_runs(self) -> None:
        segment = to_segment(sine(0.2))
        seen: list[tuple[int, int, str]] = []
        apply_chain(
            segment,
            [Stage(mode="declip"), Stage(mode="decrackle")],
            on_stage=lambda position, total, stage: seen.append(
                (position, total, stage.mode)
            ),
        )
        assert seen == [(1, 2, "declip"), (2, 2, "decrackle")]


class TestFileProcessorChain:
    """The shared workflow runs chains on real temp files and leaves failures."""

    def test_dry_run_measures_both_stages_and_writes_nothing(
        self, tmp_path: Path
    ) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "damaged.flac"
        to_segment(_damaged_mono()).export(str(target), format="flac")
        before = _sha(target)
        completed: dict[str, Any] = {}

        run_chain(
            str(folder),
            True,
            [Stage(mode="decrackle"), Stage(mode="declip")],
            on_complete=lambda **payload: completed.update(payload),
        )

        assert _sha(target) == before
        assert completed["total"] == 1
        assert completed["succeeded"] == 1
        log = "".join(completed["log_entries"])
        assert "Stage 1 of 2 (decrackle): Removed clicks" in log
        assert "Stage 2 of 2 (declip): Restored" in log

    def test_live_chain_writes_the_ordered_result(self, tmp_path: Path) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "damaged.flac"
        to_segment(_damaged_mono()).export(str(target), format="flac")

        run_chain(
            str(folder),
            False,
            [Stage(mode="decrackle"), Stage(mode="declip")],
        )

        after = channel(AudioSegment.from_file(str(target)))
        assert len(after) == int(SR * 1.0)
        assert float(np.max(np.abs(after))) > 0.29
        assert float(np.max(np.abs(after))) < 0.5

    def test_reverse_chain_live_leaves_the_ceiling_clipped(
        self, tmp_path: Path
    ) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "damaged.flac"
        to_segment(_damaged_mono()).export(str(target), format="flac")

        run_chain(
            str(folder),
            False,
            [Stage(mode="declip"), Stage(mode="decrackle")],
        )

        after = channel(AudioSegment.from_file(str(target)))
        # The clicks are gone, so the clipped ceiling remains near 0.25.
        assert float(np.max(np.abs(after))) < 0.28

    def test_a_failing_stage_leaves_the_source_unchanged(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "damaged.flac"
        to_segment(_damaged_mono()).export(str(target), format="flac")
        before = _sha(target)
        completed: dict[str, Any] = {}

        def _boom(*_args: Any, **_kwargs: Any) -> Any:
            raise RuntimeError("stage exploded")

        monkeypatch.setattr(chain_module, "declip_segment", _boom)
        run_chain(
            str(folder),
            False,
            [Stage(mode="decrackle"), Stage(mode="declip")],
            on_complete=lambda **payload: completed.update(payload),
        )

        assert _sha(target) == before
        assert completed["errors"] == 1

    def test_single_mode_entry_point_is_a_one_stage_chain(self, tmp_path: Path) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "clipped.flac"
        to_segment(np.clip(sine(0.95), -0.8, 0.8)).export(str(target), format="flac")
        completed: dict[str, Any] = {}

        run_restoration(
            str(folder),
            True,
            mode="declip",
            on_complete=lambda **payload: completed.update(payload),
        )

        log = "".join(completed["log_entries"])
        assert "Restored" in log
        assert "Stage 1 of" not in log

    def test_run_restoration_rejects_an_empty_stage_list(self, tmp_path: Path) -> None:
        with pytest.raises(AudioConfigurationError, match="at least one stage"):
            run_restoration(str(tmp_path), True, stages=())

    def test_wow_and_dereverb_stages_measure_real_temp_audio(
        self, tmp_path: Path
    ) -> None:
        from restoration.tests.test_dereverb import click_train, reverbed, stereo
        from restoration.tests.test_wow_flutter import wowed

        cases = (
            ("wowflutter", to_segment(wowed()), "Corrected wow - drift"),
            (
                "dereverb",
                stereo(reverbed(click_train())),
                "Reduced reverb - late/early",
            ),
        )
        for mode, segment, expected in cases:
            folder = tmp_path / mode
            folder.mkdir()
            segment.export(str(folder / f"{mode}.flac"), format="flac")
            completed: dict[str, Any] = {}

            run_chain(
                str(folder),
                True,
                [Stage(mode=mode)],
                on_complete=lambda **payload: completed.update(payload),
            )

            assert completed["total"] == 1
            assert completed["succeeded"] == 1
            assert expected in "".join(completed["log_entries"])

    def test_empty_stages_option_is_a_usage_error(self, tmp_path: Path) -> None:
        result = CliRunner().invoke(
            declip, [str(tmp_path), "--dry", "--stages", ""], catch_exceptions=False
        )
        assert result.exit_code == 2
        assert "stages" in result.output.lower()


class TestDiagnosis:
    """Diagnosis is pure, measured, and returns stages in chain order."""

    def test_diagnose_measures_all_indicators(self) -> None:
        result = diagnose(to_segment(_combined_mono()))

        assert result.finding("decrackle").recommended is True
        assert result.finding("decrackle").measured["impulses"] == 20
        assert result.finding("declip").recommended is True
        assert result.finding("declip").measured["restorable_plateaus"] > 0
        assert set(result.finding("wowflutter").measured) == {
            "drift_cents",
            "mean_hz",
            "threshold_cents",
        }
        assert "late_early_db" in result.finding("dereverb").measured
        assert result.recommended_modes[:2] == ("decrackle", "declip")
        assert "Recommended chain:" in result.describe()

    def test_diagnose_json_shape_is_plain_data(self) -> None:
        result = diagnose(to_segment(_combined_mono()))
        data = result.to_dict()
        assert data["recommended_stages"][0] == "decrackle"
        assert data["findings"]["decrackle"]["measured"]["impulses"] == 20
        json.dumps(data)

    def test_diagnose_folder_writes_nothing_and_reports(self, tmp_path: Path) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "damaged.flac"
        to_segment(_combined_mono()).export(str(target), format="flac")
        before = _sha(target)
        entries_before = sorted(p.name for p in folder.iterdir())

        batch = diagnose_directory(str(folder))

        assert _sha(target) == before
        assert sorted(p.name for p in folder.iterdir()) == entries_before
        assert batch.total == 1
        assert batch.errors == 0
        assert batch.recommended_count == 1
        assert "decrackle" in batch.entries[0].to_dict()["recommended_stages"]
        assert any("[DIAG] damaged.flac" in line for line in batch.text_lines())

    def test_empty_folder_reports_an_error_without_writing(
        self, tmp_path: Path
    ) -> None:
        batch = diagnose_directory(str(tmp_path))
        assert batch.total == 0
        assert batch.errors == 1
        assert "No supported audio files" in batch.error


class TestChainPresets:
    """Named chains round-trip through the suite_config key."""

    def test_round_trip_uses_the_chain_presets_key(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        store: dict[str, Any] = {}

        def _load(key: str, default: object = None) -> object:
            return store.get(key, default)

        def _save(key: str, value: object) -> None:
            store[key] = value

        monkeypatch.setattr(suite_config, "load_value", _load)
        monkeypatch.setattr(suite_config, "save_value", _save)

        stages = (
            Stage(mode="decrackle", crackle_ratio=5.0),
            Stage(mode="declip", threshold=0.9, max_run_ms=12),
        )
        save_chain_preset("vinyl", stages)

        assert CHAIN_PRESETS_KEY in store
        assert list_chain_presets() == ["vinyl"]
        loaded = load_chain_preset("vinyl")
        assert loaded == stages
        assert load_chain_preset("missing") is None
        delete_chain_preset("vinyl")
        assert list_chain_presets() == []

    def test_malformed_stored_preset_is_refused(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            suite_config,
            "load_value",
            lambda _key, _default=None: {"bad": [{"mode": "declip", "threshold": 2}]},
        )
        with pytest.raises(AudioConfigurationError, match="threshold"):
            load_chain_preset("bad")

    def test_blank_preset_name_is_refused(self) -> None:
        with pytest.raises(AudioConfigurationError, match="needs a name"):
            save_chain_preset("  ", [Stage(mode="declip")])


class TestCliChainAndDiagnose:
    """The CLI runs chains and diagnoses without writing."""

    @staticmethod
    def _run(*args: str) -> Any:
        return CliRunner().invoke(declip, list(args), catch_exceptions=False)

    def test_stages_option_runs_in_order_without_writing_on_dry(
        self, tmp_path: Path
    ) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "damaged.flac"
        to_segment(_damaged_mono()).export(str(target), format="flac")
        before = _sha(target)

        result = self._run(str(folder), "--dry", "--stages", "decrackle,declip")

        assert result.exit_code == 0, result.output
        assert "1 repaired" in result.output
        assert _sha(target) == before

    def test_reverse_stages_option_reports_clean_declip(self, tmp_path: Path) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "damaged.flac"
        to_segment(_damaged_mono()).export(str(target), format="flac")

        result = self._run(str(folder), "--dry", "--stages", "declip,decrackle")

        assert result.exit_code == 0, result.output
        assert "Stage 1 of 2 (declip): Clean - no clipping found" in result.output

    def test_bad_stages_option_is_a_usage_error(self, tmp_path: Path) -> None:
        result = self._run(str(tmp_path), "--dry", "--stages", "declip,nope")
        assert result.exit_code == 2
        assert "stages" in result.output.lower()

    def test_diagnose_text_writes_nothing(self, tmp_path: Path) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "damaged.flac"
        to_segment(_damaged_mono()).export(str(target), format="flac")
        before = _sha(target)

        result = self._run(str(folder), "--diagnose")

        assert result.exit_code == 0, result.output
        assert "[DIAG] damaged.flac" in result.output
        assert "recommended" in result.output
        assert "Summary:" in result.output
        assert _sha(target) == before

    def test_diagnose_json_has_measured_payload(self, tmp_path: Path) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        to_segment(_damaged_mono()).export(str(folder / "damaged.flac"), format="flac")

        result = self._run(str(folder), "--diagnose", "--json")

        payload = json.loads(result.stdout)
        assert payload["dry_run"] is True
        assert payload["errors"] == 0
        assert payload["diagnosis"][0]["file"] == "damaged.flac"
        assert (
            payload["diagnosis"][0]["findings"]["decrackle"]["measured"]["impulses"]
            == 20
        )

    def test_live_chain_option_writes_the_result(self, tmp_path: Path) -> None:
        folder = tmp_path / "music"
        folder.mkdir()
        target = folder / "damaged.flac"
        to_segment(_damaged_mono()).export(str(target), format="flac")

        result = self._run(str(folder), "--live", "--stages", "decrackle,declip")

        assert result.exit_code == 0, result.output
        after = channel(AudioSegment.from_file(str(target)))
        assert float(np.max(np.abs(after))) > 0.29

    def test_diagnose_empty_folder_exits_one(self, tmp_path: Path) -> None:
        result = self._run(str(tmp_path), "--diagnose")
        assert result.exit_code == 1
        assert "No supported audio files" in result.output
