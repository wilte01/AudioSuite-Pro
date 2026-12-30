"""Tests for Tag Field Updater conditions and rule templates (WP-8).

Changed in 3.8.0: new module — covers each operation and condition, preview
matching the applied result, dry-run and live writes on real files, rule
template persistence beside action groups, and the CLI preview/list/save flow.
Changed in 4.1.0: isolates the shared preference store for W4-3.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest
from pydub import AudioSegment

from audio_suite_shared import suite_config
from audio_suite_shared.tag_helper import read_editable_tags, write_editable_tag
from tag_field_updater.core import rule_templates as rules
from tag_field_updater.core.rule_templates import (
    FieldRule,
    RuleCondition,
    RuleTemplate,
    RuleTemplateError,
    apply_rules,
    plan_rules,
    validate_rule,
)


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep preference reads away from the developer's config (W4-3)."""
    path = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", path)
    monkeypatch.setattr(suite_config, "_LOCK_PATH", path.with_suffix(".json.lock"))
    suite_config._invalidate_cache()
    yield
    suite_config._invalidate_cache()


def _make_mp3(path: Path) -> Path:
    AudioSegment.silent(duration=150).export(str(path), format="mp3")
    return path


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestRuleValidation:
    def test_every_operation_has_a_description(self) -> None:
        for operation in rules.RULE_OPERATIONS:
            rule = FieldRule(
                operation=operation,
                field="genre",
                value="upper" if operation == "case" else "x",
                find="a" if operation == "replace" else "",
            )
            validate_rule(rule)
            assert rule.describe()

    def test_unknown_operation_is_refused(self) -> None:
        with pytest.raises(RuleTemplateError, match="Unknown rule operation"):
            validate_rule(FieldRule("explode", "genre", value="x"))

    def test_unknown_field_is_refused(self) -> None:
        with pytest.raises(RuleTemplateError, match="not editable"):
            validate_rule(FieldRule("set", "bpm", value="120"))

    def test_missing_values_are_refused(self) -> None:
        with pytest.raises(RuleTemplateError, match="needs a value"):
            validate_rule(FieldRule("set", "genre"))
        with pytest.raises(RuleTemplateError, match="needs search text"):
            validate_rule(FieldRule("replace", "genre", value="x"))
        with pytest.raises(RuleTemplateError, match="Case mode"):
            validate_rule(FieldRule("case", "genre", value="sideways"))

    def test_condition_validation(self) -> None:
        with pytest.raises(RuleTemplateError, match="Unknown condition"):
            validate_rule(
                FieldRule("set", "genre", "x", condition=RuleCondition("maybe"))
            )
        with pytest.raises(RuleTemplateError, match="comparison value"):
            validate_rule(
                FieldRule("set", "genre", "x", condition=RuleCondition("field_equals"))
            )
        with pytest.raises(RuleTemplateError, match="Invalid regular expression"):
            validate_rule(
                FieldRule(
                    "set",
                    "genre",
                    "x",
                    condition=RuleCondition("field_regex", value="["),
                )
            )
        with pytest.raises(RuleTemplateError, match="Condition field"):
            validate_rule(
                FieldRule(
                    "set",
                    "genre",
                    "x",
                    condition=RuleCondition("field_is_empty", field="bpm"),
                )
            )

    def test_json_round_trip(self) -> None:
        rule = FieldRule(
            "replace",
            "artist",
            value="B",
            find="A",
            condition=RuleCondition("field_contains", field="album", value="Live"),
        )
        assert FieldRule.from_dict(rule.to_dict()) == rule

    def test_parse_rule_specs_reads_json_objects(self) -> None:
        parsed = rules.parse_rule_specs(
            [
                '{"operation":"set","field":"genre","value":"Rock"}',
                '{"operation":"prefix","field":"title","value":"X "}',
            ]
        )
        assert [rule.operation for rule in parsed] == ["set", "prefix"]
        with pytest.raises(RuleTemplateError, match="not valid JSON"):
            rules.parse_rule_specs(["{oops"])
        with pytest.raises(RuleTemplateError, match="JSON object"):
            rules.parse_rule_specs(["[]"])
        with pytest.raises(RuleTemplateError, match="empty"):
            rules.parse_rule_specs(["  "])


