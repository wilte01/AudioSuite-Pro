# Changed in 3.8.0: new AST lock (WP-12 Part A) - every CLI read of a saved GUI
# preference must sit behind an explicit option; reads through dotted import
# chains and attribute chains are detected too.
# Changed in 4.1.0: W4-8 adds Duplicate Finder's saved-setting reads through
# resolve_run_settings, gated by all four explicit options.
# Changed in 4.1.0: W4-9 routes Library Statistics' saved mode, export and
# Camelot reads through resolve_run_settings, gated by the mode and explicit options.
# Changed in 4.1.0: W4-10 routes Artwork Extractor's saved name, force and
# scope reads through resolve_run_settings, gated by the explicit options.
# Changed in 4.1.0: W4-11 routes CUE Sheet Generator's saved sheet file, album
# title and album artist reads through resolve_run_settings, gated by the
# explicit options.
# Changed in 4.1.0: W4-14 adds ASX Playlist Extractor's saved-scope read.
# Changed in 4.1.0: W4-12 routes Pitch / Time's saved mode, rate and semitone
# reads through resolve_run_settings, gated by the two explicit options.
# Changed in 4.1.0: W4-7 adds Spectral Viewer's saved-setting reads through
# resolve_run_settings, gated by all seven explicit options.
# Changed in 4.1.0: W4-6 adds Waveform Editor's saved-setting reads.
# Changed in 4.1.0: W4-5 adds Stem Separator's saved-setting reads.
# Changed in 4.1.0: W4-4 adds Audio Joiner's five saved-setting reads.
# Changed in 4.1.0: W4-3 adds Tag Field Updater's saved-setting reads.
# Changed in 4.1.0: W4-2 adds Spectral Repair's seven saved-setting reads.
# Changed in 4.1.0: W4-1 adds Restoration's nine saved-setting reads.
# Changed in 4.1.0: W3-10 adds Genre Sync's saved-scope read.
# Changed in 4.1.0: W3-9 adds Tempo Analyzer's saved-scope read.
# Changed in 4.1.0: W3-8 adds Lyrics Manager's parallel and worker reads.
# Changed in 4.1.0: treats legacy-migration adopt_* helpers as writers rather
# than preference reads (parameter-consistency audit).
"""Lock every saved-preference read in a CLI module to an explicit option.

A headless run must let the caller state the choice a GUI window remembers.
The lock parses every tool CLI module (``*/cli.py``) and every shared CLI
command module (``audio_suite_shared/*_cli.py``), finds calls that read a
saved preference (a ``utils/config``, ``utils/prefs``, ``utils/tag_prefs``,
``utils/api_key`` or ``suite_config`` function), and fails unless the module
declares the option that lets a caller override that preference:

* ``load_kept_tags`` needs ``--keep-tags``;
* ``load_mbid_region`` needs ``--mbid-region`` and ``load_api_key`` needs
  ``--api-key``;
* the Lyrics Manager loaders need their matching ``--provider``,
  ``--request-timeout``, ``--skip-existing``, ``--plain-fallback`` and
  ``--recursive`` options;
* ``load_operation``, ``load_scheme``, ``load_preset``/``list_presets`` and
  ``load_settings`` need ``--operation``, ``--scheme``, ``--preset`` and
  ``--action``/``--specific-pattern``/``--various-pattern``;
* the Tag Field Updater readers need ``--action-group``, ``--list-action-groups``,
  ``--template`` or ``--list-templates`` as appropriate.

An accessor with no entry in ``PREFERENCE_FLAGS`` is a failure too, so a new
saved-preference read cannot be added without deciding which explicit flag
answers it.  The known readers are asserted by name and the synthetic cases
prove the lock fails on a missing option.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Accessor name -> option groups.  Each group is satisfied when the module
#: declares at least one of its flags; every group must be satisfied.
PREFERENCE_FLAGS: dict[str, tuple[tuple[str, ...], ...]] = {
    "load_kept_tags": (("--keep-tags",),),
    "load_mbid_region": (("--mbid-region",),),
    "load_api_key": (("--api-key",),),
    "load_provider": (("--provider",),),
    "load_request_timeout": (("--request-timeout",),),
    "load_skip_existing": (("--skip-existing", "--no-skip-existing"),),
    "load_plain_fallback": (("--plain-fallback", "--no-plain-fallback"),),
    "load_recursive": (("--recursive", "--no-recursive"),),
    "load_stages": (("--stages",),),
    "load_mode": (("--mode",),),
    "load_threshold": (("--threshold",),),
    "load_max_run": (("--max-run-ms",),),
    "load_crackle_ratio": (("--crackle-ratio",),),
    "load_crackle_max_ms": (("--crackle-max-ms",),),
    "load_wow_drift": (("--wow-drift-cents",),),
    "load_dereverb_rt60": (("--dereverb-rt60",),),
    "load_band": (("--band",),),
    "load_start": (("--start",),),
    "load_end": (("--end",),),
    "load_attenuation": (("--db",),),
    "load_method": (("--method",),),
    "load_n_fft": (("--n-fft",),),
    "load_parallel": (("--parallel", "--no-parallel"),),
    "load_workers": (("--workers",),),
    "load_embed_size": (("--embed-size",),),
    "load_min_dimension": (("--min-dimension",),),
    "load_match_threshold": (("--match-threshold",),),
    "load_purge": (("--purge", "--no-purge"),),
    "load_operation": (("--operation", "--op"),),
    "load_scheme": (("--scheme",),),
    "load_preset": (("--preset",),),
    "list_presets": (("--preset",),),
    "load_settings": (
        ("--action",),
        ("--specific-pattern",),
        ("--various-pattern",),
    ),
    "load_action_groups": (("--list-action-groups", "--action-group"),),
    "load_rule_templates": (("--list-templates", "--template"),),
    "get_rule_template": (("--template",),),
    "get_action_group": (("--action-group",),),
    "load_selected_template": (("--template",),),
    "load_selected_group": (("--action-group",),),
    "load_filename_mode": (("--pattern", "--action-group"),),
    "load_patterns": (("--pattern",),),
    "load_only_fill_blanks": (("--only-fill-blanks", "--overwrite"),),
    "load_order": (("--order",),),
    "load_output": (("--output",),),
    "load_gap_ms": (("--gap-ms",),),
    "load_crossfade_ms": (("--crossfade-ms",),),
    "load_copy": (("--copy", "--no-copy"),),
    "load_output_dir": (("--output-dir",),),
    "load_db_range": (("--db-range",),),
    "load_cmap": (("--cmap",),),
    "resolve_run_settings": (
        ("--output-dir",),
        ("--start",),
        ("--end",),
        ("--max-freq",),
        ("--db-range",),
        ("--n-fft",),
        ("--cmap",),
    ),
    "load_start_s": (("--start",),),
    "load_end_s": (("--end",),),
    "load_max_freq": (("--max-freq",),),
    "load_format": (("--format",),),
    "load_bit_depth": (("--bit-depth",),),
    "load_sample_rate": (("--sample-rate",),),
    "load_model": (("--model",),),
    "load_device": (("--device",),),
    "load_two_stem": (("--two-stem", "--no-two-stem"),),
    "load_stems": (("--stems",),),
    "load_mix": (("--mix", "--no-mix"),),
    "load_edits": (("--edit",),),
    "load_in_place": (("--in-place", "--no-in-place"),),
    "load_camelot": (("--camelot", "--no-camelot"),),
    "load_export_csv": (("--export-csv",),),
    "load_export_json": (("--export-json",),),
}

#: Module-specific requirements for accessors whose name is shared by more
#: than one tool.  Checked before ``PREFERENCE_FLAGS`` so each CLI must declare
#: its own explicit options.
MODULE_PREFERENCE_FLAGS: dict[tuple[str, str], tuple[tuple[str, ...], ...]] = {
    ("duplicate_finder/cli.py", "resolve_run_settings"): (
        ("--threshold",),
        ("--quarantine-dir",),
        ("--on-duplicate",),
        ("--exact",),
    ),
    ("library_stats/cli.py", "resolve_run_settings"): (
        ("--incremental", "--full", "--refresh"),
        ("--export-csv",),
        ("--export-json",),
        ("--camelot", "--no-camelot"),
    ),
    ("artwork_extractor/cli.py", "resolve_run_settings"): (
        ("--name",),
        ("--force", "--no-force"),
        ("--recursive", "--no-recursive"),
    ),
    ("cue_sheet/cli.py", "resolve_run_settings"): (
        ("--output",),
        ("--title",),
        ("--artist",),
    ),
    ("pitch_time/cli.py", "resolve_run_settings"): (
        ("--rate",),
        ("--semitones",),
    ),
}

#: Shared cli_base decorators that add option flags without a literal
#: ``click.option`` call in the module.
_SHARED_OPTION_FLAGS: dict[str, tuple[str, ...]] = {
    "_opt_recursive": ("--recursive", "--no-recursive"),
}

#: Module path endings that mark a saved-preference module.
_PREF_MODULE_SUFFIXES = (
    "utils.config",
    "utils.prefs",
    "utils.api_key",
    "utils.tag_prefs",
    "suite_config",
)

#: The reader names on an imported preference module that are writers, not
#: saved-preference reads the CLI must expose a flag for.  ``adopt_*`` helpers
#: migrate an old stored value in place and return no preference.
_WRITER_PREFIXES = ("save_", "delete_", "adopt_")


def _normalise_module(module: str | None) -> str:
    """Return *module* without leading relative-import dots."""
    return (module or "").lstrip(".")


def _is_pref_module(module: str | None) -> bool:
    """Return ``True`` when *module* is a saved-preference module path."""
    normalised = _normalise_module(module)
    if not normalised:
        return False
    return any(
        normalised == suffix or normalised.endswith("." + suffix)
        for suffix in _PREF_MODULE_SUFFIXES
    )


def _collect_preference_imports(
    tree: ast.AST,
) -> tuple[dict[str, str], dict[str, str]]:
    """Return the local bindings for preference modules and loader functions.

    Handles ``from .utils import tag_prefs``, ``from . import utils``,
    ``import pkg.utils.tag_prefs`` (with or without an alias) and direct
    loader imports such as ``from .utils.tag_prefs import load_kept_tags``.

    Args:
        tree: Parsed module AST.

    Returns:
        ``(module_bindings, function_bindings)``: maps a local name to the
        dotted module path it refers to, and a local name to the accessor
        imported from a preference module (the original name when aliased).
    """
    modules: dict[str, str] = {}
    functions: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    modules[alias.asname] = alias.name
                else:
                    root = alias.name.split(".")[0]
                    modules[root] = root
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            for alias in node.names:
                if alias.name == "*":
                    continue
                local = alias.asname or alias.name
                candidate = f"{base}.{alias.name}" if base else alias.name
                if _is_pref_module(base):
                    functions[local] = alias.name
                else:
                    modules[local] = candidate
    return modules, functions


def _call_accessor(
    func: ast.expr,
    modules: dict[str, str],
    functions: dict[str, str],
) -> str | None:
    """Return the saved-preference accessor *func* calls, if any."""
    if isinstance(func, ast.Name):
        return functions.get(func.id)
    if not isinstance(func, ast.Attribute):
        return None
    attrs: list[str] = []
    current: ast.expr = func
    while isinstance(current, ast.Attribute):
        attrs.append(current.attr)
        current = current.value
    if not isinstance(current, ast.Name):
        return None
    attrs.reverse()
    base = modules.get(current.id)
    if base is None:
        return None
    module_path = ".".join([base, *attrs[:-1]])
    if not _is_pref_module(module_path):
        return None
    return attrs[-1]


def find_preference_reads(source: str, name: str = "<string>") -> list[str]:
    """Return the saved-preference accessors *source* reads, sorted.

    Args:
        source: Python module source.
        name: Filename for syntax-error messages.

    Returns:
        Accessor names called on a preference module or imported from one.
        ``save_*``, ``delete_*`` and ``adopt_*`` migration writers are excluded.
    """
    tree = ast.parse(source, filename=name)
    modules, functions = _collect_preference_imports(tree)
    reads: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        accessor = _call_accessor(node.func, modules, functions)
        if accessor is None or accessor.startswith(_WRITER_PREFIXES):
            continue
        reads.add(accessor)
    return sorted(reads)


def declared_option_flags(source: str, name: str = "<string>") -> set[str]:
    """Return the long option flags *source* declares.

    Reads ``@click.option("--flag", ...)`` declarations, including both sides
    of a ``--flag/--no-flag`` pair, and the shared option decorators listed in
    ``_SHARED_OPTION_FLAGS``.

    Args:
        source: Python module source.
        name: Filename for syntax-error messages.

    Returns:
        The declared long flags, e.g. ``{"--keep-tags", "--dry", "--live"}``.
    """
    tree = ast.parse(source, filename=name)
    flags: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            is_click_option = (
                isinstance(func, ast.Attribute)
                and func.attr == "option"
                and isinstance(func.value, ast.Name)
                and func.value.id == "click"
            )
            if not is_click_option:
                continue
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    for part in arg.value.split("/"):
                        flag = part.strip()
                        if flag.startswith("--"):
                            flags.add(flag)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in node.decorator_list:
                target = (
                    decorator.func if isinstance(decorator, ast.Call) else decorator
                )
                if isinstance(target, ast.Name) and target.id in _SHARED_OPTION_FLAGS:
                    flags.update(_SHARED_OPTION_FLAGS[target.id])
    return flags


def lock_violations_for_source(source: str, name: str = "<string>") -> list[str]:
    """Return every preference-read lock violation in one module source.

    Args:
        source: Python module source.
        name: Name to show in violation messages.

    Returns:
        One message per unmapped reader or missing explicit option.
    """
    flags = declared_option_flags(source, name)
    violations: list[str] = []
    for accessor in find_preference_reads(source, name):
        requirements = MODULE_PREFERENCE_FLAGS.get(
            (name, accessor), PREFERENCE_FLAGS.get(accessor)
        )
        if requirements is None:
            violations.append(
                f"{name}: reads saved preference {accessor!r} with no flag map; "
                "add an explicit option and register the accessor in "
                "PREFERENCE_FLAGS"
            )
            continue
        for options in requirements:
            if not any(flag in flags for flag in options):
                wanted = " or ".join(options)
                violations.append(
                    f"{name}: reads saved preference {accessor!r} but declares "
                    f"no {wanted} option"
                )
    return violations


def cli_module_paths(root: Path) -> list[Path]:
    """Return the CLI modules the lock scans, sorted.

    Args:
        root: Repository root.

    Returns:
        Every ``*/cli.py`` and ``audio_suite_shared/*_cli.py`` file.
    """
    paths = {path for path in root.glob("*/cli.py") if path.is_file()}
    paths.update(
        path for path in root.glob("audio_suite_shared/*_cli.py") if path.is_file()
    )
    return sorted(paths)


