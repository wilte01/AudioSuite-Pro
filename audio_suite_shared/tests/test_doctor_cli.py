"""Tests for audio_suite_shared.doctor_cli.

Changed in 1.4.0: locks the package-mapping report, the tool-impact list, and
the non-zero exit that makes ``audiosuite doctor`` usable as a pre-flight gate.
Changed in 1.4.1: locks the ``--json`` payload, including the core-count
mapping that keeps ``succeeded`` at 0 on a broken install (PLAN D93), and the
shared origin scan that the CLI's staleness warning reads too (PLAN D94).
Changed in 2.5.0: locks the installation-root provenance and the suite-file
inventory, including that a missing suite-owned file is reported and does
not change the verdict.
Changed in 2.1.0: locks the launcher-interpreter and optional-extra report,
including that a missing extra is reported but does not fail the check.
Changed in 3.3.1: locks the version an installed copy reports - the copy ships
``pyproject.toml`` and no pip package record, which used to read as "not
installed" with an UNKNOWN version.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from click.testing import CliRunner

from audio_suite_shared import (
    cli_app,  # noqa: F401  (registers the commands)
    doctor_cli,
    install_map,
    runtime_check,
    suite_paths,
)
from audio_suite_shared.cli_base import cli
from audio_suite_shared.cli_schema import validate_payload
from audio_suite_shared.doctor_cli import (
    DoctorReport,
    ExtraStatus,
    PackageStatus,
    SuiteFileStatus,
    collect_report,
    doctor_payload,
    extra_statuses,
    interpreter_facts,
    render_report,
)


def _broken_report() -> DoctorReport:
    """Return a report with one healthy package and every failure kind.

    It has a missing package, a version that matches (so the failure is the
    mapping, not staleness) and a command that failed to register, which is the
    shape a partially broken install actually produces.
    """
    return DoctorReport(
        checkout_root=Path("C:/AudioSuite-Pro"),
        declared="1.4.0",
        installed="1.4.0",
        editable=True,
        current_interpreter="C:/Python/python.exe",
        launcher_interpreter="C:/AudioSuite-Pro/.venv/Scripts/python.exe",
        launcher_from_venv=True,
        extras=(
            ExtraStatus(
                tool="audio_refinery",
                label="RNNoise",
                module="pyrnnoise",
                importable=False,
                reason="ModuleNotFoundError: No module named 'pyrnnoise'",
            ),
            ExtraStatus(
                tool="stem_separator",
                label="Demucs",
                module="demucs",
                importable=True,
            ),
        ),
        packages=(
            PackageStatus(
                name="bpm_analyzer",
                state="ok",
                location="C:/AudioSuite-Pro/bpm_analyzer/__init__.py",
                commands=("bpm",),
            ),
            PackageStatus(
                name="spectral_viewer", state="missing", commands=("spectrogram",)
            ),
        ),
        unregistered=(("Audio Fingerprinter", "fingerprint"),),
    )


class TestSharedResolver:
    """``doctor`` and the CLI warning cannot disagree (PLAN D94)."""

    def test_the_result_type_is_the_shared_one(self) -> None:
        assert doctor_cli.PackageStatus is install_map.PackageStatus

    def test_one_origin_scan_drives_both_consumers(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A package the warning names is exactly one doctor reports."""
        root = install_map.checkout_root()
        assert root is not None
        assert "bpm_analyzer" in install_map.checkout_packages(root)

        target = "bpm_analyzer"
        foreign = tmp_path / "site-packages" / target / "__init__.py"
        foreign.parent.mkdir(parents=True)
        foreign.write_text("", encoding="utf-8")
        real_find_spec = importlib.util.find_spec

        def find_spec(name: str, *args, **kwargs):
            if name == target:
                return type("Spec", (), {"origin": str(foreign)})()
            return real_find_spec(name, *args, **kwargs)

        # One seam, so a resolver change cannot satisfy one consumer and not
        # the other.
        monkeypatch.setattr(install_map.importlib.util, "find_spec", find_spec)
        monkeypatch.setattr(runtime_check, "installed_version", lambda: "1.4.1")
        monkeypatch.setattr(runtime_check, "checkout_version", lambda: "1.4.1")
        runtime_check.reset_warning_state()

        warning = runtime_check.stale_install_warning()
        broken = {status.name for status in collect_report().broken_packages}

        assert warning is not None
        assert target in warning
        assert broken == {target}