class TestConditionsAndOperations:
    @pytest.mark.parametrize(
        ("condition", "values", "filename", "expected"),
        [
            (RuleCondition("always"), {}, "a.mp3", True),
            (RuleCondition("field_is_empty"), {}, "a.mp3", True),
            (RuleCondition("field_is_empty"), {"genre": "Rock"}, "a.mp3", False),
            (RuleCondition("field_is_empty"), {"genre": "  "}, "a.mp3", True),
            (RuleCondition("field_is_not_empty"), {"genre": "Rock"}, "a.mp3", True),
            (RuleCondition("field_is_not_empty"), {}, "a.mp3", False),
            (
                RuleCondition("field_equals", value="Rock"),
                {"genre": "Rock"},
                "a.mp3",
                True,
            ),
            (
                RuleCondition("field_equals", value="Rock"),
                {"genre": "Pop"},
                "a.mp3",
                False,
            ),
            (
                RuleCondition("field_contains", value="oc"),
                {"genre": "Rock"},
                "a.mp3",
                True,
            ),
            (
                RuleCondition("field_regex", value=r"^R.*k$"),
                {"genre": "Rock"},
                "a.mp3",
                True,
            ),
            (
                RuleCondition("field_regex", value=r"^R.*k$"),
                {"genre": "Pop"},
                "a.mp3",
                False,
            ),
            (
                RuleCondition("filename_matches", value="*.mp3"),
                {},
                "Artist - Song.MP3",
                True,
            ),
            (
                RuleCondition("filename_matches", value="*.flac"),
                {},
                "Artist - Song.mp3",
                False,
            ),
            (
                RuleCondition("field_is_empty", field="title"),
                {"title": "Set", "genre": ""},
                "a.mp3",
                False,
            ),
        ],
    )
    def test_condition_matrix(
        self,
        condition: RuleCondition,
        values: dict[str, str | None],
        filename: str,
        expected: bool,
    ) -> None:
        assert (
            rules.evaluate_condition(condition, "genre", values, filename) is expected
        )

    @pytest.mark.parametrize(
        ("rule", "before", "after"),
        [
            (FieldRule("set", "genre", "Rock"), "Pop", "Rock"),
            (FieldRule("set", "genre", "Rock"), None, "Rock"),
            (FieldRule("replace", "artist", "B", find="A"), "AC/DC", "BC/DC"),
            (FieldRule("replace", "artist", "", find="A"), "ABBA", "BB"),
            (FieldRule("replace", "artist", "B", find="A"), None, None),
            (FieldRule("prefix", "title", "X "), "Song", "X Song"),
            (FieldRule("prefix", "title", "X "), None, "X "),
            (FieldRule("suffix", "title", "!"), "Song", "Song!"),
            (FieldRule("case", "title", "upper"), "rock song", "ROCK SONG"),
            (FieldRule("case", "title", "lower"), "Rock Song", "rock song"),
            (FieldRule("case", "title", "title"), "rock song", "Rock Song"),
            (FieldRule("slash_rule", "genre"), "Rock/Pop", "Rock; Pop"),
            (FieldRule("slash_rule", "genre"), "Rock / Pop", "Rock / Pop"),
            (FieldRule("slash_rule", "genre"), None, None),
        ],
    )
    def test_operation_matrix(
        self, rule: FieldRule, before: str | None, after: str | None
    ) -> None:
        assert rules.apply_operation(rule, before) == after


