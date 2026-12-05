"""REC-5's parity proof: the recursive analyser run and the batch tagger agree.

Changed in 3.2.0: Mood Analyzer gained the shared recursive scan (REC-2), which
leaves the standalone Mood Analysis Batch Tagger differing only in directory
traversal - its engine imports ``mood_analyzer.core.file_processor._analyse_file``
and writes the same three tags.  This is the test that has to stay green before
the batch tool can be retired: it runs both shipped commands over one copied
multi-folder tree and reads the tags back off disk, so a divergence in the
written metadata fails here rather than in a user's library.
"""

from __future__ import annotations

import json
import shutil
import wave
from pathlib import Path

import numpy as np
from click.testing import CliRunner, Result

import mood_analysis_batch_tagger.cli  # noqa: F401

# Importing each CLI module executes its command decorator, which registers the
# command on the shared group the runner invokes.
import mood_analyzer.cli  # noqa: F401
from audio_suite_shared.cli_base import cli
from audio_suite_shared.tag_handler_factory import TagHandlerFactory

_SR = 22_050
_SECONDS = 3.0
_DURATION = "30"

#: Relative path -> (frequency, amplitude): three folders plus a loose root file.
_TREE: dict[str, tuple[float, float]] = {
    "alpha/01_open.wav": (220.0, 0.30),
    "alpha/02_close.wav": (330.0, 0.12),
    "beta/bass/03_deep.wav": (110.0, 0.40),
    "04_root.wav": (440.0, 0.20),
}


def _write_tree(root: Path) -> Path:
    """Write one real, decodable mono 16-bit WAV tone per ``_TREE`` entry."""
    for relative, (frequency, amplitude) in _TREE.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        times = np.arange(int(_SR * _SECONDS), dtype=np.float64) / _SR
        samples = (
            amplitude * np.sin(2.0 * np.pi * frequency * times) * 32767.0
        ).astype("<i2")
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(_SR)
            handle.writeframes(samples.tobytes())
    return root


def _tags(path: Path) -> tuple[str | None, str | None, str | None]:
    """Read mood, confidence and energy from the file the run wrote.

    A fresh handler is what a consumer sees.  There is no dedicated confidence
    reader, so it comes through the custom-field accessor - ``MOOD_CONFIDENCE``
    on the ID3-backed containers, ``MOODCONFIDENCE`` on Vorbis/APEv2.
    """
    handler = TagHandlerFactory.get_handler(str(path))
    confidence = handler.read_custom_field("MOOD_CONFIDENCE")
    if confidence is None:
        confidence = handler.read_custom_field("MOODCONFIDENCE")
    return handler.read_mood(), confidence, handler.read_energy()


def _run(runner: CliRunner, command: str, tree: Path, *scope: str) -> dict[str, object]:
    """Invoke *command* over *tree* and return its ``--json`` document."""
    result: Result = runner.invoke(
        cli, [command, str(tree), *scope, "--duration", _DURATION, "--json"]
    )
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


class TestRecursiveMoodParity:
    def test_both_recursive_paths_write_the_same_three_tags(
        self, tmp_path: Path
    ) -> None:
        pristine = _write_tree(tmp_path / "pristine")
        analyser_tree = Path(shutil.copytree(pristine, tmp_path / "analyser"))
        batch_tree = Path(shutil.copytree(pristine, tmp_path / "batch"))
        runner = CliRunner()

        analyser = _run(runner, "mood-analyzer", analyser_tree, "--recursive")
        batch = _run(runner, "mood-analysis-batch", batch_tree)

        for payload in (analyser, batch):
            assert payload["total"] == len(_TREE)
            assert payload["skipped"] == 0
            assert payload["errors"] == 0

        for relative in _TREE:
            analyser_tags = _tags(analyser_tree / relative)
            batch_tags = _tags(batch_tree / relative)
            assert None not in analyser_tags, (
                f"{relative} was not tagged by the recursive analyser run: "
                f"{analyser_tags}"
            )
            assert analyser_tags == batch_tags, (
                f"{relative} differs between the two mood paths: "
                f"analyser={analyser_tags} batch={batch_tags}"
            )
