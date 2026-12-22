"""Tests for the Refinery's plugin stage, its chain resolver and its panel.

The stage is driven with fake renderers through
:func:`audio_refinery.core.plugins.render_chain`'s documented ``renderer=`` seam,
the same way the plugin host's runner is driven with stub workers: no VST3/AU
binary is bundled, downloaded or loaded (F-M1 §2.3, D-2).

Changed in 3.0.0: new locks for the Refinery's plugin stage, the chain resolver,
the settings round-trip, the Driver's argument hand-off and the chain panel
(F-M1 order-of-work #3).
Changed in 3.5.1: Phase 3 locks the Plugins card's Guide links for the worker
caption and the empty parameter dialog.
Changed in 3.7.0: locks Safe mode above the chain list it bypasses (D43).
"""

from __future__ import annotations

import json
import tkinter as tk
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydub import AudioSegment

from audio_refinery.core import plugins as stage
from audio_refinery.core.models import StageConfig, has_active_stage
from audio_refinery.core.pipeline import process_file
from audio_refinery.core.plugins import (
    PluginChainError,
    PluginRunState,
    PluginStageFailure,
    chain_for_run,
    render_chain,
)
from audio_refinery.utils import settings as refinery_settings
from audio_suite_shared.plugin_host.chain import PluginChain, PluginSlot
from audio_suite_shared.plugin_host.runner import FAILED, RENDERED, RenderOutcome
from audio_suite_shared.plugin_host.state import PluginStateBlob

SAMPLE_RATE = 44_100


def _tone(milliseconds: int = 120) -> AudioSegment:
    """Return a short mono tone at the suite's usual rate."""
    frames = int(SAMPLE_RATE * milliseconds / 1000)
    values = (np.sin(np.linspace(0, 40 * np.pi, frames)) * 12_000).astype("<i2")
    return AudioSegment(
        data=values.tobytes(),
        sample_width=2,
        frame_rate=SAMPLE_RATE,
        channels=1,
    )


def _slot(name: str = "Alpha", **kwargs: Any) -> PluginSlot:
    """Return a slot for a bundle path that never has to exist."""
    return PluginSlot(str(Path("C:/plugins") / f"{name}.vst3"), **kwargs)


def _copy_renderer(calls: list[PluginChain]) -> Any:
    """Return a renderer that copies the input to the output, bit for bit."""

    def renderer(
        chain: PluginChain, source: Path, destination: Path, *, timeout: int
    ) -> RenderOutcome:
        calls.append(chain)
        destination.write_bytes(Path(source).read_bytes())
        return RenderOutcome(str(source), str(destination), RENDERED)

    return renderer


def _scale_renderer(factor: float) -> Any:
    """Return a renderer that scales the decoded samples by *factor*."""
    from pedalboard.io import AudioFile

    def renderer(
        chain: PluginChain, source: Path, destination: Path, *, timeout: int
    ) -> RenderOutcome:
        with AudioFile(str(source), "r") as handle:
            samples = handle.read(handle.frames)
            rate = handle.samplerate
        with AudioFile(
            str(destination), "w", rate, samples.shape[0], bit_depth=32
        ) as out:
            out.write(samples * np.float32(factor))
        return RenderOutcome(str(source), str(destination), RENDERED)

    return renderer


def _failing_renderer(plugin: str) -> Any:
    """Return a renderer reporting one plugin failure."""

    def renderer(
        chain: PluginChain, source: Path, destination: Path, *, timeout: int
    ) -> RenderOutcome:
        return RenderOutcome(
            str(source), None, FAILED, f"plugin {plugin!r} failed: it crashed", plugin
        )

    return renderer


