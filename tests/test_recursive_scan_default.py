"""One recursive-scan default, locked on every surface (3.2.0, REC-6).

``DEFAULT_RECURSIVE_SCAN`` is a product default only while every surface that
offers "Include subfolders" reads it.  At today's value a literal ``value=False``
is indistinguishable from the constant, so a surface that stops reading it
drifts in silence - and Level C (flip the constant, §4.3 of the plan) is the
moment the drift starts to matter: the surface left behind keeps scanning one
level, and a single-spelling ``--recursive`` flag built from a ``True`` default
cannot be turned off at all.

Changed in 3.3.0: the set shrinks to ``cue_sheet`` - Album Art Sync gained its
own album grouping (Q-2's follow-up, ``PLAN_2026-12-06_3.3.0_album_grouping.md``)
and joins the driver-variable and command-parameter lists.
Changed in 4.1.0: BPM Analyzer's card scope reads its shared preference loader
instead of a direct constant (W3-5).

Three layers, the shape ``tests/test_analysis_duration.py`` already uses for the
key/mood window (D139/D140):

* runtime assertions where the object builds without a display - the two window
  argv dataclasses, their signatures, and the click parameters;
* source assertions for the Tk variables, which need a display to construct;
* one AST scan that refuses a new literal wherever it is written, so the rule
  outlives the surfaces ``REC-2`` has not written yet.

The album-scoped tools stay flat for a semantic reason, never by omission, so
they are frozen here with that reason: the day one of them gains a recursive
surface this file fails, and the entry has to be deleted deliberately.

Changed in 4.1.0: Channel Tools' scope preference now falls back to
``DEFAULT_RECURSIVE_SCAN`` through ``channel_tools.utils.config``, so its
AppState check moves from the direct-constant list to a loader check
(PLAN_2026-12-26_parameter_consistency.md CT-5).  Album Art Normalizer's
scope preference does the same through ``album_art_normalizer.utils.config``
(W2-4), Metadata Scrubber's through ``metadata_scrubber.utils.config``
(W3-1), ReplayGain Analyzer's through ``replaygain_analyzer.utils.config``
(W3-2), Album Genre Tagger's through
``album_genre_tagger.utils.config`` (W3-3), Album Art Sync's through
``album_art_sync.utils.config`` (W3-4), Key Detector's through
``key_detector.utils.config`` (W3-6), Mood Analyzer's through
``mood_analyzer.utils.config`` (W3-7), Lyrics Manager's through
``lyrics_manager.utils.config`` (W3-8), and Tempo Analyzer's through
``tempo_analyzer.utils.config`` (W3-9).
Changed in 4.1.0: Lyrics Manager and Tempo Analyzer join the loader lock
(W3-8, W3-9).
Changed in 4.1.0: Genre Sync moves from the direct-constant list to the
``genre_sync.utils.config`` loader (W3-10).
Changed in 4.1.0: Restoration moves from the direct-constant list to the
``restoration.utils.config`` loader (W4-1).
Changed in 4.1.0: Stem Separator moves from the direct-constant list to the
``stem_separator.utils.config`` loader (W4-5).
Changed in 4.1.0: Artwork Extractor moves from the direct-constant list and
its constructor default to the ``artwork_extractor.utils.config`` loader
(W4-10).
Changed in 4.1.0: ASX Playlist Extractor moves from the direct-constant list
and its constructor default to the ``asx_extractor.utils.config`` loader
(W4-14).
Changed in 3.2.0: new lock for the one recursive-scan default (REC-6).
Changed in 3.2.0: the BPM, Key and Tempo surfaces join the lock (REC-2).
Changed in 3.2.0: the Audio Refinery's scope joins the lock (REC-3).
Changed in 3.2.0: the Metadata Scrubber's surfaces join the lock (REC-4).
"""

from __future__ import annotations

import ast
import importlib
import inspect
from dataclasses import dataclass
from pathlib import Path

import click
import pytest

from artwork_extractor import cli as artwork_cli
from artwork_extractor.utils.cli_args import ArtworkArgs
from asx_extractor import cli as asx_cli
from asx_extractor.utils.cli_args import ASXExtractorArgs
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from master_driver.state.app_state import AppState

REPO_ROOT = Path(__file__).resolve().parent.parent

