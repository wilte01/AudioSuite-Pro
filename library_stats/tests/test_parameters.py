"""Tests for library_stats.core.parameters (W4-9).

Changed in 4.1.0: new file locks Library Statistics' one parameter definition
(PLAN_2026-12-26_parameter_consistency.md W4-9): canonical labels, order,
defaults, saved keys, choice mapping, normalisers, mode flags and shared
export-dialog metadata.
"""

from __future__ import annotations

import pytest

from library_stats.core import parameters
from library_stats.utils import cli_args


class TestParameterContract:
    def test_parameters_are_ordered_with_canonical_labels(self) -> None:
        assert [spec.key for spec in parameters.PARAMETERS] == [
            "mode",
            "export_csv",
            "export_json",
            "export_m3u",
            "export_html",
            "export_rekordbox",
            "camelot",
        ]
        assert [spec.label for spec in parameters.PARAMETERS] == [
            "Scan Mode:",
            "Export CSV (optional):",
            "Export JSON (optional):",
            "Export M3U (optional):",
            "Export HTML (optional):",
            "Export Rekordbox XML (optional):",
            "Camelot column",
        ]
        assert [spec.kind for spec in parameters.PARAMETERS] == [
            "choice",
            "folder",
            "folder",
            "folder",
            "folder",
            "folder",
            "switch",
        ]
        assert [spec.default for spec in parameters.PARAMETERS] == [
            "Incremental Scan",
            "",
            "",
            "",
            "",
            "",
            False,
        ]

    def test_scan_mode_choices_and_saved_keys_are_canonical(self) -> None:
        assert parameters.SCAN_MODE.display_values() == (
            "Incremental Scan",
            "Full Scan",
            "Direct Scan",
        )
        assert [spec.saved_key for spec in parameters.PARAMETERS] == [
            "library_stats_incremental",
            "library_stats_export_csv",
            "library_stats_export_json",
            "library_stats_export_m3u",
            "library_stats_export_html",
            "library_stats_export_rekordbox",
            "library_stats_camelot",
        ]
        assert cli_args.SCAN_MODES == parameters.SCAN_MODE.display_values()
        assert cli_args.INCREMENTAL_SCAN == parameters.INCREMENTAL_SCAN
        assert cli_args.FULL_SCAN == parameters.FULL_SCAN
        assert cli_args.DIRECT_SCAN == parameters.DIRECT_SCAN

    def test_surface_variable_maps_match_the_window_and_card(self) -> None:
        assert parameters.STATE_VARIABLES == {
            "mode": "library_stats_incremental",
            "export_csv": "library_stats_export_csv",
            "export_json": "library_stats_export_json",
            "export_m3u": "library_stats_export_m3u",
            "export_html": "library_stats_export_html",
            "export_rekordbox": "library_stats_export_rekordbox",
            "camelot": "library_stats_camelot",
        }
        assert parameters.WINDOW_VARIABLES == {
            "mode": "scan_mode",
            "export_csv": "export_csv_var",
            "export_json": "export_json_var",
            "export_m3u": "export_m3u_var",
            "export_html": "export_html_var",
            "export_rekordbox": "export_rekordbox_var",
            "camelot": "_camelot_var",
        }
        assert parameters.EXTERNAL_CARD_SETTINGS == tuple(
            spec.saved_key for spec in parameters.PARAMETERS
        )
        assert parameters.CARD_SETTING_ALIASES == {
            spec.saved_key: spec.saved_key for spec in parameters.PARAMETERS
        }

    def test_export_metadata_and_flags_derive_from_parameter_order(self) -> None:
        assert parameters.EXPORT_KEYS == (
            "export_csv",
            "export_json",
            "export_m3u",
            "export_html",
            "export_rekordbox",
        )
        assert list(parameters.EXPORT_FILES) == list(parameters.EXPORT_KEYS)
        assert parameters.EXPORT_FLAGS == {
            "export_csv": "--export-csv",
            "export_json": "--export-json",
            "export_m3u": "--export-m3u",
            "export_html": "--export-html",
            "export_rekordbox": "--export-rekordbox",
        }
        assert parameters.EXPORT_FLAG_TO_KEY == {
            flag: key for key, flag in parameters.EXPORT_FLAGS.items()
        }

    def test_export_dialogs_share_titles_and_extensions(self) -> None:
        assert list(parameters.EXPORT_FILES) == [
            "export_csv",
            "export_json",
            "export_m3u",
            "export_html",
            "export_rekordbox",
        ]
        assert [
            (dialog.title, dialog.extension)
            for dialog in parameters.EXPORT_FILES.values()
        ] == [
            ("Export Library Statistics as CSV", ".csv"),
            ("Export Library Statistics as JSON", ".json"),
            ("Export the library as an M3U playlist", ".m3u"),
            ("Export Library Statistics as HTML", ".html"),
            ("Export the library as a Rekordbox XML collection", ".xml"),
        ]
        assert [dialog.filetypes for dialog in parameters.EXPORT_FILES.values()] == [
            (("CSV files", "*.csv"),),
            (("JSON files", "*.json"),),
            (("M3U playlists", "*.m3u"),),
            (("HTML files", "*.html"),),
            (("Rekordbox XML files", "*.xml"),),
        ]