def scan_cli_modules(root: Path) -> tuple[list[tuple[str, str]], list[str]]:
    """Scan every CLI module under *root*.

    Args:
        root: Repository root.

    Returns:
        ``(reads, violations)`` where reads are ``(relative path, accessor)``
        pairs and violations are the lock failures.
    """
    reads: list[tuple[str, str]] = []
    violations: list[str] = []
    for path in cli_module_paths(root):
        relative = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8")
        for accessor in find_preference_reads(source, relative):
            reads.append((relative, accessor))
        violations.extend(lock_violations_for_source(source, relative))
    return reads, violations


#: The saved-preference reads the tree is known to contain, asserted so a
#: broken detector cannot pass the lock vacuously.
KNOWN_READERS: frozenset[tuple[str, str]] = frozenset(
    {
        ("audio_fingerprinter/cli.py", "load_api_key"),
        ("audio_fingerprinter/cli.py", "load_mbid_region"),
        ("artwork_extractor/cli.py", "resolve_run_settings"),
        ("asx_extractor/cli.py", "load_recursive"),
        ("cue_sheet/cli.py", "resolve_run_settings"),
        ("pitch_time/cli.py", "resolve_run_settings"),
        ("audio_joiner/cli.py", "load_copy"),
        ("audio_joiner/cli.py", "load_crossfade_ms"),
        ("audio_joiner/cli.py", "load_gap_ms"),
        ("audio_joiner/cli.py", "load_order"),
        ("audio_joiner/cli.py", "load_output"),
        ("channel_tools/cli.py", "load_operation"),
        ("duplicate_finder/cli.py", "resolve_run_settings"),
        ("file_reorganizer/cli.py", "load_settings"),
        ("genre_sync/cli.py", "load_recursive"),
        ("library_stats/cli.py", "resolve_run_settings"),
        ("restoration/cli.py", "load_crackle_max_ms"),
        ("restoration/cli.py", "load_crackle_ratio"),
        ("restoration/cli.py", "load_dereverb_rt60"),
        ("restoration/cli.py", "load_max_run"),
        ("restoration/cli.py", "load_mode"),
        ("restoration/cli.py", "load_recursive"),
        ("restoration/cli.py", "load_stages"),
        ("restoration/cli.py", "load_threshold"),
        ("restoration/cli.py", "load_wow_drift"),
        ("spectral_repair/cli.py", "load_attenuation"),
        ("spectral_repair/cli.py", "load_band"),
        ("spectral_repair/cli.py", "load_end"),
        ("spectral_repair/cli.py", "load_method"),
        ("spectral_repair/cli.py", "load_n_fft"),
        ("spectral_repair/cli.py", "load_operation"),
        ("spectral_repair/cli.py", "load_start"),
        ("spectral_viewer/cli.py", "resolve_run_settings"),
        ("lyrics_manager/cli.py", "load_plain_fallback"),
        ("lyrics_manager/cli.py", "load_provider"),
        ("lyrics_manager/cli.py", "load_recursive"),
        ("lyrics_manager/cli.py", "load_parallel"),
        ("lyrics_manager/cli.py", "load_workers"),
        ("lyrics_manager/cli.py", "load_request_timeout"),
        ("lyrics_manager/cli.py", "load_skip_existing"),
        ("metadata_scrubber/cli.py", "load_kept_tags"),
        ("music_format_converter/cli.py", "list_presets"),
        ("music_format_converter/cli.py", "load_preset"),
        ("tag_field_updater/cli.py", "get_action_group"),
        ("tag_field_updater/cli.py", "get_rule_template"),
        ("tag_field_updater/cli.py", "load_action_groups"),
        ("tag_field_updater/cli.py", "load_filename_mode"),
        ("tag_field_updater/cli.py", "load_only_fill_blanks"),
        ("tag_field_updater/cli.py", "load_patterns"),
        ("tag_field_updater/cli.py", "load_rule_templates"),
        ("tag_field_updater/cli.py", "load_selected_template"),
        ("tempo_analyzer/cli.py", "load_recursive"),
        ("tempo_analyzer/cli.py", "load_scheme"),
        ("stem_separator/cli.py", "load_bit_depth"),
        ("stem_separator/cli.py", "load_device"),
        ("stem_separator/cli.py", "load_format"),
        ("stem_separator/cli.py", "load_mix"),
        ("stem_separator/cli.py", "load_model"),
        ("stem_separator/cli.py", "load_output_dir"),
        ("stem_separator/cli.py", "load_recursive"),
        ("stem_separator/cli.py", "load_sample_rate"),
        ("stem_separator/cli.py", "load_stems"),
        ("stem_separator/cli.py", "load_two_stem"),
        ("waveform_editor/cli.py", "load_format"),
        ("waveform_editor/cli.py", "load_in_place"),
        ("waveform_editor/cli.py", "load_output_dir"),
    }
)