#: Top-level directories that hold no surface a user can meet: tests (a test may
#: build a literal on purpose), documentation, packaging, the plugin template,
#: developer utilities, and artefacts.
_NOT_SURFACES = frozenset(
    {
        "tests",
        "documentation",
        "packaging",
        "plugins",
        "utilities",
        "security",
        "sale",
        "logs",
        "build",
        "dist",
        "__pycache__",
        ".venv",
        "audiosuite_pro.egg-info",
    }
)

#: The two spellings a boolean pair uses; a lone ``--recursive`` cannot be turned
#: off once the default is ``True``.
_RECURSIVE_TOKENS = frozenset({"--recursive", "--no-recursive"})

#: Tools whose folder *is* one album, so a recursive scan would apply one
#: album's cover across a whole library.  ``cue_sheet`` refuses recursion by
#: design (2.6.0 D-18).  Album Genre Tagger and Album Art Sync both left this
#: set when their own grouping items landed: the second is Q-2's follow-up,
#: `PLAN_2026-12-06_3.3.0_album_grouping.md` (3.3.0).
ALBUM_SCOPED_TOOLS: dict[str, str] = {
    "cue_sheet": (
        "a sub-folder is a different cue sheet, so recursion is refused (2.6.0 D-18)"
    ),
}


@dataclass(frozen=True)
class _Surface:
    """One place the suite declares a recursive-scan default."""

    where: str
    line: int
    kind: str


def _target_name(node: ast.expr) -> str | None:
    """Return the assigned name of a target, without its receiver."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _is_recursive_name(name: str | None) -> bool:
    """True for ``recursive``, ``recursive_var``, ``artwork_recursive`` …"""
    return name is not None and "recursive" in name.lower()


def _statement(source: str, needle: str) -> str:
    """Return the logical statement of *source* that contains *needle*.

    A constant assigned inside a wrapped call sits on a continuation line, so a
    single-line search would read a half statement and report a false literal.
    """
    lines = source.splitlines()
    for index, line in enumerate(lines):
        if needle not in line:
            continue
        joined = [line]
        depth = line.count("(") - line.count(")")
        while depth > 0 and index + len(joined) < len(lines):
            following = lines[index + len(joined)]
            joined.append(following)
            depth += following.count("(") - following.count(")")
        return "\n".join(joined)
    return ""


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    """Return the value of *name* in *call*, or ``None``."""
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    return None


def _is_tk_variable(call: ast.Call) -> bool:
    """True for a ``tk.BooleanVar``/``StringVar`` construction."""
    return "Var" in ast.unparse(call.func)


def _spellings(call: ast.Call) -> list[str]:
    """Return the string literals a click/argparse call names itself with."""
    return [
        argument.value
        for argument in call.args
        if isinstance(argument, ast.Constant) and isinstance(argument.value, str)
    ]


def _scan_source(path: Path) -> tuple[list[_Surface], list[str]]:
    """Return the surfaces *path* declares, and every literal among them."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    where = path.relative_to(REPO_ROOT).as_posix()
    surfaces: list[_Surface] = []
    problems: list[str] = []

    for node in ast.walk(tree):
        # ``self.recursive_var = tk.BooleanVar(value=False)`` and its like,
        # including a conditional fallback such as ``x if x else tk.BooleanVar``.
        if isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            if value is None:
                continue
            names = [
                name
                for name in (_target_name(target) for target in targets)
                if _is_recursive_name(name)
            ]
            variables = [
                call
                for call in ast.walk(value)
                if isinstance(call, ast.Call) and _is_tk_variable(call)
            ]
            if not names or not variables:
                continue
            for name in names:
                surfaces.append(_Surface(where, node.lineno, f"tk variable {name}"))
            for call in variables:
                declared = _keyword(call, "value")
                if declared is not None and isinstance(declared, ast.Constant):
                    problems.append(
                        f"{where}:{call.lineno}: {names[0]} is built from the "
                        f"literal {ast.unparse(declared)}, not "
                        "DEFAULT_RECURSIVE_SCAN"
                    )

        # ``click.option("--recursive", …)`` / ``add_argument("--recursive", …)``.
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in {"option", "add_argument"}
        ):
            spelled = _spellings(node)
            if not any("--recursive" in token for token in spelled):
                continue
            kind = node.func.attr
            surfaces.append(_Surface(where, node.lineno, f"{kind}(--recursive)"))
            declared = _keyword(node, "default")
            if declared is not None and isinstance(declared, ast.Constant):
                problems.append(
                    f"{where}:{node.lineno}: --recursive defaults to the "
                    f"literal {ast.unparse(declared)}, not "
                    "DEFAULT_RECURSIVE_SCAN"
                )
            if kind == "option" and not any(
                "--no-recursive" in token for token in spelled
            ):
                problems.append(
                    f"{where}:{node.lineno}: a lone --recursive cannot be "
                    "turned off when the default is on; declare the "
                    "--recursive/--no-recursive pair"
                )

        # ``("--recursive", "--no-recursive", False)`` in a flag-pair table.
        if isinstance(node, ast.Tuple):
            elements = [
                element for element in node.elts if isinstance(element, ast.Constant)
            ]
            if any(
                isinstance(element.value, str)
                and element.value.startswith("--recursive")
                for element in elements
            ):
                surfaces.append(_Surface(where, node.lineno, "flag-pair table"))
                if any(isinstance(element.value, bool) for element in elements):
                    problems.append(
                        f"{where}:{node.lineno}: the --recursive flag pair "
                        "declares a literal default, not DEFAULT_RECURSIVE_SCAN"
                    )

    return surfaces, problems


