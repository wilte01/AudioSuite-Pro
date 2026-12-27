# Changed in 4.1.0: W2-5 keeps the converter's shared delete wording source in
# core/parameters.py.
# Changed in 4.1.0: MD-34 caption source; UNDO target and ledger locks (3.5.1).
# Changed in 3.6.0: locks the Waveform Editor Quick Help target and window (WP-1).
"""Locks for guide section targets, moved text and the UI link keys.

Phase 1 of PLAN_2026-12-16_ui_explanations_to_guides.md adds a stable target
registry, one in-app section reader and a Guide link widget.  These locks keep
the registry honest: every target exists in the Markdown source and in the
rendered ``.docx`` (heading and optional anchor), every target key used by UI
code is registered, and every moved block is absent from its old source while
its replacement phrase is present in its guide section.

Changed in 3.5.1: new file - target, UI-key and moved-text ledger locks for
Phase 1 (PLAN_2026-12-16_ui_explanations_to_guides.md). Phase 3 adds the
Audio Refinery ledger rows and the G07 matplotlib coverage lock. Phase 4 adds
the analysis/inspection ledger rows, the grouped Target keys and the G04/G10
coverage locks. Phase 5 adds the repair, conversion, channel and file-handling
ledger rows and the G09/G11/G12 coverage locks. Phase 6 adds the Master Driver
shell and card ledger rows, the G13/G14 coverage locks and the run-order table
lock. Follow-up adds Quick Help locks for CD Ripper and the remaining
standalone windows. Phase 7 completes the 161-row ledger, adds the 13-entry
keep-list lock and enables the prose-creep guard over the touched UI modules.
"""

from __future__ import annotations

import ast
import csv
import re
from pathlib import Path

import pytest

from audio_suite_shared import platform_utils
from audio_suite_shared.guide_links import (
    GUIDE_TARGETS,
    GuideTarget,
    overview_target_key,
    quick_help_targets,
)
from audio_suite_shared.guide_viewer import normalize_text, read_docx

REPO_ROOT = Path(__file__).resolve().parent.parent
GUIDE_ROOT = REPO_ROOT / "documentation" / "user_guides" / "individual_programs"
LEDGER = REPO_ROOT / "tests" / "data" / "guide_text_moves.tsv"

#: The 13 kept inventory rows; their text must stay in the named UI module.
KEEP_LIST_TEXT: dict[str, tuple[str, str]] = {
    "AR-18": (
        "audio_refinery/ui/setup_tab.py",
        "matplotlib is not installed, so the response curve is unavailable.",
    ),
    "LS-02": (
        "library_stats/app.py",
        "matplotlib not installed.\nInstall with: pip install matplotlib",
    ),
    "MS-01": (
        "metadata_scrubber/ui/setup_tab.py",
        "No custom tags found.",
    ),
    "MFC-01": (
        "music_format_converter/ui/setup_tab.py",
        "⚠ FFmpeg not found! Please install FFmpeg to use this converter.",
    ),
    "MFC-05": (
        "music_format_converter/core/parameters.py",
        "⚠ Warning: Original files will be permanently deleted!",
    ),
    "SP-01": (
        "spectral_repair/ui/results_tab.py",
        "Open an audio file to begin.",
    ),
    "MD-25": (
        "master_driver/ui/cards/cd_ripper_card.py",
        "Note: Uses its own mode setting, not the Master Driver Mode option",
    ),
    "MD-34": (
        "file_reorganizer/core/parameters.py",
        "Required — a run copies or moves files into this folder. Choose a "
        "destination before you start the batch.",
    ),
    "MD-43": (
        "master_driver/ui/cards/stem_separator_card.py",
        "Required — each track gets its own subfolder here: vocals, drums, "
        "bass, other. At least one stem must be ticked.",
    ),
    "MD-52": (
        "master_driver/ui/cards/tag_field_updater_card.py",
        "A filename parse runs as a dry run until the Mode row is Live Update.",
    ),
}

