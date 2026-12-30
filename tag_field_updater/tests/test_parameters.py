"""Tests for tag_field_updater.core.parameters shared definitions.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-3).
Locks the canonical labels, controls, defaults, saved keys, variable maps and
normalisers used by both Tag Field Updater surfaces.
"""

from __future__ import annotations

from tag_field_updater.core import parameters
from tag_field_updater.core.filename_patterns import DEFAULT_PATTERNS


class TestTagFieldUpdaterParameters:
    """The canonical parameter contract for both Tag Field Updater surfaces."""

    def test_the_parameters_match_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.key for spec in specs] == [
            "rule_template",
            "action_group",
            "filename_mode",
            "patterns",
            "only_fill_blanks",
        ]
        assert [spec.label for spec in specs] == [
            "Rule template:",
            "Saved group:",
            "Tag from filenames",
            "Filename patterns:",
            "Only fill blank tags",
        ]
        assert [spec.kind for spec in specs] == [
            "text",
            "text",
            "switch",
            "multiline",
            "switch",
        ]
        assert [spec.default for spec in specs] == [
            "",
            "",
            False,
            "\n".join(DEFAULT_PATTERNS),
            True,
        ]

    def test_every_parameter_declares_its_shared_saved_key(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "tag_field_updater_rule_template",
            "tag_field_updater_action_group",
            "tag_field_updater_filename_mode",
            "tag_field_updater_patterns",
            "tag_field_updater_only_fill_blanks",
        ]
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "tag_field_updater_rule_template",
            "tag_field_updater_action_group",
            "tag_field_updater_filename_mode",
            "tag_field_updater_patterns",
            "tag_field_updater_only_fill_blanks",
        )
        assert parameters.CARD_SETTING_ALIASES == {
            name: name for name in parameters.EXTERNAL_CARD_SETTINGS
        }

    def test_the_variable_maps_match_the_card_and_window_attributes(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "rule_template": "tag_field_updater_rule_template",
            "action_group": "tag_field_updater_action_group",
            "filename_mode": "tag_field_updater_filename_mode",
            "patterns": "tag_field_updater_patterns",
            "only_fill_blanks": "tag_field_updater_only_fill_blanks",
        }
        assert parameters.WINDOW_VARIABLES == {
            "rule_template": "rule_template",
            "action_group": "action_group",
            "filename_mode": "filename_mode",
            "patterns": "patterns",
            "only_fill_blanks": "only_fill_blanks",
        }

    def test_the_shared_hint_note_and_buttons_name_the_contract(self) -> None:
        assert parameters.PATTERNS.required_hint == parameters.REQUIRED_HINT
        assert parameters.PATTERNS.visible_when == "filename_mode"
        assert parameters.REQUIRED_HINT == (
            "Required when Tag from filenames is ticked \u2014 at least one "
            "filename pattern:"
        )
        assert parameters.DRY_RUN_NOTE == (
            "Filename parses and rule templates start in Dry Run; choose Live "
            "Update to write."
        )
        assert parameters.MANAGEMENT_BUTTONS == ("Load", "Save as...", "Edit...")

    def test_the_pattern_helpers_keep_canonical_lines(self) -> None:
        assert parameters.DEFAULT_PATTERNS_TEXT == "\n".join(DEFAULT_PATTERNS)
        assert parameters.split_pattern_lines("  %track% %title% \n\n%artist%") == (
            "%track% %title%",
            "%artist%",
        )
        assert parameters.split_pattern_lines("  \n") == ()
        assert parameters.split_pattern_lines(None) == ()
        assert parameters.normalize_patterns(
            " %artist% - %title% \n\n %track% %title% "
        ) == ("%artist% - %title%\n%track% %title%")
        assert parameters.normalize_patterns("") == "\n".join(DEFAULT_PATTERNS)
        assert parameters.normalize_patterns(42) == "\n".join(DEFAULT_PATTERNS)

    def test_the_name_and_switch_normalisers_fall_back_to_defaults(self) -> None:
        assert parameters.normalize_rule_template("  GenreClean ") == "GenreClean"
        assert parameters.normalize_rule_template("   ") == ""
        assert parameters.normalize_rule_template(None) == ""
        assert parameters.normalize_action_group("  Bandcamp ") == "Bandcamp"
        assert parameters.normalize_action_group(42) == ""
        assert parameters.normalize_filename_mode(True) is True
        assert parameters.normalize_filename_mode("true") is False
        assert parameters.normalize_filename_mode(None) is False
        assert parameters.normalize_only_fill_blanks(False) is False
        assert parameters.normalize_only_fill_blanks("no") is True
        assert parameters.normalize_only_fill_blanks(None) is True