def _scanned_files() -> list[Path]:
    """Return every shipped ``.py`` the AST scan reads."""
    files: list[Path] = []
    for package in sorted(REPO_ROOT.iterdir()):
        if not package.is_dir() or package.name in _NOT_SURFACES:
            continue
        files.extend(
            path
            for path in sorted(package.rglob("*.py"))
            if "__pycache__" not in path.parts
        )
    return files


def _surfaces_in(directory: Path) -> list[_Surface]:
    """Return the recursive surfaces a tool package declares."""
    found: list[_Surface] = []
    for path in sorted(directory.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        surfaces, _ = _scan_source(path)
        found.extend(surfaces)
    return found


def _recursive_param(command: object) -> click.Option:
    """Return the ``recursive`` parameter of a click command."""
    params = getattr(command, "params")
    found = [param for param in params if getattr(param, "name", None) == "recursive"]
    assert len(found) == 1, f"{command!r} declares {len(found)} recursive options"
    return found[0]


class TestTheConstant:
    """The value, and that it stays the one a flip can move."""

    def test_it_is_a_boolean(self) -> None:
        assert isinstance(DEFAULT_RECURSIVE_SCAN, bool), (
            "DEFAULT_RECURSIVE_SCAN must stay a bool so Level C stays one edit "
            "(PLAN_2026-11-11_3.2.0 §4.3)"
        )


class TestEverySurfaceFollowsIt:
    """Each default a user can meet resolves to the shared constant."""

    def test_the_window_argv_dataclasses_default_to_it(self) -> None:
        assert ArtworkArgs().recursive is DEFAULT_RECURSIVE_SCAN
        assert ASXExtractorArgs().recursive is DEFAULT_RECURSIVE_SCAN

    def test_the_asx_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from asx_extractor.core import parameters
        from asx_extractor.utils import config as asx_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert asx_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        assert parameters.RECURSIVE.default is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(asx_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        window_source = inspect.getsource(
            importlib.import_module("asx_extractor.app").ASXExtractorTool.__init__
        )
        assert "asx_config.load_recursive()" in window_source
        assert "recursive: bool | None = None" in window_source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "asx_recursive =",
        )
        assert "asx_config.load_recursive()" in statement

    def test_the_driver_variables_start_at_the_constant(self) -> None:
        source = inspect.getsource(AppState._init_tool_option_vars)
        for name in ("refinery_recursive",):
            statement = _statement(source, f"{name} =")
            assert statement, f"{name} is no longer created in _init_tool_option_vars"
            assert "DEFAULT_RECURSIVE_SCAN" in statement, (
                f"AppState.{name} is a literal again: {statement.strip()}"
            )

    def test_the_artwork_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from artwork_extractor.utils import config as artwork_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert artwork_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(artwork_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "artwork_recursive =",
        )
        assert "artwork_config.load_recursive()" in statement
        for attr, loader in (
            ("artwork_sidecar_name", "load_sidecar_name"),
            ("artwork_force", "load_force"),
        ):
            statement = _statement(
                inspect.getsource(AppState._init_tool_option_vars),
                f"{attr} =",
            )
            assert f"artwork_config.{loader}()" in statement

    def test_the_restoration_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from restoration.utils import config as restoration_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert restoration_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(restoration_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "restoration_recursive =",
        )
        assert "restoration_config.load_recursive()" in statement

    def test_the_stem_separator_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from stem_separator.utils import config as stem_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert stem_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        assert "parameters.RECURSIVE" in inspect.getsource(stem_config)
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "stem_recursive =",
        )
        assert "stem_separator_config.load_recursive()" in statement

    def test_the_channel_tools_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from channel_tools.utils import config as channel_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert channel_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(channel_config.load_recursive)
        assert "DEFAULT_RECURSIVE_SCAN" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "channel_tools_recursive =",
        )
        assert "channel_tools_config.load_recursive()" in statement

    def test_the_album_art_normalizer_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from album_art_normalizer.utils import config as art_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert art_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(art_config.load_recursive)
        assert "DEFAULT_RECURSIVE_SCAN" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "art_normalizer_recursive =",
        )
        assert "album_art_normalizer_config.load_recursive()" in statement

    def test_the_replaygain_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from replaygain_analyzer.utils import config as replaygain_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert replaygain_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(replaygain_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        statement = _statement(inspect.getsource(AppState.__init__), "rg_recursive =")
        assert "replaygain_config.load_recursive()" in statement
        statement = _statement(inspect.getsource(AppState.__init__), "rg_apply_gain =")
        assert "replaygain_config.load_apply_lossless_gain()" in statement

    def test_the_metadata_scrubber_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from metadata_scrubber.utils import config as scrubber_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert scrubber_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(scrubber_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "scrubber_recursive =",
        )
        assert "metadata_scrubber_config.load_recursive()" in statement

    def test_the_album_genre_scope_and_coverage_read_the_loaders_with_defaults(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from album_genre_tagger.utils import config as album_genre_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert album_genre_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        assert album_genre_config.load_min_coverage() == "50"
        recursive_source = inspect.getsource(album_genre_config.load_recursive)
        assert "parameters.RECURSIVE" in recursive_source
        coverage_source = inspect.getsource(album_genre_config.load_min_coverage)
        assert "parameters.MIN_COVERAGE" in coverage_source
        recursive_statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "album_genre_recursive =",
        )
        assert "album_genre_config.load_recursive()" in recursive_statement
        coverage_statement = _statement(
            inspect.getsource(AppState.__init__), "album_genre_coverage ="
        )
        assert "album_genre_config.load_min_coverage()" in coverage_statement

    def test_the_genre_sync_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from genre_sync.utils import config as genre_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert genre_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "genre_sync_recursive =",
        )
        assert "genre_sync_config.load_recursive()" in statement

    def test_the_album_art_sync_settings_read_the_loaders_with_defaults(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from album_art_sync.utils import config as album_art_sync_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert album_art_sync_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        assert album_art_sync_config.load_embed_size() == "800"
        assert album_art_sync_config.load_min_dimension() == "500"
        assert album_art_sync_config.load_match_threshold() == "0.85"
        assert album_art_sync_config.load_purge() is True
        recursive_source = inspect.getsource(album_art_sync_config.load_recursive)
        assert "parameters.RECURSIVE" in recursive_source
        for loader in (
            "load_embed_size",
            "load_min_dimension",
            "load_match_threshold",
        ):
            source = inspect.getsource(getattr(album_art_sync_config, loader))
            assert "parameters." in source
        recursive_statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "art_sync_recursive =",
        )
        assert "album_art_sync_config.load_recursive()" in recursive_statement
        for attr, loader in (
            ("art_res", "load_embed_size"),
            ("art_purge", "load_purge"),
            ("art_min_dim", "load_min_dimension"),
            ("art_match_threshold", "load_match_threshold"),
        ):
            statement = _statement(
                inspect.getsource(AppState.__init__),
                f"{attr} =",
            )
            assert f"album_art_sync_config.{loader}()" in statement

    def test_the_bpm_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from bpm_analyzer.utils import config as bpm_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert bpm_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(bpm_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "bpm_recursive =",
        )
        assert "bpm_config.load_recursive()" in statement
        for attr, loader in (
            ("bpm_range_min", "load_bpm_min"),
            ("bpm_range_max", "load_bpm_max"),
            ("bpm_duration", "load_duration"),
            ("bpm_parallel", "load_parallel"),
            ("bpm_workers", "load_workers"),
        ):
            statement = _statement(
                inspect.getsource(AppState.__init__),
                f"self.{attr} =",
            )
            assert f"bpm_config.{loader}()" in statement

    def test_the_key_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from key_detector.utils import config as key_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert key_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(key_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "key_recursive =",
        )
        assert "key_config.load_recursive()" in statement
        for attr, loader in (
            ("key_duration", "load_duration"),
            ("key_parallel", "load_parallel"),
            ("key_workers", "load_workers"),
        ):
            statement = _statement(
                inspect.getsource(AppState.__init__),
                f"self.{attr} =",
            )
            assert f"key_config.{loader}()" in statement

    def test_the_mood_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from mood_analyzer.utils import config as mood_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert mood_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(mood_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "mood_recursive =",
        )
        assert "mood_config.load_recursive()" in statement
        for attr, loader in (
            ("mood_duration", "load_duration"),
            ("mood_parallel", "load_parallel"),
            ("mood_workers", "load_workers"),
        ):
            statement = _statement(
                inspect.getsource(AppState.__init__),
                f"self.{attr} =",
            )
            assert f"mood_config.{loader}()" in statement

    def test_the_lyrics_scope_reads_the_loader_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from lyrics_manager.utils import config as lyrics_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert lyrics_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(lyrics_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "lyrics_recursive =",
        )
        assert "lyrics_config.load_recursive()" in statement
        for attr, loader in (
            ("lyrics_provider", "load_provider"),
            ("lyrics_request_timeout", "load_request_timeout"),
            ("lyrics_skip_existing", "load_skip_existing"),
            ("lyrics_plain_fallback", "load_plain_fallback"),
            ("lyrics_parallel", "load_parallel"),
            ("lyrics_workers", "load_workers"),
        ):
            statement = _statement(
                inspect.getsource(AppState.__init__),
                f"self.{attr} =",
            )
            assert f"lyrics_config.{loader}()" in statement

    def test_the_tempo_scope_and_scheme_read_the_loaders_with_the_default(
        self, tmp_path, monkeypatch
    ) -> None:
        import audio_suite_shared.suite_config as suite_config
        from tempo_analyzer.utils import config as tempo_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        assert tempo_config.load_recursive() is DEFAULT_RECURSIVE_SCAN
        source = inspect.getsource(tempo_config.load_recursive)
        assert "parameters.RECURSIVE" in source
        statement = _statement(
            inspect.getsource(AppState._init_tool_option_vars),
            "tempo_recursive =",
        )
        assert "tempo_config.load_recursive()" in statement
        statement = _statement(
            inspect.getsource(AppState.__init__),
            "self.tempo_scheme =",
        )
        assert "tempo_config.load_scheme()" in statement

    def test_the_refinery_window_and_tab_both_read_it(self) -> None:
        from audio_refinery.app import AudioRefineryApp
        from audio_refinery.ui import setup_tab

        window_source = inspect.getsource(AudioRefineryApp.__init__)
        assert "refinery_recursive" in window_source
        assert "DEFAULT_RECURSIVE_SCAN" in window_source
        tab_source = inspect.getsource(setup_tab.build)
        assert "value=DEFAULT_RECURSIVE_SCAN" in tab_source, (
            "the Refinery Setup tab invents its own scope fallback instead of "
            "reading the shared default"
        )

    def test_the_asx_setup_frame_falls_back_to_it(self) -> None:
        module = importlib.import_module("asx_extractor.ui.setup_tab")
        source = inspect.getsource(module._SetupFrame.__init__)
        assert "asx_config.load_recursive()" in source, (
            "the ASX Setup tab invents its own fallback instead of reading the "
            "shared saved scope"
        )
        assert "DEFAULT_RECURSIVE_SCAN" not in source
        assert "value=False" not in source
        assert "value=True" not in source
        assert "parameters.RECURSIVE.label" in inspect.getsource(module.build)

    @pytest.mark.parametrize("subcommand", ["extract", "report"])
    def test_the_artwork_commands_apply_it_and_can_be_turned_off(
        self, subcommand: str
    ) -> None:
        param = _recursive_param(artwork_cli.artwork_group.commands[subcommand])
        assert param.default is DEFAULT_RECURSIVE_SCAN
        assert param.secondary_opts == ["--no-recursive"], (
            "the artwork commands offer a single --recursive, which cannot be "
            "turned off on a machine whose default is on"
        )
        assert "--no-recursive" in " ".join(param.opts + param.secondary_opts)

    @pytest.mark.parametrize(
        ("module_name", "command_name"),
        [
            ("key_detector.cli", "key"),
            ("bpm_analyzer.cli", "bpm"),
            ("tempo_analyzer.cli", "tempo"),
            ("genre_sync.cli", "genre_sync"),
            ("stem_separator.cli", "stems"),
            ("audio_refinery.cli", "refine"),
            ("metadata_scrubber.cli", "scrub"),
            ("album_genre_tagger.cli", "album_genre"),
            ("album_art_sync.cli", "album_art"),
        ],
    )
    def test_the_other_analysis_commands_apply_it(
        self, module_name: str, command_name: str
    ) -> None:
        module = importlib.import_module(module_name)
        param = _recursive_param(getattr(module, command_name))
        assert param.default is DEFAULT_RECURSIVE_SCAN
        assert param.secondary_opts == ["--no-recursive"], (
            f"{command_name} offers a single --recursive, which cannot be "
            "turned off on a machine whose default is on"
        )

    def test_the_mood_command_applies_it_and_can_be_turned_off(self) -> None:
        from mood_analyzer.cli import mood_analyzer

        param = _recursive_param(mood_analyzer)
        assert param.default is DEFAULT_RECURSIVE_SCAN
        assert param.secondary_opts == ["--no-recursive"], (
            "mood-analyzer offers a single --recursive, which cannot be turned "
            "off on a machine whose default is on"
        )

    def test_the_asx_command_applies_it(self) -> None:
        param = _recursive_param(asx_cli.asx_extract)
        assert param.default is DEFAULT_RECURSIVE_SCAN
        assert param.secondary_opts == ["--no-recursive"]

    def test_the_asx_worker_defaults_to_it(self) -> None:
        default = (
            inspect.signature(asx_cli.run_cli_extraction)
            .parameters["recursive"]
            .default
        )
        assert default is DEFAULT_RECURSIVE_SCAN