class TestRepositoryLock:
    def test_every_cli_preference_read_has_an_explicit_option(self) -> None:
        reads, violations = scan_cli_modules(ROOT)

        assert violations == [], (
            "a CLI module reads a saved GUI preference without an explicit "
            "option:\n  " + "\n  ".join(violations)
        )
        assert reads, "the scan found no saved-preference reads - vacuous lock"

    def test_the_known_readers_are_still_found(self) -> None:
        reads, _violations = scan_cli_modules(ROOT)

        assert KNOWN_READERS <= set(reads)
        assert {accessor for _module, accessor in reads} <= set(PREFERENCE_FLAGS)

    def test_module_specific_flags_override_the_global_map(self) -> None:
        source = (
            "from duplicate_finder.utils import config as prefs\r\n"
            "@click.command()\r\n"
            "@click.option('--threshold')\r\n"
            "@click.option('--quarantine-dir')\r\n"
            "@click.option('--on-duplicate')\r\n"
            "@click.option('--exact')\r\n"
            "def main(threshold, quarantine_dir, on_duplicate, exact):\r\n"
            "    prefs.resolve_run_settings({}, set())\r\n"
        )
        assert lock_violations_for_source(source, "duplicate_finder/cli.py") == []
        partial = source.replace("@click.option('--exact')\r\n", "")
        violations = lock_violations_for_source(partial, "duplicate_finder/cli.py")
        assert violations == [
            "duplicate_finder/cli.py: reads saved preference "
            "'resolve_run_settings' but declares no --exact option"
        ]

    def test_the_scanned_module_set_includes_tool_and_shared_cli_modules(self) -> None:
        relative = {
            path.relative_to(ROOT).as_posix() for path in cli_module_paths(ROOT)
        }

        assert "metadata_scrubber/cli.py" in relative
        assert "duplicate_finder/cli.py" in relative
        assert "cue_sheet/cli.py" in relative
        assert "pitch_time/cli.py" in relative
        assert len(relative) >= 30