class TestRenderChain:
    """The stage renders through the worker seam and reports what it did."""

    def test_a_chain_renders_through_the_worker_and_names_its_plugins(self) -> None:
        calls: list[PluginChain] = []
        audio = _tone()
        rendered, message, modified = render_chain(
            audio,
            PluginChain((_slot("Alpha"), _slot("Beta"))),
            renderer=_copy_renderer(calls),
        )
        assert len(calls) == 1
        assert [slot.plugin_name for slot in calls[0].slots] == ["Alpha", "Beta"]
        assert message == "Rendered through 2 plugin(s): Alpha, Beta - signal unchanged"
        assert modified is False
        assert rendered.raw_data == audio.raw_data
        assert len(rendered) == len(audio)

    def test_a_render_that_changes_the_signal_is_reported_as_modified(self) -> None:
        audio = _tone()
        rendered, message, modified = render_chain(
            audio, PluginChain((_slot(),)), renderer=_scale_renderer(0.5)
        )
        assert modified is True
        assert message.startswith("Rendered through 1 plugin(s): Alpha")
        assert rendered.raw_data != audio.raw_data
        assert len(rendered) == len(audio)

    def test_a_fully_bypassed_chain_never_reaches_the_worker(self) -> None:
        def boom(*_args: Any, **_kwargs: Any) -> Any:
            raise AssertionError("a bypassed chain must not render")

        audio = _tone()
        rendered, message, modified = render_chain(
            audio,
            PluginChain((_slot(bypass=True), _slot("Beta", bypass=True))),
            renderer=boom,
        )
        assert rendered is audio
        assert modified is False
        assert message == "All plugins bypassed - signal unchanged"

    def test_a_chain_that_names_no_plugin_is_a_no_op(self) -> None:
        audio = _tone()
        rendered, message, modified = render_chain(audio, None, renderer=boom_never)
        assert rendered is audio
        assert modified is False
        assert message == "No plugins in the chain - signal unchanged"

    def test_a_failed_plugin_fails_the_file_and_is_recorded(self) -> None:
        state = PluginRunState()
        with pytest.raises(PluginStageFailure, match="Glitch"):
            render_chain(
                _tone(),
                PluginChain((_slot("Glitch"),)),
                state=state,
                renderer=_failing_renderer("Glitch"),
            )
        assert state.failed == {"Glitch": "plugin 'Glitch' failed: it crashed"}
        assert (
            "'Glitch' failed and was skipped for the remaining files" in state.caveat()
        )

    def test_the_next_file_skips_a_plugin_that_failed(self) -> None:
        state = PluginRunState()
        state.note_failure("Glitch", "it crashed")
        calls: list[PluginChain] = []
        _rendered, message, _modified = render_chain(
            _tone(),
            PluginChain((_slot("Glitch"), _slot("Good"))),
            state=state,
            renderer=_copy_renderer(calls),
        )
        assert [slot.bypass for slot in calls[0].slots] == [True, False]
        assert "skipped unstable: Glitch" in message
        assert "Rendered through 1 plugin(s): Good" in message

    def test_a_timeout_with_no_plugin_named_skips_the_whole_chain_for_the_run(
        self,
    ) -> None:
        """The deferred timeout caveat (F-M1 D-12): no identity, so all of it."""

        def timeout(
            chain: PluginChain, source: Path, destination: Path, *, timeout: int
        ) -> RenderOutcome:
            return RenderOutcome(
                str(source),
                None,
                FAILED,
                f"the plugin host did not finish within {timeout} s",
            )

        state = PluginRunState()
        with pytest.raises(PluginStageFailure, match="plugin chain"):
            render_chain(
                _tone(), PluginChain((_slot("Alpha"),)), state=state, renderer=timeout
            )
        assert state.failed == {}
        assert "the plugin chain failed and was skipped" in state.caveat()

        calls: list[PluginChain] = []
        audio = _tone()
        rendered, message, modified = render_chain(
            audio,
            PluginChain((_slot("Alpha"), _slot("Beta"))),
            state=state,
            renderer=_copy_renderer(calls),
        )
        assert calls == [], "the chain must not be attempted again this run"
        assert rendered is audio
        assert modified is False
        assert "Every plugin is unstable" in message

    def test_a_run_whose_every_plugin_is_unstable_leaves_the_audio_alone(self) -> None:
        state = PluginRunState()
        state.note_failure("Glitch", "it crashed")
        audio = _tone()
        rendered, message, modified = render_chain(
            audio,
            PluginChain((_slot("Glitch"),)),
            state=state,
            renderer=boom_never,
        )
        assert rendered is audio
        assert modified is False
        assert "Every plugin is unstable" in message
        assert "Glitch" in message

    def test_the_caveat_names_every_failed_plugin_once(self) -> None:
        state = PluginRunState()
        state.note_failure("Beta", "it crashed")
        state.note_failure("Alpha", "it timed out")
        state.note_failure("Alpha", "a second failure")
        caveat = state.caveat()
        assert caveat.count("'Alpha'") == 1
        assert caveat.index("'Alpha'") < caveat.index("'Beta'")
        assert state.failed["Alpha"] == "it timed out"


