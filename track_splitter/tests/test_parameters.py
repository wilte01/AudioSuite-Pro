"""Track Splitter's one parameter definition and caption rules.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W2-1).
"""

from __future__ import annotations

from track_splitter.core import parameters


class TestParameterDefinitions:
    """The seven shared definitions match the canonical W2-1 contract."""

    def test_labels_order_and_kinds(self) -> None:
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Tracks go to:",
            "Minimum silence (ms):",
            "Silence threshold (dBFS):",
            "Minimum track (ms):",
            "Boundary:",
            "Naming pattern:",
            "Write a CUE sheet describing the source's track starts",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "folder",
            "slider",
            "slider",
            "slider",
            "choice",
            "text",
            "switch",
        ]

    def test_saved_keys_and_state_variables_match(self) -> None:
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "track_splitter_output_dir",
            "track_splitter_min_silence",
            "track_splitter_silence_db",
            "track_splitter_min_track",
            "track_splitter_boundary",
            "track_splitter_naming",
            "track_splitter_cue",
        ]
        assert parameters.STATE_VARIABLES == {
            spec.key: spec.saved_key for spec in parameters.PARAMETERS
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == tuple(
            spec.saved_key for spec in parameters.PARAMETERS
        )

    def test_boundary_choices_show_labels_and_store_ids(self) -> None:
        assert parameters.BOUNDARY.display_values() == (
            "Midpoint (half either side)",
            "Cut at silence start",
            "Cut at silence end",
        )
        assert parameters.BOUNDARY.stored_values() == (
            "midpoint",
            "start",
            "end",
        )
        assert parameters.BOUNDARY.to_stored("Cut at silence end") == "end"
        assert parameters.boundary_label("start") == "Cut at silence start"
        assert parameters.boundary_label("unknown") == "Midpoint (half either side)"

    def test_naming_caption_required_invalid_and_valid(self) -> None:
        assert parameters.naming_caption("") == parameters.NAMING_REQUIRED
        assert parameters.naming_caption("   ") == parameters.NAMING_REQUIRED
        assert "Unknown naming field" in parameters.naming_caption("{unknown}")
        assert parameters.naming_caption("{track:02d} - {title}") == ""