#: Kept rows whose UI text is built or formatted at runtime.
KEEP_LIST_FRAGMENTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "MD-49": (
        "master_driver/ui/cards/plugin_card.py",
        (
            "Plugin card (generic): this tool ships no UI entry, so the ",
            "driver renders this one. Installed from {origin}.",
        ),
    ),
    "MD-50": (
        "master_driver/ui/cards/duplicate_finder_card.py",
        (
            "disposition_hint = add_wrapping_caption(",
            "LABELS[DEFAULT_DISPOSITION]",
            "disposition_hint.config(text=LABELS[canonical])",
        ),
    ),
    "MD-51": (
        "master_driver/ui/cards/channel_tools_card.py",
        (
            "rule_label = add_wrapping_caption",
            "rule_label.config(text=settings.rule)",
        ),
    ),
}
KEEP_LIST_IDS = frozenset(KEEP_LIST_TEXT) | frozenset(KEEP_LIST_FRAGMENTS)

#: Long validation captions that state a requirement, not an explanation.
VALIDATION_CAPTION_ALLOWLIST: tuple[str, ...] = (
    "Required when Tag from filenames is ticked — at least one filename pattern:",
)

PROGRAM_GUIDE_FILES = {
    program: filename for filename, program in platform_utils.guide_to_program.items()
}
HEADING_RE = re.compile(r"^(#{2,4})\s+(.+?)\s*$")
LIST_PREFIX_RE = re.compile(r"^\s*(?:-\s+|\d+\.\s+)")


def _guide_dir(program: str, guide_file: str) -> Path:
    return GUIDE_ROOT / program / guide_file