def boom_never(*_args: Any, **_kwargs: Any) -> Any:
    """A renderer that must never be called."""
    raise AssertionError("the renderer was not supposed to run")


class TestChainForRun:
    """The one resolver behind --plugin, --plugin-state and --no-plugins."""

    def test_a_preset_renders_before_the_typed_paths(self, tmp_path: Path) -> None:
        first = tmp_path / "First.vst3"
        first.mkdir()
        second = tmp_path / "Second.vst3"
        second.mkdir()
        preset = tmp_path / "chain.json"
        preset.write_text(
            json.dumps(PluginChain((PluginSlot(str(first)),)).to_preset()),
            encoding="utf-8",
        )

        chain = chain_for_run([str(second)], preset)

        assert chain is not None
        assert [slot.plugin_name for slot in chain.slots] == ["First", "Second"]

    def test_a_preset_carries_each_slot_state_and_parameter_values(
        self, tmp_path: Path
    ) -> None:
        """The half D-12 deferred: a saved state and overrides reach the run."""
        bundle = tmp_path / "Saved.vst3"
        bundle.mkdir()
        blob = PluginStateBlob(plugin="Vendor/Saved", version="2.0", payload=b"bytes")
        preset = tmp_path / "chain.json"
        preset.write_text(
            json.dumps(
                PluginChain(
                    (
                        PluginSlot(
                            str(bundle),
                            state=blob,
                            parameter_overrides={"Gain": 0.75},
                        ),
                    )
                ).to_preset()
            ),
            encoding="utf-8",
        )

        chain = chain_for_run((), preset)

        assert chain is not None
        assert chain.slots[0].state is not None
        assert chain.slots[0].state.payload == b"bytes"
        assert dict(chain.slots[0].parameter_overrides) == {"Gain": 0.75}

    def test_no_flags_is_no_chain(self) -> None:
        assert chain_for_run((), None) is None

    def test_a_missing_bundle_is_refused_by_name(self, tmp_path: Path) -> None:
        with pytest.raises(PluginChainError, match="Gone.vst3 does not exist"):
            chain_for_run([str(tmp_path / "Gone.vst3")])

    def test_a_path_that_is_not_a_bundle_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(PluginChainError, match="not a .vst3 or .component"):
            chain_for_run([str(tmp_path / "notes.txt")])

    def test_no_plugins_cannot_be_combined_with_a_plugin(self, tmp_path: Path) -> None:
        bundle = tmp_path / "Some.vst3"
        bundle.mkdir()
        with pytest.raises(PluginChainError, match="cannot be combined"):
            chain_for_run([str(bundle)], None, disabled=True)

    def test_a_damaged_preset_is_refused_by_its_file_name(self, tmp_path: Path) -> None:
        preset = tmp_path / "broken.json"
        preset.write_text("{", encoding="utf-8")
        with pytest.raises(PluginChainError, match="broken.json is not JSON"):
            chain_for_run((), preset)