class TestRuleChainAndPreview:
    def test_rules_run_in_order_and_later_rules_see_earlier_values(self) -> None:
        template_rules = (
            FieldRule(
                "set",
                "genre",
                "Rock",
                condition=RuleCondition("field_is_empty"),
            ),
            FieldRule("suffix", "genre", " / Indie"),
            FieldRule(
                "replace",
                "genre",
                "Indie",
                find="Rock",
                condition=RuleCondition("field_contains", value="Indie"),
            ),
        )
        outcomes = plan_rules(template_rules, {"genre": None}, "a.mp3")
        assert [outcome.fired for outcome in outcomes] == [True, True, True]
        assert [outcome.after for outcome in outcomes] == [
            "Rock",
            "Rock / Indie",
            "Indie / Indie",
        ]
        assert outcomes[0].changed is True

    def test_unmatched_condition_does_not_fire(self) -> None:
        outcomes = plan_rules(
            (
                FieldRule(
                    "set",
                    "genre",
                    "Rock",
                    condition=RuleCondition("field_is_not_empty"),
                ),
            ),
            {"genre": None},
            "a.mp3",
        )
        assert outcomes[0].fired is False
        assert outcomes[0].changed is False
        assert outcomes[0].after is None

    def test_preview_row_shows_file_field_before_after_and_rule(self) -> None:
        outcome = plan_rules(
            (FieldRule("set", "genre", "Rock"),), {"genre": "Pop"}, "song.mp3"
        )[0]
        row = rules.format_preview_row(outcome)
        assert "song.mp3" in row
        assert "genre" in row
        assert "'Pop'" in row and "'Rock'" in row
        assert "rule 1" in row and "set genre to 'Rock'" in row