def _markdown_section(path: Path, heading: str) -> str | None:
    """Return the Markdown body under *heading* (same/higher heading ends it)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    collecting = False
    target_level = 0
    body: list[str] = []
    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            if collecting and level <= target_level:
                break
            if not collecting and normalize_text(title) == normalize_text(heading):
                collecting = True
                target_level = level
                continue
        elif collecting:
            body.append(line)
    return "\n".join(body) if collecting else None


def _plain_markdown(text: str) -> str:
    """Remove inline emphasis/code markers and normalise whitespace."""
    plain = text.replace("**", "").replace("`", "")
    return normalize_text(plain)


def _markdown_has_anchor(section_body: str, anchor: str) -> bool:
    wanted = normalize_text(anchor)
    for raw_line in section_body.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("|") or line.startswith("!["):
            continue
        line = LIST_PREFIX_RE.sub("", line)
        if _plain_markdown(line).startswith(wanted):
            return True
    return False


def _assert_guide_section(
    program: str,
    guide_file: str,
    heading: str,
    anchor: str = "",
    required_phrase: str = "",
) -> None:
    """Assert one target or phrase exists in both the Markdown and the docx."""
    md_path = _guide_dir(program, guide_file).with_suffix(".md")
    docx_path = _guide_dir(program, guide_file)
    assert md_path.is_file(), f"missing guide source: {md_path}"
    assert docx_path.is_file(), f"missing rendered guide: {docx_path}"

    markdown_body = _markdown_section(md_path, heading)
    assert markdown_body is not None, (
        f"{md_path.name}: heading {heading!r} was not found"
    )
    if anchor:
        assert _markdown_has_anchor(markdown_body, anchor), (
            f"{md_path.name} > {heading}: anchor {anchor!r} was not found"
        )
    if required_phrase:
        assert normalize_text(required_phrase) in _plain_markdown(markdown_body), (
            f"{md_path.name} > {heading}: required phrase is missing: "
            f"{required_phrase!r}"
        )

    result = read_docx(docx_path, heading, anchor)
    assert result.section is not None, f"{docx_path.name} > {heading}: {result.error}"
    if anchor:
        assert result.section.anchor_found, (
            f"{docx_path.name} > {heading}: docx anchor {anchor!r} was not found"
        )
    if required_phrase:
        docx_text = " ".join(
            [result.section.heading, *(block.text for block in result.section.blocks)]
        )
        assert normalize_text(required_phrase) in normalize_text(docx_text), (
            f"{docx_path.name} > {heading}: required phrase is missing in docx: "
            f"{required_phrase!r}"
        )


def _production_modules() -> list[Path]:
    excluded = {
        ".git",
        ".venv",
        "__pycache__",
        "build",
        "dist",
        "documentation",
        "tests",
        "utilities",
    }
    return [
        path
        for path in sorted(REPO_ROOT.rglob("*.py"))
        if not excluded & set(path.relative_to(REPO_ROOT).parts)
    ]


class TestGuideTargets:
    """Every registered target resolves to a real guide section."""

    def test_registry_is_not_empty_and_has_no_dead_guides(self) -> None:
        assert len(GUIDE_TARGETS) >= 100, (
            f"only {len(GUIDE_TARGETS)} targets found; the registry is incomplete"
        )
        known_files = set(platform_utils.guide_to_program)
        for target in GUIDE_TARGETS.values():
            assert target.guide_file in known_files, (
                f"{target.guide_file} is not in platform_utils.guide_to_program"
            )
            assert PROGRAM_GUIDE_FILES[target.guide] == target.guide_file

    @pytest.mark.parametrize("key", sorted(GUIDE_TARGETS))
    def test_target_exists_in_markdown_and_docx(self, key: str) -> None:
        target: GuideTarget = GUIDE_TARGETS[key]
        _assert_guide_section(
            target.guide,
            target.guide_file,
            target.heading,
            target.anchor,
        )

    def test_quick_help_targets_cover_the_34_guides(self) -> None:
        quick_keys = {key for key in GUIDE_TARGETS if ".quick." in key}
        assert quick_keys, "no Quick Help section targets were registered"
        referenced: set[str] = set()
        guides_with_links = 0
        for guide_file in platform_utils.guide_to_program:
            links = quick_help_targets(guide_file)
            if not links:
                continue
            guides_with_links += 1
            for _label, key in links:
                assert key in GUIDE_TARGETS
                referenced.add(key)
            has_overview = overview_target_key(guide_file) is not None
            assert (
                any(key.endswith(".overview") for _label, key in links) == has_overview
            ), guide_file
        # Changed in 3.6.0: the Waveform Editor guide joins the index (WP-1).
        assert guides_with_links == 34, (
            f"expected Quick Help links for 34 guides, got {guides_with_links}"
        )
        assert quick_keys <= referenced, (
            f"unreferenced Quick Help targets: {sorted(quick_keys - referenced)}"
        )

    def test_master_driver_undo_target(self) -> None:
        target = GUIDE_TARGETS["master_driver.undo"]
        assert target.guide == "master_driver"
        assert target.heading == "UNDO"
        assert target.anchor == "UNDO holds the Undo Tag Edits card"

    def test_cd_ripper_quick_help_sections(self) -> None:
        links = quick_help_targets("CD_Ripper_User_Guide.docx")
        assert [label for label, _key in links] == [
            "Overview",
            "Setup",
            "Rip Tab",
            "Results",
            "Troubleshooting",
        ]
        _assert_guide_section(
            "cd_ripper",
            "CD_Ripper_User_Guide.docx",
            "Quick Help",
            required_phrase=(
                "links to Overview, Setup, Rip Tab, Results and Troubleshooting"
            ),
        )

    def test_remaining_windows_quick_help_sections(self) -> None:
        cases = (
            (
                "master_driver",
                "Master_Driver_User_Guide.docx",
                "Quick Help",
                ["Setup", "Dry Run and Live Update", "Results", "Troubleshooting"],
            ),
            (
                "spectral_repair",
                "Spectral_Repair_User_Guide.docx",
                "Quick Help",
                ["Overview", "Setup", "Results", "Troubleshooting"],
            ),
            (
                "spectral_viewer",
                "Spectral_Viewer_User_Guide.docx",
                "Quick Help",
                ["Overview", "Setup", "Results", "Troubleshooting"],
            ),
            (
                "undo_tag_edits",
                "Undo_Tag_Edits_User_Guide.docx",
                "Buttons",
                ["Overview", "Setup", "Results", "Troubleshooting"],
            ),
            # Changed in 3.6.0: the Waveform Editor Quick Help target (WP-1).
            (
                "waveform_editor",
                "Waveform_Editor_User_Guide.docx",
                "Quick Help",
                ["Overview", "Setup", "Results", "Troubleshooting"],
            ),
        )
        for program, guide_file, heading, labels in cases:
            assert [label for label, _key in quick_help_targets(guide_file)] == labels
            phrase = f"links to {', '.join(labels[:-1])} and {labels[-1]}"
            _assert_guide_section(program, guide_file, heading, required_phrase=phrase)

    def test_master_driver_has_no_overview_target(self) -> None:
        assert overview_target_key("Master_Driver_User_Guide.docx") is None


class TestUiTargetKeys:
    """UI modules name registered keys and never construct a guide path."""

    @staticmethod
    def _scan() -> tuple[list[str], list[str], list[str]]:
        keys: list[str] = []
        inline_paths: list[str] = []
        bad_links: list[str] = []
        for path in _production_modules():
            relative = path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            path_candidates: list[str] = []
            uses_guide_api = False
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if "documentation/user_guides" in node.value:
                        path_candidates.append(relative)
                if not isinstance(node, ast.Call):
                    continue
                function = node.func
                name = (
                    function.id
                    if isinstance(function, ast.Name)
                    else function.attr
                    if isinstance(function, ast.Attribute)
                    else ""
                )
                if name in {"GuideLink", "CardGuideLink"}:
                    uses_guide_api = True
                    for keyword in node.keywords:
                        if keyword.arg in {"guide_file", "heading"}:
                            bad_links.append(relative)
                        if (
                            keyword.arg == "target_key"
                            and isinstance(keyword.value, ast.Constant)
                            and isinstance(keyword.value.value, str)
                        ):
                            keys.append(keyword.value.value)
                    if (
                        len(node.args) > 1
                        and isinstance(node.args[1], ast.Constant)
                        and isinstance(node.args[1].value, str)
                    ):
                        keys.append(node.args[1].value)
                for keyword in node.keywords:
                    if keyword.arg in {
                        "recursive_target",
                        "duration_target",
                        "parallel_target",
                        "help_target",
                    }:
                        uses_guide_api = True
                        if isinstance(keyword.value, ast.Constant) and isinstance(
                            keyword.value.value, str
                        ):
                            keys.append(keyword.value.value)
            if uses_guide_api:
                inline_paths.extend(path_candidates)
        return keys, inline_paths, bad_links

    def test_every_ui_target_key_is_registered(self) -> None:
        keys, inline_paths, bad_links = self._scan()
        assert len(keys) >= 13, f"only {len(keys)} UI target keys found; scan broken"
        unknown = sorted({key for key in keys if key not in GUIDE_TARGETS})
        assert not unknown, f"UI modules name unknown guide targets: {unknown}"
        assert not bad_links, (
            "GuideLink calls must not pass guide_file/heading inline: "
            f"{sorted(set(bad_links))}"
        )
        assert not inline_paths, (
            "UI modules construct a guide path outside platform_utils: "
            f"{sorted(set(inline_paths))}"
        )

    def test_every_shared_caption_target_is_passed_by_a_tool(self) -> None:
        keys, _inline, _bad = self._scan()
        expected = {
            key
            for key in GUIDE_TARGETS
            if key.endswith(".setup.recursive") or key.endswith(".setup.duration")
        }
        used = {
            key
            for key in keys
            if key.endswith(".setup.recursive") or key.endswith(".setup.duration")
        }
        assert expected, "no shared caption targets were registered"
        assert used == expected, (
            f"shared caption targets differ; missing={sorted(expected - used)}, "
            f"extra={sorted(used - expected)}"
        )

    def test_undo_window_uses_its_registered_target(self) -> None:
        keys, _inline, _bad = self._scan()
        assert "undo_tag_edits.what_can_be_undone" in keys


class TestMovedTextLedger:
    """Every moved block leaves its source and lands in the named guide section."""

    @staticmethod
    def _rows() -> list[dict[str, str]]:
        with LEDGER.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle, delimiter="\t")
            assert reader.fieldnames == [
                "id",
                "source",
                "removed_text",
                "guide",
                "guide_file",
                "heading",
                "anchor",
                "required_phrase",
            ]
            return list(reader)

    @staticmethod
    def _source_strings(path: Path) -> str:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        ]
        nodes.sort(key=lambda node: (node.lineno, node.col_offset))
        return " ".join(normalize_text(node.value) for node in nodes)

    def test_complete_161_row_ledger_is_present(self) -> None:
        rows = self._rows()
        ids = [row["id"] for row in rows]
        assert len(ids) == len(set(ids)), "duplicate ledger ids"
        assert len(rows) == 161, f"expected 161 ledger rows, got {len(rows)}"
        phase_1 = {"SH-01", "SH-02", "SH-03", "SH-04"} | {
            f"RS-{number:02d}" for number in range(1, 28)
        }
        phase_2 = (
            {"AN-01", "AN-02", "AG-01", "AG-02", "AE-01", "AE-02", "GS-01"}
            | {f"AF-{number:02d}" for number in range(1, 9)}
            | {f"LM-{number:02d}" for number in range(1, 4)}
            | {f"RG-{number:02d}" for number in range(1, 3)}
            | {f"TFU-{number:02d}" for number in range(1, 4)}
        )
        phase_3 = {f"AR-{number:02d}" for number in range(1, 18)} | {
            "AR-19",
            "ANo-01",
            "POP-01",
        }
        phase_4 = {
            "BP-01",
            "BP-02",
            "KD-01",
            "LS-01",
            "MO-01",
            "MO-02",
            "SP-02",
            "TEMPO-01",
        } | {f"CD-{number:02d}" for number in range(1, 8)}
        phase_5 = (
            {f"REST-{number:02d}" for number in range(1, 7)}
            | {
                "TRACK-01",
                "CT-01",
                "CS-01",
                "AJ-01",
                "PT-01",
                "STEM-01",
                "STEM-02",
            }
            | {f"DF-{number:02d}" for number in range(1, 5)}
            | {"MFC-02", "MFC-03", "MFC-04"}
            | {f"MFC-{number:02d}" for number in range(6, 11)}
        )
        kept = {"MD-25", "MD-34", "MD-43", "MD-49", "MD-50", "MD-51", "MD-52"}
        phase_6 = {f"MD-{number:02d}" for number in range(1, 53)} - kept
        phase_7 = {"AX-01", "FR-01"}
        expected = phase_1 | phase_2 | phase_3 | phase_4 | phase_5 | phase_6 | phase_7
        assert set(ids) == expected, (
            f"ledger rows differ; missing={sorted(expected - set(ids))}, "
            f"extra={sorted(set(ids) - expected)}"
        )

    def test_keep_list_rows_stay_in_source(self) -> None:
        rows = self._rows()
        ledger_ids = {row["id"] for row in rows}
        assert len(KEEP_LIST_IDS) == 13
        assert not (KEEP_LIST_IDS & ledger_ids), "kept ids must not be ledger rows"
        for row_id, (source, phrase) in KEEP_LIST_TEXT.items():
            source_path = REPO_ROOT / source
            assert source_path.is_file(), f"{row_id}: missing source {source}"
            assert normalize_text(phrase) in self._source_strings(source_path), (
                f"{row_id}: kept text is missing from {source}"
            )
        for row_id, (source, fragments) in KEEP_LIST_FRAGMENTS.items():
            source_path = REPO_ROOT / source
            assert source_path.is_file(), f"{row_id}: missing source {source}"
            raw = source_path.read_text(encoding="utf-8")
            for fragment in fragments:
                assert fragment in raw, (
                    f"{row_id}: kept fragment {fragment!r} is missing from {source}"
                )

    def test_every_ledger_row_lands_in_its_guide(self) -> None:
        for row in self._rows():
            _assert_guide_section(
                row["guide"],
                row["guide_file"],
                row["heading"],
                row["anchor"],
                row["required_phrase"],
            )

    def test_every_removed_text_is_gone(self) -> None:
        for row in self._rows():
            sources = [part.strip() for part in row["source"].split(";")]
            removed = normalize_text(row["removed_text"])
            for relative_source in sources:
                source = REPO_ROOT / relative_source
                assert source.is_file(), f"missing source file: {source}"
                assert removed not in self._source_strings(source), (
                    f"{row['id']}: old text is still in {relative_source}"
                )

    def test_shared_caption_rows_cover_every_registered_target(self) -> None:
        rows = {row["id"]: row for row in self._rows()}
        for row_id, suffix in (
            ("SH-02", ".setup.recursive"),
            ("SH-03", ".setup.duration"),
        ):
            target_keys = [key for key in GUIDE_TARGETS if key.endswith(suffix)]
            assert target_keys, f"no targets registered for {suffix}"
            phrase = rows[row_id]["required_phrase"]
            for key in target_keys:
                target = GUIDE_TARGETS[key]
                _assert_guide_section(
                    target.guide,
                    target.guide_file,
                    target.heading,
                    target.anchor,
                    phrase,
                )

    def test_shared_quick_help_steps_are_in_master_driver_guide(self) -> None:
        # The Quick Help section is not an overview target; validate it directly.
        _assert_guide_section(
            "master_driver",
            "Master_Driver_User_Guide.docx",
            "Quick Help",
            required_phrase="Dry Run only writes a report and changes no file.",
        )
        _assert_guide_section(
            "master_driver",
            "Master_Driver_User_Guide.docx",
            "Quick Help",
            required_phrase="Stop ends the run after the file being written.",
        )

    def test_g07_matplotlib_response_curve_in_both_sections(self) -> None:
        for heading in ("System Requirements", "Parametric EQ"):
            for phrase in (
                "matplotlib is not installed",
                "response curve is unavailable",
            ):
                _assert_guide_section(
                    "audio_refinery",
                    "Audio_Refinery_User_Guide.docx",
                    heading,
                    required_phrase=phrase,
                )
        source_path = REPO_ROOT / "audio_refinery" / "ui" / "setup_tab.py"
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        source_text = " ".join(
            normalize_text(node.value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        )
        assert (
            normalize_text(
                "matplotlib is not installed, so the response curve is unavailable."
            )
            in source_text
        ), "the kept matplotlib notice must stay in the panel"

    def test_g04_mood_parallel_bypasses_gil_in_setup(self) -> None:
        _assert_guide_section(
            "mood_analyzer",
            "Mood_Analyzer_User_Guide.docx",
            "Setup",
            "Parallel Processing",
            "bypass the Python GIL for CQT / FFT work",
        )

    def test_g10_matplotlib_install_command_in_both_sections(self) -> None:
        for heading in ("Charts Tab", "Troubleshooting"):
            _assert_guide_section(
                "library_stats",
                "Library_Stats_User_Guide.docx",
                heading,
                required_phrase="pip install matplotlib",
            )
        source_path = REPO_ROOT / "library_stats" / "app.py"
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        source_text = " ".join(
            normalize_text(node.value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        )
        assert (
            normalize_text(
                "matplotlib not installed.\nInstall with: pip install matplotlib"
            )
            in source_text
        ), "the kept matplotlib notice must stay in the panel"

    def test_g09_quality_options_says_higher_presets_are_larger(self) -> None:
        _assert_guide_section(
            "music_format_converter",
            "Music_Format_Converter_User_Guide.docx",
            "Quality Options",
            required_phrase=(
                "Higher quality presets give better quality and larger files."
            ),
        )

    def test_g11_wow_and_flutter_explains_why_low_drift_is_left_alone(self) -> None:
        _assert_guide_section(
            "restoration",
            "Restoration_User_Guide.docx",
            "Wow and flutter",
            required_phrase=(
                "there is nothing to correct, and resampling it would only cost quality"
            ),
        )

    def test_g12_boundary_rules_says_tracks_are_re_encoded(self) -> None:
        _assert_guide_section(
            "track_splitter",
            "Track_Splitter_User_Guide.docx",
            "Boundary Rules",
            required_phrase="cut sample-accurately by re-encoding",
        )

    def test_g13_cd_ripper_keeps_its_own_mode_note(self) -> None:
        """The own-mode warning stays on the CD Ripper card and reaches the UTIL
        guide; the Album Art Normalizer card follows the Master Driver Mode."""
        _assert_guide_section(
            "master_driver",
            "Master_Driver_User_Guide.docx",
            "UTIL",
            required_phrase=(
                "Only the CD Ripper card uses its own mode setting, not the "
                "Master Driver Mode option"
            ),
        )
        note = normalize_text(
            "Note: Uses its own mode setting, not the Master Driver Mode option"
        )
        assert note in self._source_strings(
            REPO_ROOT / "master_driver/ui/cards/cd_ripper_card.py"
        ), "the kept own-mode note must stay in the CD Ripper card"
        assert note not in self._source_strings(
            REPO_ROOT / "master_driver/ui/cards/album_art_normalizer_card.py"
        ), "the Album Art Normalizer card must not claim an own-mode setting"

    def test_g14_generic_plugin_card_note_stays(self) -> None:
        """The generic-card provenance note stays and the Plugins guide covers it."""
        _assert_guide_section(
            "master_driver",
            "Master_Driver_User_Guide.docx",
            "Plugins",
            required_phrase=(
                "A plugin with no UI entry is rendered as a generic card, with "
                "its installed origin shown."
            ),
        )
        source_path = REPO_ROOT / "master_driver" / "ui" / "cards" / "plugin_card.py"
        source_text = source_path.read_text(encoding="utf-8")
        assert "Plugin card (generic)" in source_text
        assert "driver renders this one" in source_text

    def test_music_format_converter_keeps_its_safety_and_ffmpeg_notices(self) -> None:
        """Changed in 4.1.0: W2-5 shares the delete wording from parameters.py."""

        def _strings(relative: str) -> str:
            """Return the normalized string constants of one UI source file."""
            path = REPO_ROOT / relative
            tree = ast.parse(path.read_text(encoding="utf-8"))
            return " ".join(
                normalize_text(node.value)
                for node in ast.walk(tree)
                if isinstance(node, ast.Constant) and isinstance(node.value, str)
            )

        setup_text = _strings("music_format_converter/ui/setup_tab.py")
        assert (
            normalize_text(
                "⚠ FFmpeg not found! Please install FFmpeg to use this converter."
            )
            in setup_text
        ), "the kept FFmpeg notice must stay in the panel"
        shared_text = _strings("music_format_converter/core/parameters.py")
        assert (
            normalize_text("⚠ Warning: Original files will be permanently deleted!")
            in shared_text
        ), "the kept delete-originals warning must stay in the shared definitions"
        assert (
            normalize_text("Delete original files after successful conversion")
            in shared_text
        ), "the kept delete-originals control label must stay in the shared definitions"

    def test_cd_c2_mismatch_retry_guidance_in_troubleshooting(self) -> None:
        _assert_guide_section(
            "cd_ripper",
            "CD_Ripper_User_Guide.docx",
            "Troubleshooting",
            required_phrase=(
                "C2 test reads differ: That test spot is not valid, or the drive "
                "may have a real read problem; try again on a different track "
                "or disc."
            ),
        )

    def test_g03_acoustid_key_guidance_in_both_sections(self) -> None:
        facts = (
            "Get a free application key by registering an application at "
            "https://acoustid.org/my-applications",
            "per-user key, only for fingerprint submission, not an application key",
            "Keys are stored encrypted",
            "ACOUSTID_API_KEY environment variable overrides the stored value",
        )
        for heading, anchor in (
            ("Prerequisites", ""),
            ("GUI Setup", "AcoustID API Key"),
        ):
            for phrase in facts:
                _assert_guide_section(
                    "audio_fingerprinter",
                    "Audio_Fingerprinter_User_Guide.docx",
                    heading,
                    anchor,
                    phrase,
                )

    def test_undo_guide_no_longer_names_retired_tools(self) -> None:
        md_path = _guide_dir("undo_tag_edits", "Undo_Tag_Edits_User_Guide.docx")
        md_text = md_path.with_suffix(".md").read_text(encoding="utf-8")
        docx_result = read_docx(
            md_path, "What Can Be Undone", "Every time you run a tag-editing tool"
        )
        assert docx_result.section is not None
        docx_text = " ".join(
            [docx_result.section.heading]
            + [block.text for block in docx_result.section.blocks]
        )
        for retired in ("Noise Reduction", "Pop & Click Remover"):
            assert retired not in md_text, f"retired name remains in guide: {retired}"
            assert retired not in docx_text, f"retired name remains in docx: {retired}"


class TestNoProseCreep:
    """New static explanatory labels/captions stay short or keep-listed."""

    MAX_STATIC_UI_TEXT = 59
    CAPTION_CALLS = {
        "CardCaption",
        "add_wrapping_caption",
        "add_required_caption",
    }

    @staticmethod
    def _touched_modules() -> set[str]:
        rows = TestMovedTextLedger._rows()
        modules = {
            source.strip()
            for row in rows
            for source in row["source"].split(";")
            if source.strip().endswith(".py")
        }
        modules.update(source for source, _phrase in KEEP_LIST_TEXT.values())
        modules.update(source for source, _fragments in KEEP_LIST_FRAGMENTS.values())
        return modules

    def test_no_new_long_static_explanatory_text(self) -> None:
        modules = self._touched_modules()
        assert len(modules) >= 80, f"only {len(modules)} touched UI modules found"
        allowed = {normalize_text(phrase) for _src, phrase in KEEP_LIST_TEXT.values()}
        allowed.update(
            normalize_text(phrase) for phrase in VALIDATION_CAPTION_ALLOWLIST
        )
        checked: set[str] = set()
        offenders: list[str] = []
        for relative in sorted(modules):
            path = REPO_ROOT / relative
            assert path.is_file(), f"touched UI module missing: {relative}"
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                function = node.func
                name = (
                    function.id
                    if isinstance(function, ast.Name)
                    else function.attr
                    if isinstance(function, ast.Attribute)
                    else ""
                )
                if name == "Label":
                    arguments = [
                        keyword.value
                        for keyword in node.keywords
                        if keyword.arg == "text"
                    ]
                elif name == "ParameterSpec":
                    arguments = [
                        keyword.value
                        for keyword in node.keywords
                        if keyword.arg == "required_hint"
                    ]
                elif name in self.CAPTION_CALLS:
                    arguments = list(node.args) + [
                        keyword.value
                        for keyword in node.keywords
                        if keyword.arg == "text"
                    ]
                else:
                    continue
                for argument in arguments:
                    if not (
                        isinstance(argument, ast.Constant)
                        and isinstance(argument.value, str)
                    ):
                        continue
                    text = argument.value
                    normalized = normalize_text(text)
                    checked.add(normalized)
                    if (
                        len(normalized) > self.MAX_STATIC_UI_TEXT
                        and normalized not in allowed
                    ):
                        offenders.append(f"{relative}:{node.lineno}: {text[:100]!r}")
        assert normalize_text(KEEP_LIST_TEXT["AR-18"][1]) in checked
        assert normalize_text(KEEP_LIST_TEXT["MD-34"][1]) in checked
        assert not offenders, (
            "new static explanatory label/caption exceeds 59 characters; put the "
            "explanation in its guide and use a Guide link, or add a deliberate "
            "keep-list entry:\n  " + "\n  ".join(offenders)
        )


class TestKeepRoutes:
    """Shared controls and help routes stay reachable after the text moves."""

    def test_shared_controls_and_help_routes_remain(self) -> None:
        sources = "\n".join(
            path.read_text(encoding="utf-8") for path in _production_modules()
        )
        for phrase in ("Dry Run", "Live Update", "Guide", "Glossary", "Help"):
            assert phrase in sources, f"shared control or route vanished: {phrase}"
        viewer = (REPO_ROOT / "audio_suite_shared" / "guide_viewer.py").read_text(
            encoding="utf-8"
        )
        assert "platform_utils.open_help(guide_file)" in viewer
        assert "ui_helpers.open_help_guide(" in viewer


def test_all_registered_guides_have_one_rendered_docx() -> None:
    """Every registered guide filename resolves under its single folder."""
    for target in GUIDE_TARGETS.values():
        path = platform_utils.locate_guide(target.guide_file)
        assert path.path is not None, target.guide_file
        assert path.path.is_file(), f"guide file missing: {path.path}"