class TestNoSurfaceDeclaresItLiterally:
    """The rule that has to outlive the surfaces written after REC-6."""

    def test_the_scan_sees_the_shipped_surfaces(self) -> None:
        files = _scanned_files()
        surfaces = [surface for path in files for surface in _scan_source(path)[0]]
        assert len(files) >= 900, (
            f"the scan read only {len(files)} shipped modules; a wrong root or "
            "a new exclude would make every assertion below vacuous"
        )
        assert len(surfaces) >= 9, (
            f"the scan found only {len(surfaces)} recursive surfaces; the "
            "suite declares more than that, so the rule is blind to one shape"
        )

    def test_no_surface_declares_a_literal(self) -> None:
        problems = [
            problem for path in _scanned_files() for problem in _scan_source(path)[1]
        ]
        assert not problems, "\n".join(problems)


class TestAlbumScopedExceptions:
    """Tools that stay flat by design, frozen with the reason each is flat."""

    def test_the_table_is_not_empty(self) -> None:
        assert ALBUM_SCOPED_TOOLS

    @pytest.mark.parametrize("tool", sorted(ALBUM_SCOPED_TOOLS))
    def test_each_entry_names_a_reason_and_a_real_package(self, tool: str) -> None:
        assert ALBUM_SCOPED_TOOLS[tool].strip()
        assert (REPO_ROOT / tool / "__init__.py").is_file()

    @pytest.mark.parametrize("tool", sorted(ALBUM_SCOPED_TOOLS))
    def test_each_exception_is_still_flat(self, tool: str) -> None:
        """The entry dies the day the tool grows a switch it never had."""
        surfaces = _surfaces_in(REPO_ROOT / tool)
        assert not surfaces, (
            f"{tool} is album-scoped and now offers {surfaces}; delete the "
            "exception entry deliberately, or move the tool into the declared "
            "list once Q-2 decides its mode"
        )