class TestCollectReport:
    def test_the_live_install_is_healthy(self) -> None:
        if doctor_cli.installed_version() is None:
            pytest.skip("audiosuite-pro is not installed in this interpreter")
        report = collect_report()
        assert report.checkout_root is not None
        assert report.packages, "the report contains no packages"
        assert report.installed is not None
        assert report.broken_packages == []
        assert report.healthy is True

    def test_a_missing_package_is_named_with_the_command_it_breaks(self) -> None:
        def resolve(name: str, root: Path) -> PackageStatus:
            if name == "spectral_viewer":
                return PackageStatus(name=name, state="missing")
            return PackageStatus(
                name=name, state="ok", location=str(root / name / "__init__.py")
            )

        report = collect_report(resolve=resolve)

        assert report.healthy is False
        assert [status.name for status in report.broken_packages] == ["spectral_viewer"]
        text = render_report(report)
        assert "[MISSING] spectral_viewer" in text
        assert "`audiosuite spectrogram`" in text

    def test_a_package_from_another_install_is_reported(self) -> None:
        def resolve(name: str, root: Path) -> PackageStatus:
            if name == "bpm_analyzer":
                return PackageStatus(
                    name=name,
                    state="elsewhere",
                    location=str(root.parent / "site-packages" / name),
                )
            return PackageStatus(name=name, state="ok")

        text = render_report(collect_report(resolve=resolve))

        assert "[ELSEWHERE] bpm_analyzer" in text
        assert "resolves outside the checkout" in text
        assert "`audiosuite bpm`" in text

    def test_a_shared_package_failure_does_not_claim_a_command(self) -> None:
        def resolve(name: str, root: Path) -> PackageStatus:
            if name == "master_driver":
                return PackageStatus(name=name, state="missing")
            return PackageStatus(name=name, state="ok")

        text = render_report(collect_report(resolve=resolve))

        assert "master_driver" in text
        assert "GUI or shared code only" in text

    def test_no_checkout_is_a_structural_problem(self, monkeypatch) -> None:
        monkeypatch.setattr(doctor_cli, "find_pyproject", lambda: None)
        report = collect_report()
        assert report.checkout_root is None
        assert report.healthy is False
        assert "not a source checkout" in render_report(report)

    def test_unknown_versions_say_so_instead_of_inventing_a_verdict(self) -> None:
        """No version pair must not read as either OK or STALE."""
        report = DoctorReport(
            checkout_root=None,
            declared=None,
            installed=None,
            editable=False,
            current_interpreter=sys.executable,
            launcher_interpreter=sys.executable,
            launcher_from_venv=False,
            extras=(ExtraStatus("stem_separator", "Demucs", "demucs", True),),
            packages=(),
            problems=("no pyproject.toml found, so this is not a source checkout",),
        )

        text = render_report(report)

        assert "UNKNOWN" in text
        assert "STALE" not in text
        assert "no .venv" in text, (
            "without a venv the report must say the launchers stay in this "
            "interpreter rather than imply one exists"
        )

    def test_an_empty_scan_fails_loudly(self, monkeypatch, tmp_path: Path) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text("[project]\nversion = '1.4.0'\n", encoding="utf-8")
        monkeypatch.setattr(doctor_cli, "find_pyproject", lambda: pyproject)
        monkeypatch.setattr(doctor_cli, "checkout_packages", lambda _root: [])
        report = collect_report()
        assert report.healthy is False
        assert "scan is broken" in render_report(report)

    def test_a_command_that_failed_to_register_is_listed(self, monkeypatch) -> None:
        monkeypatch.setattr(
            doctor_cli,
            "_unregistered_commands",
            lambda: (("Audio Fingerprinter", "fingerprint"),),
        )
        report = collect_report()

        assert report.healthy is False
        text = render_report(report)
        assert "`audiosuite fingerprint`" in text
        assert "did not register" in text

    def test_a_version_gap_fails_even_when_every_package_maps(
        self, monkeypatch
    ) -> None:
        monkeypatch.setattr(doctor_cli, "installed_version", lambda: "1.0.0")
        report = collect_report()
        assert report.broken_packages == []
        assert report.healthy is False
        text = render_report(report)
        assert "STALE" in text
        assert "uv sync --frozen --all-extras" in text