class TestNormalisers:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("Incremental Scan", "Incremental Scan"),
            ("  full scan ", "Full Scan"),
            ("DIRECT SCAN", "Direct Scan"),
            ("Bogus", "Incremental Scan"),
            (None, "Incremental Scan"),
            (3, "Incremental Scan"),
        ],
    )
    def test_mode_normaliser_returns_a_canonical_mode(
        self, value: object, expected: str
    ) -> None:
        assert parameters.normalize_mode(value) == expected

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("/tmp/stats.csv", "/tmp/stats.csv"),
            ("  /tmp/a.json  ", "/tmp/a.json"),
            ("", ""),
            (None, ""),
            (7, ""),
        ],
    )
    def test_export_path_normaliser_trims_text(
        self, value: object, expected: str
    ) -> None:
        assert parameters.normalize_export_path(value) == expected

    @pytest.mark.parametrize(
        ("value", "expected"),
        [(True, True), (False, False), ("yes", False), (None, False), (1, False)],
    )
    def test_camelot_normaliser_accepts_only_bools(
        self, value: object, expected: bool
    ) -> None:
        assert parameters.normalize_camelot(value) is expected


class TestModeMapping:
    @pytest.mark.parametrize(
        ("mode", "flag"),
        [
            ("Incremental Scan", "--incremental"),
            ("Full Scan", "--refresh"),
            ("Direct Scan", "--direct"),
            ("Bogus", "--incremental"),
        ],
    )
    def test_launcher_mode_flag_maps_one_mode_to_one_flag(
        self, mode: str, flag: str
    ) -> None:
        assert parameters.launcher_mode_flag(mode) == flag

    @pytest.mark.parametrize(
        ("mode", "flags"),
        [
            ("Incremental Scan", (True, False)),
            ("Full Scan", (False, True)),
            ("Direct Scan", (False, False)),
            ("Bogus", (True, False)),
        ],
    )
    def test_cache_flags_map_mode_to_incremental_and_refresh(
        self, mode: str, flags: tuple[bool, bool]
    ) -> None:
        assert parameters.cache_flags(mode) == flags

    @pytest.mark.parametrize(
        ("value", "flag"),
        [
            (True, "--camelot"),
            (False, "--no-camelot"),
            ("yes", "--no-camelot"),
            (None, "--no-camelot"),
        ],
    )
    def test_camelot_flag_returns_the_matching_launcher_flag(
        self, value: object, flag: str
    ) -> None:
        assert parameters.camelot_flag(value) == flag

    def test_mode_error_reports_invalid_values_only(self) -> None:
        assert parameters.mode_error("Incremental Scan") == ""
        assert parameters.mode_error("Full Scan") == ""
        assert parameters.mode_error("Direct Scan") == ""
        message = parameters.mode_error("Bogus")
        assert "Scan Mode" in message
        assert "Incremental Scan" in message
        assert "Bogus" in message