class TestApplyOnRealFile:
    def test_dry_run_writes_nothing_and_live_run_matches_preview(
        self, tmp_path: Path
    ) -> None:
        path = _make_mp3(tmp_path / "sample.mp3")
        write_editable_tag(str(path), "genre", "Pop")
        write_editable_tag(str(path), "title", "Old Title")
        template_rules = (
            FieldRule(
                "case",
                "title",
                "upper",
                condition=RuleCondition("field_contains", value="Old"),
            ),
            FieldRule(
                "set",
                "genre",
                "Rock",
                condition=RuleCondition("field_is_not_empty"),
            ),
        )
        before_digest = _digest(path)
        preview = apply_rules(path, template_rules, dry_run=True)
        assert _digest(path) == before_digest
        assert read_editable_tags(str(path))["genre"] == "Pop"

        applied = apply_rules(path, template_rules, dry_run=False)
        assert [o.after for o in applied] == [o.after for o in preview]
        assert read_editable_tags(str(path))["title"] == "OLD TITLE"
        assert read_editable_tags(str(path))["genre"] == "Rock"
        assert _digest(path) != before_digest

    def test_template_round_trips_through_shared_config(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        saved: dict[str, Any] = {}
        monkeypatch.setattr(
            "audio_suite_shared.suite_config.load_value",
            lambda key, default: saved.get(key, default),
        )
        monkeypatch.setattr(
            "audio_suite_shared.suite_config.save_value",
            lambda key, value: saved.__setitem__(key, value),
        )
        from tag_field_updater.utils import config as config_module

        template_name = "Cleanup"
        template_rules = (
            FieldRule(
                "set",
                "genre",
                "Rock",
                condition=RuleCondition("field_is_empty"),
            ),
        )
        saved_template = config_module.save_rule_template(template_name, template_rules)
        assert saved_template == RuleTemplate(template_name, template_rules)
        loaded = config_module.get_rule_template(template_name)
        assert loaded == saved_template
        assert (
            config_module.load_rule_templates()[template_name].rules == template_rules
        )
        assert config_module.delete_rule_template(template_name) is True
        assert config_module.get_rule_template(template_name) is None
        assert config_module.delete_rule_template(template_name) is False

    def test_invalid_saved_template_is_ignored_defensively(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from tag_field_updater.utils import config as config_module

        def fake_load(key: str, default: Any) -> Any:
            if key == config_module.RULE_TEMPLATES_KEY:
                return {
                    "good": {
                        "rules": [
                            {"operation": "set", "field": "genre", "value": "Rock"}
                        ]
                    },
                    "bad": {"rules": [{"operation": "explode", "field": "genre"}]},
                    "empty": {"rules": []},
                }
            return default

        monkeypatch.setattr("audio_suite_shared.suite_config.load_value", fake_load)
        templates = config_module.load_rule_templates()
        assert set(templates) == {"good"}

    def test_save_requires_a_name_and_rules(self) -> None:
        from tag_field_updater.utils import config as config_module

        with pytest.raises(RuleTemplateError, match="needs a name"):
            config_module.save_rule_template("  ", [FieldRule("set", "genre", "x")])
        with pytest.raises(RuleTemplateError, match="at least one rule"):
            config_module.save_rule_template("Name", [])


class TestCliRuleTemplates:
    def _invoke(self, args: list[str]) -> Any:
        from click.testing import CliRunner

        from audio_suite_shared.cli_app import cli as audio_cli

        return CliRunner().invoke(audio_cli, args, catch_exceptions=False)

    def test_save_list_preview_and_apply(self, tmp_path: Path, monkeypatch) -> None:
        saved: dict[str, Any] = {}
        monkeypatch.setattr(
            "audio_suite_shared.suite_config.load_value",
            lambda key, default: saved.get(key, default),
        )
        monkeypatch.setattr(
            "audio_suite_shared.suite_config.save_value",
            lambda key, value: saved.__setitem__(key, value),
        )
        path = _make_mp3(tmp_path / "sample.mp3")
        write_editable_tag(str(path), "genre", "Pop")

        save = self._invoke(
            [
                "tag-update",
                str(tmp_path),
                "--save-template",
                "GenreClean",
                "--rule",
                '{"operation":"set","field":"genre","value":"Rock",'
                '"condition":{"kind":"field_is_not_empty"}}',
            ]
        )
        assert save.exit_code == 0, save.output
        listed = self._invoke(["tag-update", str(tmp_path), "--list-templates"])
        assert listed.exit_code == 0
        assert "GenreClean" in listed.output
        assert "set genre to 'Rock'" in listed.output

        before = _digest(path)
        preview = self._invoke(
            [
                "tag-update",
                str(tmp_path),
                "--template",
                "GenreClean",
                "--preview",
                "--live",
            ]
        )
        assert preview.exit_code == 0, preview.output
        assert "sample.mp3 | genre | 'Pop' -> 'Rock'" in preview.output
        assert "rule 1" in preview.output
        assert _digest(path) == before

        live = self._invoke(
            [
                "tag-update",
                str(tmp_path),
                "--template",
                "GenreClean",
                "--live",
                "--json",
            ]
        )
        assert live.exit_code == 0, live.output
        assert read_editable_tags(str(path))["genre"] == "Rock"

        deleted = self._invoke(
            ["tag-update", str(tmp_path), "--delete-template", "GenreClean"]
        )
        assert deleted.exit_code == 0
        assert "GenreClean" not in saved.get("tag_field_updater_rule_templates", {})

    def test_template_mode_defaults_to_dry_run(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        from tag_field_updater.utils import config as config_module

        saved: dict[str, Any] = {}
        monkeypatch.setattr(
            "audio_suite_shared.suite_config.load_value",
            lambda key, default: saved.get(key, default),
        )
        monkeypatch.setattr(
            "audio_suite_shared.suite_config.save_value",
            lambda key, value: saved.__setitem__(key, value),
        )
        config_module.save_rule_template("Default", [FieldRule("set", "genre", "Rock")])
        path = _make_mp3(tmp_path / "sample.mp3")
        write_editable_tag(str(path), "genre", "Pop")
        before = _digest(path)
        result = self._invoke(["tag-update", str(tmp_path), "--template", "Default"])
        assert result.exit_code == 0, result.output
        assert "defaults to a dry run" in result.output
        assert _digest(path) == before

    def test_unknown_template_is_a_usage_error(self, tmp_path: Path) -> None:
        result = self._invoke(["tag-update", str(tmp_path), "--template", "Missing"])
        assert result.exit_code != 0
        assert "unknown rule template" in result.output