class TestInstallerCopyVersion:
    """An installed copy ships ``pyproject.toml`` and no pip package record.

    The report answered such a copy with "installed not installed" and
    "version UNKNOWN", which reads as a broken install although every package
    resolved from the folder the user had just installed.
    """

    @staticmethod
    def _resolved(name: str, root: Path) -> PackageStatus:
        return PackageStatus(
            name=name, state="ok", location=str(root / name / "__init__.py")
        )

    def test_the_copy_reports_the_version_its_manifest_declares(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(doctor_cli, "installed_version", lambda: None)

        report = collect_report(resolve=self._resolved)

        assert report.declared is not None
        assert report.installed == report.declared
        assert report.installed_from_manifest is True
        assert report.healthy is True
        text = render_report(report)
        assert "not installed" not in text
        assert "UNKNOWN" not in text
        assert f"installed        {report.declared}" in text
        assert "no package metadata" in text
        assert "version          OK" in text

    def test_the_payload_publishes_the_same_version(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(doctor_cli, "installed_version", lambda: None)

        payload = doctor_payload(
            collect_report(resolve=self._resolved), duration_secs=0.0
        )

        assert validate_payload("doctor", payload) == []
        assert payload["installed_version"] == payload["checkout_version"]
        assert payload["healthy"] is True

    def test_a_pip_record_still_wins_when_one_exists(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A version gap is still measured against what is installed."""
        monkeypatch.setattr(doctor_cli, "installed_version", lambda: "3.2.0")

        report = collect_report(resolve=self._resolved)

        assert report.installed == "3.2.0"
        assert report.installed_from_manifest is False
        assert report.healthy is False
        text = render_report(report)
        assert "STALE" in text
        assert "no package metadata" not in text


class TestDoctorCommand:
    def test_healthy_install_exits_zero(self) -> None:
        result = CliRunner().invoke(cli, ["doctor"])
        assert result.exit_code == 0, result.output
        assert "AudioSuite-Pro doctor" in result.output
        assert "Tools a stale install would break: none" in result.output

    def test_a_broken_report_exits_one_and_shows_the_fix(self, monkeypatch) -> None:
        report = DoctorReport(
            checkout_root=Path("C:/AudioSuite-Pro"),
            declared="1.4.0",
            installed="1.4.0",
            editable=True,
            current_interpreter="C:/Python/python.exe",
            launcher_interpreter="C:/Python/python.exe",
            launcher_from_venv=False,
            extras=(),
            packages=(
                PackageStatus(
                    name="spectral_viewer",
                    state="missing",
                    commands=("spectrogram",),
                ),
            ),
        )
        monkeypatch.setattr(doctor_cli, "collect_report", lambda: report)
        result = CliRunner().invoke(cli, ["doctor"])
        assert result.exit_code == 1
        assert "spectral_viewer" in result.output
        assert "uv sync --frozen --all-extras" in result.output

    def test_command_help_is_documented(self) -> None:
        result = CliRunner().invoke(cli, ["doctor", "--help"])
        assert result.exit_code == 0
        assert "maps every package" in result.output

    def test_the_tool_impact_section_is_always_present(self) -> None:
        packages = tuple(
            PackageStatus(name=name, state="ok") for name in ("alpha", "beta")
        )
        report = DoctorReport(
            checkout_root=Path("C:/AudioSuite-Pro"),
            declared="1.4.0",
            installed="1.4.0",
            editable=True,
            current_interpreter="C:/Python/python.exe",
            launcher_interpreter="C:/Python/python.exe",
            launcher_from_venv=False,
            extras=(),
            packages=packages,
        )
        assert "Tools a stale install would break" in render_report(report)


class TestInterpreterAndExtras:
    """Which interpreter a tool runs in, and whether its engine imports there."""

    def test_a_project_venv_is_named_as_the_launcher_interpreter(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """The launchers re-execute into ``.venv``; doctor must say so."""
        target = tmp_path / ".venv" / "Scripts" / "python.exe"
        monkeypatch.setattr(doctor_cli, "find_venv_interpreter", lambda _root: target)

        current, launcher, from_venv = interpreter_facts(tmp_path)

        assert current == sys.executable
        assert launcher == str(target)
        assert from_venv is True

    def test_without_a_venv_the_launcher_continues_in_this_interpreter(
        self, tmp_path: Path
    ) -> None:
        current, launcher, from_venv = interpreter_facts(tmp_path)

        assert launcher == current == sys.executable
        assert from_venv is False

    def test_extras_are_probed_in_the_launcher_interpreter(self) -> None:
        """Probing this process would answer the wrong question."""
        calls: list[tuple[str, str]] = []

        def probe(module: str, *, python: str) -> str | None:
            calls.append((module, python))
            return None

        statuses = extra_statuses("C:/venv/python.exe", probe=probe)

        assert {
            (status.tool, status.module, status.importable) for status in statuses
        } == {
            # Changed in 2.8.0: REFINE's Noise Reduction stage runs the same
            # model, so the Refinery's extra is probed beside the program's.
            # Changed in 3.6.0: DPDFNet is the Refinery's second neural engine.
            ("audio_refinery", "pyrnnoise", True),
            ("audio_refinery", "dpdfnet", True),
            ("stem_separator", "demucs", True),
        }
        assert {python for _, python in calls} == {"C:/venv/python.exe"}
        assert {module for module, _ in calls} == {"demucs", "dpdfnet", "pyrnnoise"}

    def test_a_missing_extra_is_reported_with_its_install_command(self) -> None:
        report = collect_report(
            extras_probe=lambda module, python: f"ModuleNotFoundError: no {module}"
        )

        text = render_report(report)

        assert "[MISSING]" in text
        assert "uv sync --extra ml" in text
        assert "ModuleNotFoundError" in text
        assert "does not change this check's exit status" in text

    def test_a_missing_extra_does_not_fail_the_check(self) -> None:
        """An optional engine is installable on first use; it is not a defect."""
        if doctor_cli.installed_version() is None:
            pytest.skip("audiosuite-pro is not installed in this interpreter")

        report = collect_report(extras_probe=lambda module, python: "no " + module)

        assert report.healthy is True
        assert report.extras
        assert not any(extra.importable for extra in report.extras)


class TestDoctorPayload:
    """The ``--json`` document reports the same findings as the text report."""

    def test_the_payload_is_schema_valid(self) -> None:
        payload = doctor_payload(_broken_report(), duration_secs=0.008)

        assert validate_payload("doctor", payload) == []
        assert payload["tool"] == payload["command"] == "doctor"
        assert payload["dry_run"] is False

    def test_packages_are_the_cores_items_not_the_report_lines(self) -> None:
        """``total`` is the package count, so ``processed`` means the same."""
        payload = doctor_payload(_broken_report(), duration_secs=1.0)

        assert payload["total"] == payload["processed"] == 2
        assert payload["skipped"] == 0
        assert payload["errors"] == 1
        assert payload["succeeded"] == 1
        assert payload["mapped"] == 1

    def test_the_diagnosis_is_carried_by_declared_extras(self) -> None:
        payload = doctor_payload(_broken_report(), duration_secs=0.0)

        assert payload["healthy"] is False
        assert payload["checkout_version"] == "1.4.0"
        assert payload["installed_version"] == "1.4.0"
        assert payload["editable"] is True
        assert payload["interpreter"] == "C:/Python/python.exe"
        assert payload["launcher_interpreter"].endswith(".venv/Scripts/python.exe")
        assert payload["launcher_from_venv"] is True
        assert payload["extras"] == [
            {
                "tool": "audio_refinery",
                "requirement": "RNNoise",
                "module": "pyrnnoise",
                "extra": "ml",
                "importable": False,
                "reason": "ModuleNotFoundError: No module named 'pyrnnoise'",
            },
            {
                "tool": "stem_separator",
                "requirement": "Demucs",
                "module": "demucs",
                "extra": "ml",
                "importable": True,
                "reason": None,
            },
        ]
        assert payload["problems"] == []
        assert payload["packages"] == [
            {
                "name": "bpm_analyzer",
                "status": "ok",
                "origin": "C:/AudioSuite-Pro/bpm_analyzer/__init__.py",
                "commands": ["bpm"],
            },
            {
                "name": "spectral_viewer",
                "status": "missing",
                "origin": None,
                "commands": ["spectrogram"],
            },
        ]
        assert payload["missing_commands"] == [
            {"tool": "Audio Fingerprinter", "command": "fingerprint"}
        ]

    def test_a_structural_problem_counts_once_and_never_goes_negative(self) -> None:
        report = DoctorReport(
            checkout_root=None,
            declared="1.4.0",
            installed=None,
            editable=False,
            current_interpreter=sys.executable,
            launcher_interpreter=sys.executable,
            launcher_from_venv=False,
            extras=(),
            packages=(),
            problems=("no pyproject.toml found, so this is not a source checkout",),
        )

        payload = doctor_payload(report, duration_secs=0.0)

        assert validate_payload("doctor", payload) == []
        assert payload["total"] == payload["processed"] == 0
        assert payload["errors"] == 1
        assert payload["succeeded"] == 0
        assert payload["problems"] == [report.problems[0]]
        assert payload["mapped"] == 0


class TestDoctorJsonCommand:
    """``doctor --json`` publishes one document and keeps its exit status."""

    def test_a_healthy_install_exits_zero(self) -> None:
        if doctor_cli.installed_version() is None:
            pytest.skip("audiosuite-pro is not installed in this interpreter")

        result = CliRunner().invoke(cli, ["doctor", "--json"])

        assert result.exit_code == 0, result.stderr
        payload = json.loads(result.stdout)
        assert validate_payload("doctor", payload) == []
        assert payload["healthy"] is True
        assert payload["total"] > 0, "the package scan found nothing"
        assert payload["mapped"] == payload["total"]
        assert payload["errors"] == 0

    def test_a_broken_install_exits_one_with_exactly_one_document(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(doctor_cli, "collect_report", _broken_report)

        result = CliRunner().invoke(cli, ["doctor", "--json"])

        assert result.exit_code == 1
        # A second document would break every consumer that parses stdout; the
        # ``SystemExit`` must not be intercepted into an error payload as well.
        assert result.stdout.count('"schema_version"') == 1
        payload = json.loads(result.stdout)
        assert validate_payload("doctor", payload) == []
        assert payload["healthy"] is False
        assert payload["errors"] == 1
        assert payload["missing_commands"] == [
            {"tool": "Audio Fingerprinter", "command": "fingerprint"}
        ]

    def test_a_version_gap_fails_the_verdict_not_the_package_count(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A stale install is unhealthy with zero findings, so the verdict
        cannot be inferred from the counters alone."""
        monkeypatch.setattr(doctor_cli, "installed_version", lambda: "1.0.0")

        result = CliRunner().invoke(cli, ["doctor", "--json"])

        assert result.exit_code == 1
        payload = json.loads(result.stdout)
        assert validate_payload("doctor", payload) == []
        assert payload["installed_version"] == "1.0.0"
        assert payload["errors"] == 0
        assert payload["succeeded"] == payload["total"]
        assert payload["healthy"] is False

    def test_the_human_report_moves_to_stderr(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(doctor_cli, "collect_report", _broken_report)

        result = CliRunner().invoke(cli, ["doctor", "--json"])

        assert "AudioSuite-Pro doctor" in result.stderr
        assert "[MISSING] spectral_viewer" in result.stderr
        assert "AudioSuite-Pro doctor" not in result.stdout

    def test_text_mode_prints_the_report_and_no_document(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(doctor_cli, "collect_report", _broken_report)

        result = CliRunner().invoke(cli, ["doctor"])

        assert result.exit_code == 1
        assert "[MISSING] spectral_viewer" in result.stdout
        assert '"schema_version"' not in result.stdout

    def test_json_then_text_is_text_mode(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """The last of the shared pair wins, exactly as Click parses it."""
        monkeypatch.setattr(doctor_cli, "collect_report", _broken_report)

        result = CliRunner().invoke(cli, ["doctor", "--json", "--text"])

        assert result.exit_code == 1
        assert '"schema_version"' not in result.stdout


class TestSuiteRootReport:
    """The report names the root, the rule behind it, and the suite's files."""

    def test_the_rule_that_answered_the_root_is_named(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setenv(suite_paths.SUITE_ROOT_ENV, str(tmp_path))

        report = collect_report()

        assert report.suite_root == tmp_path.resolve()
        assert report.suite_root_source == suite_paths.ROOT_SOURCE_ENV
        text = render_report(report)
        assert str(tmp_path.resolve()) in text
        assert suite_paths.ROOT_SOURCE_ENV in text

    def test_every_suite_file_is_reported_found_or_missing(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        (tmp_path / "fpcalc.exe").write_bytes(b"")
        monkeypatch.setenv(suite_paths.SUITE_ROOT_ENV, str(tmp_path))

        report = collect_report()
        found = {entry.path: entry.present for entry in report.suite_files}

        assert set(found) == set(doctor_cli.SUITE_FILES)
        assert found["fpcalc.exe"] is True
        assert found["discid.dll"] is False
        text = render_report(report)
        assert "[OK]      fpcalc.exe" in text
        assert "[MISSING] discid.dll" in text

    def test_a_missing_suite_file_does_not_change_the_verdict(self) -> None:
        """A fresh checkout has no config or ``logs/``; neither is a defect."""
        report = collect_report()

        without_files = replace(
            report,
            suite_files=tuple(
                SuiteFileStatus(path=entry.path, present=False)
                for entry in report.suite_files
            ),
        )

        assert not any(entry.present for entry in without_files.suite_files)
        assert without_files.healthy == report.healthy

    def test_the_payload_carries_the_root_and_every_file(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        (tmp_path / "discid.dll").write_bytes(b"MZ")
        monkeypatch.setenv(suite_paths.SUITE_ROOT_ENV, str(tmp_path))

        payload = doctor_payload(collect_report(), duration_secs=0.0)

        assert validate_payload("doctor", payload) == []
        assert payload["suite_root"] == str(tmp_path.resolve())
        assert payload["suite_root_source"] == suite_paths.ROOT_SOURCE_ENV
        assert {entry["path"] for entry in payload["suite_files"]} == set(
            doctor_cli.SUITE_FILES
        )
        present = {entry["path"]: entry["present"] for entry in payload["suite_files"]}
        assert present["discid.dll"] is True
        assert present["logs"] is False