class TestChainPersistence:
    """The chain round-trips through settings and the Driver's hand-off file."""

    def test_settings_round_trip_the_whole_chain(self) -> None:
        blob = PluginStateBlob(plugin="Vendor/Alpha", version="1.2", payload=b"state")
        config = StageConfig()
        config.plugins = PluginChain(
            (
                _slot("Alpha", state=blob, parameter_overrides={"Gain": 0.5}),
                _slot("Beta", bypass=True),
            )
        )

        document = json.loads(refinery_settings.settings_text(config))
        restored = refinery_settings._from_dict(document)

        assert restored.plugins is not None
        assert restored.plugins.to_preset() == config.plugins.to_preset()

    def test_a_settings_file_without_a_chain_reads_as_no_chain(self) -> None:
        document = json.loads(refinery_settings.settings_text(StageConfig()))
        document.pop("plugins")
        assert refinery_settings._from_dict(document).plugins is None

    def test_an_invalid_stored_chain_is_dropped_not_fatal(self) -> None:
        restored = refinery_settings._from_dict({"plugins": {"version": 99}})
        assert restored.plugins is None
        assert restored.declick is True

    def test_an_empty_chain_reads_as_no_chain(self) -> None:
        restored = refinery_settings._from_dict(
            {"plugins": {"version": 1, "slots": []}}
        )
        assert restored.plugins is None

    def test_a_saved_chain_preset_is_written_and_read_back(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(stage, "chain_preset_path", lambda: tmp_path / "chain.json")
        chain = PluginChain((_slot(parameter_overrides={"Mix": 0.25}),))
        written = stage.save_chain_preset(chain)
        assert written == tmp_path / "chain.json"
        assert stage.load_saved_chain() is not None
        assert stage.load_saved_chain().to_preset() == chain.to_preset()  # type: ignore[union-attr]

    def test_saving_no_chain_removes_the_old_preset(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        target = tmp_path / "chain.json"
        target.write_text("{}", encoding="utf-8")
        monkeypatch.setattr(stage, "chain_preset_path", lambda: target)
        assert stage.save_chain_preset(None) is None
        assert not target.exists()


class TestModelWiring:
    """The chain is a processing stage without joining the toggle list."""

    def test_a_chain_alone_is_an_active_stage(self) -> None:
        config = StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=False,
            plugins=PluginChain((_slot(),)),
        )
        assert has_active_stage(config) is True

    def test_no_chain_keeps_the_old_answer(self) -> None:
        config = StageConfig(declick=False, trim=False, enhance=False, normalise=False)
        assert has_active_stage(config) is False


class TestPipelineStage:
    """The pipeline runs the chain as its own stage, between tone and write."""

    def _config(self, chain: PluginChain, *, dry_run: bool = False) -> StageConfig:
        return StageConfig(
            declick=False,
            trim=False,
            enhance=False,
            normalise=False,
            reduce_noise=False,
            eq=False,
            dynamics=False,
            dry_run=dry_run,
            plugins=chain,
        )

    def test_the_plugin_stage_runs_and_its_line_is_recorded(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "source.wav"
        _tone().export(str(source), format="wav")
        destination = tmp_path / "out.wav"

        def fake_render(
            audio: AudioSegment, chain: PluginChain | None, **_kwargs: Any
        ) -> tuple[AudioSegment, str, bool]:
            return audio.apply_gain(-6.0), "Rendered through 1 plugin(s): Fake", True

        monkeypatch.setattr(stage, "render_chain", fake_render)
        result = process_file(
            source, destination, self._config(PluginChain((_slot(),)))
        )

        assert result.status.value == "Done", result.error
        names = [line.stage for line in result.stages]
        assert "Plugins" in names
        assert "Rendered through 1 plugin(s): Fake" in [
            line.message for line in result.stages
        ]
        assert destination.is_file()

    def test_a_dry_run_says_the_chain_was_not_rendered(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "source.wav"
        _tone().export(str(source), format="wav")
        monkeypatch.setattr(stage, "render_chain", boom_never)

        result = process_file(
            source, source, self._config(PluginChain((_slot(),)), dry_run=True)
        )

        lines = [line for line in result.stages if line.stage == "Plugins"]
        assert lines and "not rendered" in lines[0].message
        assert result.was_modified is False

    def test_a_plugin_failure_fails_the_file_and_the_caveat_reaches_the_state(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = tmp_path / "source.wav"
        _tone().export(str(source), format="wav")
        state = PluginRunState()

        def failing(
            audio: AudioSegment, chain: PluginChain | None, **kwargs: Any
        ) -> Any:
            return render_chain(
                audio,
                chain,
                state=kwargs.get("state"),
                renderer=_failing_renderer("Crashy"),
            )

        monkeypatch.setattr(stage, "render_chain", failing)
        result = process_file(
            source,
            source,
            self._config(PluginChain((_slot("Crashy"),))),
            plugin_state=state,
        )

        assert result.status.value == "Error"
        assert "Crashy" in (result.error or "")
        assert "Crashy" in state.caveat()


class TestDriverHandoff:
    """The Master Driver passes the chain as a preset, not as lossy flags."""

    def test_the_chain_travels_as_a_preset_the_child_can_read(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from master_driver.runner.arg_builder import build_refinery_args
        from master_driver.tests.test_runner import _make_state

        preset_path = tmp_path / "chain.json"
        monkeypatch.setattr(stage, "chain_preset_path", lambda: preset_path)
        config = StageConfig(
            plugins=PluginChain((_slot(parameter_overrides={"Gain": 0.5}),))
        )

        spec = build_refinery_args(_make_state(), config)

        assert spec, "the Refinery manifest was not found"
        args = spec[0][2]
        assert "--plugin-state" in args
        written = Path(args[args.index("--plugin-state") + 1])
        assert json.loads(written.read_text(encoding="utf-8")) == (
            config.plugins.to_preset()
        )

    def test_an_explicit_empty_chain_is_no_plugins(self) -> None:
        from master_driver.runner.arg_builder import build_refinery_args
        from master_driver.tests.test_runner import _make_state

        spec = build_refinery_args(_make_state(), StageConfig(plugins=PluginChain(())))

        assert spec
        assert "--no-plugins" in spec[0][2]


class TestCliFlags:
    """The command line resolves the chain before a file is opened."""

    def test_a_missing_bundle_is_one_command_error(self, tmp_path: Path) -> None:
        from click.testing import CliRunner

        from audio_refinery.cli import refine

        result = CliRunner().invoke(
            refine, [str(tmp_path), "--plugin", str(tmp_path / "Gone.vst3")]
        )
        assert result.exit_code == 2, result.output
        assert "Gone.vst3 does not exist" in result.output

    def test_no_plugins_beside_a_plugin_is_refused(self, tmp_path: Path) -> None:
        from click.testing import CliRunner

        from audio_refinery.cli import refine

        bundle = tmp_path / "Some.vst3"
        bundle.mkdir()
        result = CliRunner().invoke(
            refine, [str(tmp_path), "--plugin", str(bundle), "--no-plugins"]
        )
        assert result.exit_code == 2, result.output
        assert "cannot be combined" in result.output


class TestPanel:
    """The chain panel edits the config's chain and Safe mode restores switches."""

    @pytest.fixture()
    def root(self) -> Any:
        try:
            root = tk.Tk()
        except tk.TclError:  # pragma: no cover - headless host
            pytest.skip("no Tk display")
        root.withdraw()
        yield root
        root.destroy()

    def _build(
        self, root: tk.Tk, config: StageConfig, chosen: str = ""
    ) -> dict[str, Any]:
        from audio_refinery.ui.plugins_panel import build

        frame = tk.Frame(root)
        frame.pack()
        panel = build(
            frame,
            config,
            askopenfilename=lambda **_kwargs: chosen,
            scan_fn=lambda: pytest.fail("the panel must not scan on build"),
        )
        return panel

    def test_the_card_starts_collapsed_and_names_its_chain(self, root: tk.Tk) -> None:
        config = StageConfig(plugins=PluginChain((_slot("Alpha"), _slot("Beta"))))
        panel = self._build(root, config)
        assert panel["body"].winfo_manager() == ""
        assert panel["summary"].get() == "2 plugins"
        panel["toggle"]()
        assert panel["body"].winfo_manager() == "pack"

    def test_the_list_shows_every_slot_in_order(self, root: tk.Tk) -> None:
        config = StageConfig(plugins=PluginChain((_slot("Alpha"), _slot("Beta"))))
        panel = self._build(root, config)
        rows = panel["listbox"].get(0, tk.END)
        assert rows == ("1. Alpha  [active]", "2. Beta  [active]")

    def test_bypass_toggles_the_selected_slot(self, root: tk.Tk) -> None:
        config = StageConfig(plugins=PluginChain((_slot("Alpha"), _slot("Beta"))))
        panel = self._build(root, config)
        panel["listbox"].selection_set(1)
        panel["toggle_bypass"]()
        assert config.plugins is not None
        assert [slot.bypass for slot in config.plugins.slots] == [False, True]
        assert panel["listbox"].get(1) == "2. Beta  [bypassed]"

    def test_add_appends_the_chosen_bundle(self, root: tk.Tk, tmp_path: Path) -> None:
        bundle = tmp_path / "New.vst3"
        bundle.mkdir()
        config = StageConfig()
        panel = self._build(root, config, chosen=str(bundle))
        panel["add"]()
        assert config.plugins is not None
        assert [slot.plugin_path for slot in config.plugins.slots] == [str(bundle)]

    def test_remove_and_move_edit_the_order(self, root: tk.Tk) -> None:
        config = StageConfig(plugins=PluginChain((_slot("Alpha"), _slot("Beta"))))
        panel = self._build(root, config)
        panel["listbox"].selection_set(1)
        panel["move_up"]()
        assert config.plugins is not None
        assert [slot.plugin_name for slot in config.plugins.slots] == ["Beta", "Alpha"]
        panel["listbox"].selection_set(0)
        panel["remove"]()
        assert [slot.plugin_name for slot in config.plugins.slots] == ["Alpha"]

    def test_safe_mode_bypasses_everything_and_restores_only_its_own_switches(
        self, root: tk.Tk
    ) -> None:
        config = StageConfig(
            plugins=PluginChain((_slot("Alpha"), _slot("Beta", bypass=True)))
        )
        panel = self._build(root, config)
        panel["set_safe_mode"](True)
        assert config.plugins is not None
        assert all(slot.bypass for slot in config.plugins.slots)
        panel["set_safe_mode"](False)
        assert [slot.bypass for slot in config.plugins.slots] == [False, True]

    def test_safe_mode_sits_above_the_chain_list(self, root: tk.Tk) -> None:
        config = StageConfig(plugins=PluginChain((_slot("Alpha"),)))
        panel = self._build(root, config)
        panel["toggle"]()
        widgets = _descendants(root)
        safe_at = next(
            i
            for i, widget in enumerate(widgets)
            if isinstance(widget, tk.Checkbutton)
            and str(widget.cget("text")) == "Safe mode"
        )
        list_at = widgets.index(panel["listbox"])
        bypass_at = next(
            i
            for i, widget in enumerate(widgets)
            if isinstance(widget, tk.Button) and str(widget.cget("text")) == "Bypass"
        )
        assert safe_at < list_at
        assert safe_at < bypass_at

    def test_safe_mode_keeps_its_record_across_a_settings_reload(
        self, root: tk.Tk
    ) -> None:
        """A reload writes the stored chain into the config; Safe mode survives it.

        Every other stage panel re-reads the config a reload just wrote, and the
        chain card is redrawn for the same reason.  A record keyed to row numbers
        would be lost or misapplied by that redraw, which would quietly let a
        plugin the user isolated back into the run.
        """
        config = StageConfig(
            plugins=PluginChain((_slot("Alpha"), _slot("Beta", bypass=True)))
        )
        stored = json.loads(refinery_settings.settings_text(config))
        panel = self._build(root, config)
        panel["set_safe_mode"](True)

        reloaded = refinery_settings._from_dict(stored)
        config.plugins = reloaded.plugins
        panel["refresh"]()

        assert config.plugins is not None
        assert all(slot.bypass for slot in config.plugins.slots), (
            "the reloaded chain must still be isolated while Safe mode is on"
        )
        panel["set_safe_mode"](False)
        assert [slot.bypass for slot in config.plugins.slots] == [False, True]

    def test_safe_mode_bypass_stays_on_while_it_is_enabled(self, root: tk.Tk) -> None:
        """A manual switch would contradict the mode, so the card says why."""
        config = StageConfig(plugins=PluginChain((_slot("Alpha"),)))
        panel = self._build(root, config)
        panel["set_safe_mode"](True)
        panel["listbox"].selection_set(0)
        panel["toggle_bypass"]()
        assert config.plugins is not None
        assert config.plugins.slots[0].bypass is True
        assert "turn it off" in panel["status"].get()

    def test_the_worker_caption_is_a_guide_link(self, root: tk.Tk) -> None:
        from audio_suite_shared.ui_common import GuideLink

        config = StageConfig(plugins=PluginChain((_slot("Alpha"),)))
        panel = self._build(root, config)
        panel["toggle"]()
        links = [
            widget
            for widget in _descendants(panel["frame"])
            if isinstance(widget, GuideLink)
        ]
        assert any(link.target_key == "audio_refinery.plugins.worker" for link in links)

    def test_the_empty_parameter_dialog_links_to_the_guide(self, root: tk.Tk) -> None:
        from audio_suite_shared.ui_common import GuideLink

        config = StageConfig(plugins=PluginChain((_slot("Alpha"),)))
        panel = self._build(root, config)
        panel["listbox"].selection_set(0)
        panel["parameters"]()
        dialogs = [
            widget for widget in _descendants(root) if isinstance(widget, tk.Toplevel)
        ]
        assert len(dialogs) == 1
        links = [
            widget
            for widget in _descendants(dialogs[0])
            if isinstance(widget, GuideLink)
        ]
        assert any(
            link.target_key == "audio_refinery.plugins.parameters" for link in links
        )


def _descendants(widget: tk.Misc) -> list[tk.Misc]:
    """Return every descendant widget of *widget*."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(_descendants(child))
    return found
