"""Tag-Based File Reorganizer's one parameter definition and caption rules.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-2).
"""

from __future__ import annotations

from file_reorganizer.core import parameters
from file_reorganizer.core.defaults import DEFAULT_SPECIFIC, DEFAULT_VARIOUS


class TestParameterDefinitions:
    """The four shared definitions match the canonical W2-2 contract."""

    def test_labels_order_and_kinds(self) -> None:
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Destination Directory:",
            "Action:",
            "Specific Artists Pattern:",
            "Various Artists Pattern:",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "folder",
            "choice",
            "multiline",
            "multiline",
        ]

    def test_saved_keys_and_state_variables_match(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "file_reorganizer_dest_dir",
            "file_reorganizer_action",
            "file_reorganizer_specific_pattern",
            "file_reorganizer_various_pattern",
        ]
        assert parameters.STATE_VARIABLES == {
            "dest_dir": "file_reorg_output_dir",
            "action": "file_reorg_action",
            "specific_pattern": "file_reorg_specific_pattern",
            "various_pattern": "file_reorg_various_pattern",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == (
            "file_reorg_output_dir",
            "file_reorg_action",
            "file_reorg_specific_pattern",
            "file_reorg_various_pattern",
        )
        assert parameters.LEGACY_CARD_KEYS == {
            "file_reorganizer_dest_dir": "file_reorg_output_dir",
            "file_reorganizer_action": "file_reorg_action",
            "file_reorganizer_specific_pattern": "file_reorg_specific_pattern",
            "file_reorganizer_various_pattern": "file_reorg_various_pattern",
        }

    def test_action_choices_show_labels_and_store_ids(self) -> None:
        assert parameters.ACTION.display_values() == ("Copy", "Move")
        assert parameters.ACTION.stored_values() == ("copy", "move")
        assert parameters.ACTION.default == "copy"
        assert parameters.ACTION.to_stored("Move") == "move"
        assert parameters.action_label("move") == "Move"
        assert parameters.action_label("unknown") == "Copy"

    def test_pattern_specs_share_the_tool_defaults(self) -> None:
        assert parameters.SPECIFIC_PATTERN.default == DEFAULT_SPECIFIC
        assert parameters.VARIOUS_PATTERN.default == DEFAULT_VARIOUS
        assert parameters.SPECIFIC_PATTERN.saved_key == (
            "file_reorganizer_specific_pattern"
        )
        assert parameters.VARIOUS_PATTERN.saved_key == (
            "file_reorganizer_various_pattern"
        )

    def test_destination_caption_required_only_while_blank(self) -> None:
        assert parameters.DESTINATION_DIR.label == "Destination Directory:"
        assert parameters.DESTINATION_DIR.saved_key == "file_reorganizer_dest_dir"
        assert parameters.DESTINATION_DIR_DIALOG_TITLE == (
            "Select Destination Directory"
        )
        assert parameters.destination_caption("") == parameters.DESTINATION_REQUIRED
        assert parameters.destination_caption("   ") == parameters.DESTINATION_REQUIRED
        assert parameters.destination_caption("D:/Music/Out") == ""