class TestSyntheticModules:
    def test_a_reader_without_its_flag_is_a_violation(self) -> None:
        source = (
            "from .utils import tag_prefs\n"
            "def scrub():\n"
            "    return tag_prefs.load_kept_tags()\n"
        )

        violations = lock_violations_for_source(source, "demo/cli.py")

        assert len(violations) == 1
        assert "load_kept_tags" in violations[0]
        assert "--keep-tags" in violations[0]

    def test_adding_the_flag_satisfies_the_lock(self) -> None:
        source = (
            "import click\n"
            "from .utils import tag_prefs\n"
            "@click.command()\n"
            '@click.option("--keep-tags", default=None)\n'
            "def scrub(keep_tags):\n"
            "    return tag_prefs.load_kept_tags()\n"
        )

        assert lock_violations_for_source(source, "demo/cli.py") == []

    def test_an_unmapped_reader_fails_even_with_options(self) -> None:
        source = (
            "import click\n"
            "from .utils import prefs\n"
            "@click.command()\n"
            '@click.option("--dry/--live", default=False)\n'
            "def run(dry):\n"
            "    return prefs.load_a_new_preference()\n"
        )

        violations = lock_violations_for_source(source, "demo/cli.py")

        assert len(violations) == 1
        assert "load_a_new_preference" in violations[0]
        assert "PREFERENCE_FLAGS" in violations[0]

    def test_legacy_migration_writers_are_ignored(self) -> None:
        source = (
            "from .utils import api_key\n"
            "def run():\n"
            "    api_key.adopt_legacy_card_key()\n"
        )

        assert lock_violations_for_source(source, "demo/cli.py") == []

    def test_directly_imported_loaders_are_checked(self) -> None:
        source = (
            "from audio_suite_shared.suite_config import list_presets, load_preset\n"
            "def convert():\n"
            "    return list_presets('tool'), load_preset('tool', 'x')\n"
        )

        violations = lock_violations_for_source(source, "demo/cli.py")

        assert len(violations) == 2
        assert any("list_presets" in message for message in violations)
        assert any("load_preset" in message for message in violations)

    def test_a_shared_option_decorator_counts_as_the_flag(self) -> None:
        source = (
            "from audio_suite_shared.cli_base import _opt_recursive\n"
            "from .utils import config as prefs\n"
            "@_opt_recursive\n"
            "def run(recursive):\n"
            "    return prefs.load_recursive()\n"
        )

        assert lock_violations_for_source(source, "demo/cli.py") == []

    def test_a_dual_flag_satisfies_a_boolean_preference(self) -> None:
        source = (
            "import click\n"
            "from .utils import config as prefs\n"
            '@click.option("--skip-existing/--no-skip-existing", default=True)\n'
            "def run(skip_existing):\n"
            "    return prefs.load_skip_existing()\n"
        )

        assert lock_violations_for_source(source, "demo/cli.py") == []

    def test_load_settings_needs_each_saved_field_flag(self) -> None:
        source = (
            "import click\n"
            "from .utils.config import load_settings\n"
            '@click.option("--action", default=None)\n'
            "def reorganize(action):\n"
            "    return load_settings()\n"
        )

        violations = lock_violations_for_source(source, "demo/cli.py")

        assert len(violations) == 2
        assert any("--specific-pattern" in message for message in violations)
        assert any("--various-pattern" in message for message in violations)

    def test_tag_field_updater_any_of_groups(self) -> None:
        source = (
            "import click\n"
            "from tag_field_updater.utils import config as action_config\n"
            '@click.option("--action-group", default=None)\n'
            "def run(action_group):\n"
            "    return action_config.load_action_groups()\n"
        )

        assert lock_violations_for_source(source, "demo/cli.py") == []

    def test_writers_and_non_preference_calls_are_ignored(self) -> None:
        source = (
            "import click\n"
            "from .utils import config as prefs\n"
            "from .core.providers import get_provider_names\n"
            "def run():\n"
            "    ctx = click.get_current_context()\n"
            "    prefs.save_operation('mono')\n"
            "    prefs.delete_saved_thing()\n"
            "    return ctx.get_parameter_source('x'), get_provider_names()\n"
        )

        assert find_preference_reads(source, "demo/cli.py") == []
        assert lock_violations_for_source(source, "demo/cli.py") == []

    def test_a_dotted_import_chain_is_detected(self) -> None:
        source = (
            "import metadata_scrubber.utils.tag_prefs\n"
            "def scrub():\n"
            "    return metadata_scrubber.utils.tag_prefs.load_kept_tags()\n"
        )

        violations = lock_violations_for_source(source, "demo/cli.py")

        assert len(violations) == 1
        assert "load_kept_tags" in violations[0]
        assert "--keep-tags" in violations[0]

    def test_from_package_import_then_attribute_chain_is_detected(self) -> None:
        source = (
            "from metadata_scrubber import utils\n"
            "def scrub():\n"
            "    return utils.tag_prefs.load_kept_tags()\n"
        )

        violations = lock_violations_for_source(source, "demo/cli.py")

        assert len(violations) == 1
        assert "load_kept_tags" in violations[0]

    def test_from_relative_package_import_then_attribute_chain_is_detected(
        self,
    ) -> None:
        source = (
            "from . import utils\n"
            "def scrub():\n"
            "    return utils.tag_prefs.load_kept_tags()\n"
        )

        violations = lock_violations_for_source(source, "demo/cli.py")

        assert len(violations) == 1
        assert "--keep-tags" in violations[0]

    def test_an_aliased_loader_keeps_its_real_accessor_name(self) -> None:
        source = (
            "from .utils.tag_prefs import load_kept_tags as saved_tags\n"
            "def scrub():\n"
            "    return saved_tags()\n"
        )

        assert find_preference_reads(source, "demo/cli.py") == ["load_kept_tags"]
        violations = lock_violations_for_source(source, "demo/cli.py")
        assert len(violations) == 1
        assert "--keep-tags" in violations[0]
