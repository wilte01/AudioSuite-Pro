"""Contract locks for the Windows installer scaffolding (Route A).

The installer is not built in CI (Inno Setup is a Windows tool), so these
tests are the only thing that keeps ``packaging/build_installer.ps1`` and
``packaging/audiosuite.iss`` honest. They work at two layers:

1. *Static contract* — the two build files carry the documented parameters,
   exclusions and Inno Setup directives. A silent drift here would only
   surface as a broken installer on someone else's machine.
2. *PowerShell behaviour* — the real ``build_installer.ps1`` is dot-sourced
   (so ``Main`` must NOT run) and its functions are exercised against
   synthetic trees: the relocatable CLI shim, the generated shortcut
   include, the bundled-binary assertion, the venv rejection and the
   pyproject version reader.

The end-to-end staging run builds the payload from the requirement allowlist
and asserts what a user would actually receive: tool launchers and guides
present, developer material and private material absent.

Skipped (attributably) where ``pwsh`` is not on PATH, so a Linux collector
still gathers the static layer.

Changed in 2.1.6: the PowerShell runs carry deadlines. ``subprocess.run`` with
no ``timeout`` means a script waiting on something - a prompt, a locked file -
hangs the suite until GitHub's six-hour cap, and the first 3.14 CI leg was
cancelled at 6% in exactly this stretch of the collection order. A timeout
fails the test with the captured output instead.

Changed in 2.7.0: the two bundled binaries are LGPL, so their licence texts and
the provenance record are staged into the payload and locked here. An installer
that ships ``fpcalc.exe`` without the text that licenses it is the defect this
module now prevents.

Changed in 3.3.1: the payload tests move from "these paths are excluded" to the
allowlist and its file-level check, so a file inside a package, ``bin`` or
``licenses`` is refused by name (a package may hold Python modules and the
declared data files only). The redundant binary assertion, the early throws and
the prune-list rescan are gone - one check decides both directions - and the
Store-alias runtime rejection is locked. The CLI shim contract now also pins
its PYTHONPATH line, because `-m` put the working directory on sys.path and the
shim failed with ModuleNotFoundError from any folder but the install root. The
Inno contract pins the uninstaller's PATH cleanup for the same reason: a
`[Registry]` write is never undone by Inno itself, so the entry the install
added outlived the folder it named. The payload list also names the suite
glossary on its own line, so Help > Glossary in a window opens a file the
installer shipped.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKAGING = REPO_ROOT / "packaging"
BUILD_PS1 = PACKAGING / "build_installer.ps1"
ISS = PACKAGING / "audiosuite.iss"

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


#: The runtime secret/config files the installer must never ship. The allowlist
#: keeps them out by omission and ``PruneFiles`` drops the copies inside a
#: package; the end-to-end run here asserts the staged tree, so neither list can
#: quietly lose an entry.
SECRET_FILES = (
    "audio_suite_config.json",
    "audio_suite_config.json.lock",
    "audio_suite_config.key",
    "album_art_config.json",
    "album_art_config.key",
)

#: Binaries the suite needs out of the box (Chromaprint runtime + CD Ripper).
REQUIRED_BINARIES = ("fpcalc.exe", "discid.dll")

#: Root files the payload must carry, because shipped code or the installer
#: reads each one. Mirrors ``build_installer.ps1``'s ``PayloadFiles``; asserted
#: there and here so the list cannot quietly lose an entry.
PAYLOAD_ROOT_FILES = (
    "pyproject.toml",  # [project].version; the checkout marker install_map uses
    "CHANGELOG.md",  # Help > What's New, the full release history
    "LICENSE",  # installer licence page, Help > Licences
    "THIRD_PARTY_NOTICES.md",  # Help > Licences
    *REQUIRED_BINARIES,
)

#: Present in a developer's checkout, absent from every install. ``sale`` is the
#: pre-sale diligence pack and ``.freebuff`` is harness state: both are
#: gitignored, so a copy of the working tree shipped them and nothing noticed.
NOT_PAYLOAD = (
    "sale",
    "utilities",
    "typing_consumer",
    "packaging",
    "tests",
    "documentation/docs",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "README.md",
    "uv.lock",
    ".gitignore",
    ".freebuff",
)

#: Licence texts that must accompany those binaries (both LGPL-2.1). The build
#: script copies this folder into the payload's ``licenses`` folder and refuses
#: a build whose texts are missing, so PROVENANCE.md's digests stay honest.
REQUIRED_LICENCE_FILES = ("Chromaprint-LICENSE.md", "LGPL-2.1.md", "PROVENANCE.md")
LICENCES = PACKAGING / "licenses"

MASTER_DRIVER = "Master_Driver.pyw"

#: Windows PowerShell is accepted when ``pwsh`` is absent: the functions the
#: harness calls use no PowerShell 7 syntax, and a layer that skips on the only
#: operating system the installer targets is a harness that cannot fail.
_PWSH = shutil.which("pwsh") or shutil.which("powershell")

requires_pwsh = pytest.mark.skipif(
    _PWSH is None, reason="no PowerShell on PATH; the behaviour layer cannot run"
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _run_harness(tmp_path: Path, body: str) -> subprocess.CompletedProcess[str]:
    """Run a PowerShell snippet that dot-sources the real build script.

    Args:
        tmp_path: pytest temp directory for the harness file.
        body: PowerShell statements placed after the dot-source.

    Returns:
        The completed process (stdout/stderr captured, UTF-8).
    """
    assert _PWSH is not None
    harness = tmp_path / "harness.ps1"
    script = (
        f"$ErrorActionPreference = 'Stop'\n. '{BUILD_PS1.as_posix()}'\n" + body + "\n"
    )
    harness.write_text(script, encoding="utf-8")
    return subprocess.run(
        [_PWSH, "-NoProfile", "-File", str(harness)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=300,
    )


# ---------------------------------------------------------------------------
# Layer 1 — static contract of build_installer.ps1
# ---------------------------------------------------------------------------


class TestBuildScriptParameters:
    """Every documented switch must exist and be typed as documented."""

    def test_both_build_files_exist(self) -> None:
        assert BUILD_PS1.is_file()
        assert ISS.is_file()

    def test_all_documented_parameters_are_declared(self) -> None:
        text = _read(BUILD_PS1)
        for name in (
            "$Version",
            "$PythonExe",
            "$RuntimeSource",
            "$BundleFFmpeg",
            "$OutputDir",
            "$WorkDir",
            "$IscC",
            "$SkipDeps",
            "$SkipRuntime",
            "$NoCompile",
        ):
            assert name in text, f"{name} missing from the param block"

    def test_the_script_only_runs_main_when_invoked(self) -> None:
        """The dot-source guard is what makes the PowerShell tests possible,
        and what stops a stray call from building a whole installer."""
        text = _read(BUILD_PS1)
        assert "if ($MyInvocation.InvocationName -ne '.')" in text
        assert "Main" in text
        guard_at = text.index("if ($MyInvocation.InvocationName -ne '.')")
        assert "Main" in text[guard_at:]


class TestPayloadAllowlist:
    """The payload is an allowlist, so "only the required files" is provable.

    A filtered copy of the working tree cannot answer that question: every
    file nobody thought to exclude ships, and ``.gitignore`` is invisible to
    robocopy, so ``sale/`` (valuation report, term sheet, mutual NDA) reached
    the staged payload while being absent from the repository.
    """

    def test_every_required_root_file_is_named(self) -> None:
        text = _read(BUILD_PS1)
        for name in PAYLOAD_ROOT_FILES:
            assert f"'{name}'" in text, f"{name} is not named in the payload allowlist"
        assert "'*.pyw'" in text, "the tool launchers are not named in the payload"

    def test_runtime_state_and_bytecode_are_pruned(self) -> None:
        text = _read(BUILD_PS1)
        for pattern in (
            "'*.key'",
            "'*.pyc'",
            "'__pycache__'",
            "'*.tmp.*'",
            "'audio_suite_config.json'",
            "'album_art_config.json'",
            "'refinery_settings.json'",
            "'tag_prefs.json'",
        ):
            assert pattern in text, f"{pattern} is not pruned from staging"

    def test_the_data_a_shipped_code_folder_may_hold_is_named(self) -> None:
        """A file that is not a module and is not named here fails the build."""
        text = _read(BUILD_PS1)
        for name in (
            "cli_schema.json",
            "py.typed",
            "refinery_settings.default.json",
            "MANIFEST.toml",
        ):
            assert f"'{name}'" in text, f"{name} is not named as payload data"
        assert "function Assert-PayloadFilesAreRequired" in text

    def test_the_build_asserts_the_payload_in_both_directions(self) -> None:
        text = _read(BUILD_PS1)
        main_at = text.index("function Main")
        assert "Assert-PayloadIsExactlyRequired -AppDir" in text[main_at:]
        assert "no requirement names" in text
        assert "missing required entries" in text


class TestBundledLicencePayload:
    """The LGPL texts must travel with the binaries they cover."""

    def test_every_licence_text_is_committed_and_non_empty(self) -> None:
        for name in REQUIRED_LICENCE_FILES:
            path = LICENCES / name
            assert path.is_file(), f"{name} is missing from packaging/licenses"
            assert path.stat().st_size > 0, f"{name} is empty"

    def test_the_build_stages_and_names_every_licence_text(self) -> None:
        text = _read(BUILD_PS1)
        assert "Copy-LicenceTexts" in text
        assert "'licenses'" in text
        for name in REQUIRED_LICENCE_FILES:
            assert f"'{name}'" in text, f"{name} is not staged by the build script"

    def test_the_shipped_lgpl_text_is_the_licence_it_claims_to_be(self) -> None:
        text = _read(LICENCES / "LGPL-2.1.md")
        assert "GNU LESSER GENERAL PUBLIC LICENSE" in text
        assert "Version 2.1" in text

    def test_the_recorded_digests_are_the_committed_files_digests(self) -> None:
        """A drifted record is worse than none: it is believed."""
        text = _read(LICENCES / "PROVENANCE.md")
        for name in REQUIRED_BINARIES:
            digest = hashlib.sha256((REPO_ROOT / name).read_bytes()).hexdigest()
            assert digest in text, (
                f"{name}'s SHA-256 has drifted from PROVENANCE.md; update the "
                "record in the change that replaces the binary"
            )

    def test_the_record_names_the_archives_it_was_verified_against(self) -> None:
        text = _read(LICENCES / "PROVENANCE.md")
        for archive in (
            "chromaprint-fpcalc-1.6.1-windows-x86_64.zip",
            "libdiscid-0.6.5-win.zip",
        ):
            assert archive in text
        assert "x64" in text, "the 32/64-bit distinction is part of the record"


class TestCliShimContract:
    """The CLI entry point must survive relocation to any install path."""

    def test_the_shim_resolves_the_runtime_relative_to_itself(self) -> None:
        text = _read(BUILD_PS1)
        assert "%~dp0" in text
        assert "..\\runtime\\python.exe" in text

    def test_the_shim_uses_the_console_interpreter(self) -> None:
        """pythonw.exe would swallow stdout, breaking CLI/headless output."""
        text = _read(BUILD_PS1)
        assert "-m audio_suite_shared.cli_app" in text
        shim_block = text[
            text.index("$shim = @'") : text.index("'@", text.index("$shim = @'"))
        ]
        assert "pythonw" not in shim_block

    def test_the_shim_puts_the_install_root_on_pythonpath(self) -> None:
        """`-m` adds the working directory, not the install folder, to sys.path.

        Without this the installed shim failed with ModuleNotFoundError from
        every folder but the install root.
        """
        text = _read(BUILD_PS1)
        assert 'set "PYTHONPATH=%SUITE_ROOT%;%PYTHONPATH%"' in text
        shim_block = text[
            text.index("$shim = @'") : text.index("'@", text.index("$shim = @'"))
        ]
        assert 'set "SUITE_ROOT=%~dp0.."' in shim_block
        assert "setlocal" in shim_block, (
            "the shim must not change the caller's PYTHONPATH"
        )


class TestShortcutGeneration:
    """Start Menu entries come from the staged launchers, not a hand list."""

    def test_master_driver_is_excluded_from_the_generated_include(self) -> None:
        text = _read(BUILD_PS1)
        assert "$_.Name -ne 'Master_Driver.pyw'" in text

    def test_generated_include_uses_semicolon_comments(self) -> None:
        """'#' is an ISPP directive; a '#' comment would break compilation."""
        text = _read(BUILD_PS1)
        assert "'; Generated by build_installer.ps1" in text
        marker = text.index("$lines.Add('; Generated by build_installer.ps1")
        tail = text[marker : text.index("\nfunction", marker)]
        assert "# " not in tail

    def test_an_empty_launcher_scan_is_refused_loudly(self) -> None:
        text = _read(BUILD_PS1)
        assert "refusing to write an empty shortcuts include" in text

    def test_display_names_are_spaced_from_the_file_stem(self) -> None:
        assert "-replace '_', ' '" in _read(BUILD_PS1)


class TestRuntimeSourceContract:
    """A virtualenv cannot be relocated, so it must be rejected up front."""

    def test_a_pyvenv_cfg_is_rejected(self) -> None:
        text = _read(BUILD_PS1)
        assert "pyvenv.cfg" in text
        assert "not relocatable" in text

    def test_both_interpreters_are_required(self) -> None:
        text = _read(BUILD_PS1)
        assert "python.exe" in text
        assert "pythonw.exe" in text
        assert "no pythonw.exe" in text


# ---------------------------------------------------------------------------
# Layer 1 — static contract of audiosuite.iss
# ---------------------------------------------------------------------------


class TestInnoSetupContract:
    def test_the_install_is_per_user_and_writable(self) -> None:
        """The suite writes config/logs next to its own source tree, so the
        install location must be user-writable without elevation."""
        text = _read(ISS)
        assert "PrivilegesRequired=lowest" in text
        assert "DefaultDirName={localappdata}\\AudioSuite-Pro" in text

    def test_the_appid_is_stable(self) -> None:
        text = _read(ISS)
        assert "AppId={{B7F2C1E4-5A3D-4E9B-8C6F-1D2E3F4A5B6C}" in text

    def test_the_version_is_injected_with_a_compile_time_fallback(self) -> None:
        text = _read(ISS)
        assert "#ifndef AppVersion" in text
        assert "#define AppVersion" in text
        assert "AppVersion={#AppVersion}" in text

    def test_the_staged_payload_is_installed_recursively(self) -> None:
        text = _read(ISS)
        assert 'Source: "{#StagingDir}\\*"' in text
        assert "recursesubdirs" in text
        assert "createallsubdirs" in text

    def test_master_driver_icon_and_generated_shortcuts_are_declared(self) -> None:
        text = _read(ISS)
        assert 'Parameters: """{app}\\{#MasterLauncher}"""' in text
        assert "#include ShortcutsFile" in text

    def test_the_glossary_ships_beside_the_tool_guides(self) -> None:
        """Help > Glossary opens a suite-level page, not a tool's folder."""
        text = _read(BUILD_PS1)
        assert "$script:PayloadGuideGlobs = @(" in text
        assert "documentation/user_guides/individual_programs/*/*.docx" in text
        assert "documentation/user_guides/reference/Glossary.docx" in text
        # A named requirement, not a file that happens to be staged.
        assert "carries no glossary" in text

    def test_the_cli_reference_is_still_left_out(self) -> None:
        """The one suite-level page a window opens must not drag in its sibling."""
        text = _read(BUILD_PS1)
        assert "reference/CLI_Commands_Reference.docx" not in text

    def test_the_cli_shim_is_put_on_the_user_path(self) -> None:
        text = _read(ISS)
        assert 'Root: HKCU; Subkey: "Environment"' in text
        assert 'ValueName: "Path"' in text
        assert "{app}\\bin" in text
        assert "NeedsAddPath" in text

    def test_uninstall_removes_the_path_entry_the_install_added(self) -> None:
        """Inno never undoes a `[Registry]` Path write, so `[Code]` must.

        The entry named a folder the uninstall had just deleted, and every
        shell started afterwards inherited it: the dead PATH entry found by
        hand on 2026-12-11. ``uninsdeletevalue`` is not the fix - it deletes
        the whole ``Path`` value, not this one entry.
        """
        text = _read(ISS)
        code = text[text.index("[Code]") :]
        assert "procedure CurUninstallStepChanged" in code
        assert "CurUninstallStep = usPostUninstall" in code
        assert "RemoveInstalledPathEntry" in code
        assert "function RemovePathEntry" in code
        # The removal names exactly the entry the install added, and writes the
        # value back with its own type so %USERPROFILE% still expands.
        assert "ExpandConstant('{app}\\bin')" in code
        path_write = "RegWriteExpandStringValue(HKEY_CURRENT_USER, 'Environment'"
        assert path_write in code
        # The flag that would be the wrong fix must never join that entry.
        registry = text[text.index("[Registry]") : text.index("[Run]")]
        assert "uninsdeletevalue" not in registry

    def test_a_postinstall_launch_is_offered(self) -> None:
        text = _read(ISS)
        assert "[Run]" in text
        assert "postinstall" in text
        assert "skipifsilent" in text

    def test_the_licence_is_read_from_the_staged_payload(self) -> None:
        text = _read(ISS)
        assert "LicenseFile={#StagingDir}\\LICENSE" in text
        assert "FileExists(AddBackslash(StagingDir)" in text


# ---------------------------------------------------------------------------
# Layer 2 — PowerShell behaviour (real script, dot-sourced)
# ---------------------------------------------------------------------------


@requires_pwsh
class TestPowerShellFunctions:
    def test_dot_sourcing_does_not_build_an_installer(self, tmp_path: Path) -> None:
        result = _run_harness(tmp_path, 'Write-Output "DOT-SOURCED-OK"')
        assert result.returncode == 0, result.stderr
        assert "DOT-SOURCED-OK" in result.stdout
        assert "[START] Building" not in result.stdout

    def test_get_project_version_reads_pyproject(self, tmp_path: Path) -> None:
        with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
            expected = tomllib.load(handle)["project"]["version"]
        body = (
            "$v = Get-ProjectVersion -PythonExe "
            f"'{sys.executable}' "
            f"-PyProject '{(REPO_ROOT / 'pyproject.toml').as_posix()}'\n"
            'Write-Output "VERSION=$v"'
        )
        result = _run_harness(tmp_path, body)
        assert result.returncode == 0, result.stderr
        assert f"VERSION={expected}" in result.stdout

    def test_cli_shim_is_relocatable(self, tmp_path: Path) -> None:
        bin_dir = tmp_path / "bin"
        body = (
            f"$shim = New-CliShim -BinDir '{bin_dir.as_posix()}'\n"
            'Write-Output "SHIM=$shim"'
        )
        result = _run_harness(tmp_path, body)
        assert result.returncode == 0, result.stderr
        shim = tmp_path / "bin" / "audiosuite.cmd"
        assert shim.is_file()
        content = shim.read_text(encoding="ascii")
        assert "%~dp0" in content
        assert "..\\runtime\\python.exe" in content
        assert "-m audio_suite_shared.cli_app" in content
        assert "pythonw" not in content
        assert 'set "SUITE_ROOT=%~dp0.."' in content
        assert 'set "PYTHONPATH=%SUITE_ROOT%;%PYTHONPATH%"' in content

    def test_shortcut_include_lists_launchers_but_not_master_driver(
        self, tmp_path: Path
    ) -> None:
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        for name in (MASTER_DRIVER, "Audio_Refinery.pyw", "Tag_Editor.pyw"):
            (app_dir / name).write_text("", encoding="utf-8")
        (app_dir / "not_a_launcher.txt").write_text("", encoding="utf-8")
        shortcuts = tmp_path / "shortcuts.iss"
        body = (
            f"New-InstallerShortcutsInclude -AppDir '{app_dir.as_posix()}' "
            f"-ShortcutsPath '{shortcuts.as_posix()}' | Out-Null"
        )
        result = _run_harness(tmp_path, body)
        assert result.returncode == 0, result.stderr
        text = shortcuts.read_text(encoding="ascii")
        assert "Audio Refinery" in text
        assert "Tag Editor" in text
        assert "Master_Driver.pyw" not in text
        assert "not_a_launcher" not in text
        assert text.startswith("; Generated by build_installer.ps1")
        for line in text.splitlines():
            assert not line.startswith("#"), f"ISPP directive leaked: {line!r}"

    def test_shortcut_include_refuses_an_empty_launcher_set(
        self, tmp_path: Path
    ) -> None:
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        (app_dir / MASTER_DRIVER).write_text("", encoding="utf-8")
        shortcuts = tmp_path / "shortcuts.iss"
        body = (
            f"New-InstallerShortcutsInclude -AppDir '{app_dir.as_posix()}' "
            f"-ShortcutsPath '{shortcuts.as_posix()}'"
        )
        result = _run_harness(tmp_path, body)
        assert result.returncode != 0
        clean_stderr = _strip_ansi(result.stderr)
        assert "empty shortcuts include" in clean_stderr
        assert not shortcuts.exists()

    def test_licence_texts_are_staged_into_the_payload(self, tmp_path: Path) -> None:
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        src = tmp_path / "src_licenses"
        src.mkdir()
        for name in REQUIRED_LICENCE_FILES:
            (src / name).write_text(name + "\n", encoding="utf-8")
        body = (
            f"Copy-LicenceTexts -AppDir '{app_dir.as_posix()}' "
            f"-SourceDir '{src.as_posix()}'\n"
            'Write-Output "LICENCES-COPIED"'
        )
        result = _run_harness(tmp_path, body)
        assert result.returncode == 0, result.stderr
        assert "LICENCES-COPIED" in result.stdout
        for name in REQUIRED_LICENCE_FILES:
            staged = app_dir / "licenses" / name
            assert staged.read_text(encoding="utf-8").strip() == name

    def test_a_missing_licence_text_refuses_the_build(self, tmp_path: Path) -> None:
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        src = tmp_path / "src_licenses"
        src.mkdir()
        (src / "LGPL-2.1.md").write_text("text\n", encoding="utf-8")
        body = (
            f"Copy-LicenceTexts -AppDir '{app_dir.as_posix()}' "
            f"-SourceDir '{src.as_posix()}'"
        )
        result = _run_harness(tmp_path, body)
        assert result.returncode != 0
        clean = _strip_ansi(result.stderr)
        assert "Chromaprint-LICENSE.md" in clean
        assert "missing" in clean.lower()

    def test_resolve_runtime_source_rejects_a_venv(self, tmp_path: Path) -> None:
        venv = tmp_path / "venv"
        venv.mkdir()
        (venv / "python.exe").write_bytes(b"stub")
        (venv / "pythonw.exe").write_bytes(b"stub")
        (venv / "pyvenv.cfg").write_text("home = C:\\Python\n", encoding="utf-8")
        body = f"Resolve-RuntimeSource -Explicit '{venv.as_posix()}'"
        result = _run_harness(tmp_path, body)
        assert result.returncode != 0
        assert "not relocatable" in _strip_ansi(result.stderr)

    def test_resolve_runtime_source_rejects_a_store_alias_folder(
        self, tmp_path: Path
    ) -> None:
        """The Store keeps python.exe/pythonw.exe in WindowsApps as links to the
        Python manager, with no standard library beside them."""
        alias = tmp_path / "WindowsApps"
        alias.mkdir()
        (alias / "python.exe").write_bytes(b"")
        (alias / "pythonw.exe").write_bytes(b"")
        body = f"Resolve-RuntimeSource -Explicit '{alias.as_posix()}'"
        result = _run_harness(tmp_path, body)
        assert result.returncode != 0
        assert "Lib\\os.py" in _strip_ansi(result.stderr)

    def test_resolve_runtime_source_rejects_venv_pyvenv_in_parent(
        self, tmp_path: Path
    ) -> None:
        venv = tmp_path / ".venv"
        scripts = venv / "Scripts"
        scripts.mkdir(parents=True)
        (scripts / "python.exe").write_bytes(b"stub")
        (scripts / "pythonw.exe").write_bytes(b"stub")
        (venv / "pyvenv.cfg").write_text("home = C:\\Python\n", encoding="utf-8")
        body = f"Resolve-RuntimeSource -Explicit '{scripts.as_posix()}'"
        result = _run_harness(tmp_path, body)
        assert result.returncode != 0
        assert "not relocatable" in _strip_ansi(result.stderr)

    def test_resolve_runtime_source_accepts_a_plain_runtime(
        self, tmp_path: Path
    ) -> None:
        runtime = tmp_path / "runtime"
        runtime.mkdir()
        (runtime / "python.exe").write_bytes(b"stub")
        (runtime / "pythonw.exe").write_bytes(b"stub")
        (runtime / "Lib").mkdir()
        (runtime / "Lib" / "os.py").write_text("", encoding="utf-8")
        body = (
            f"$src = Resolve-RuntimeSource -Explicit '{runtime.as_posix()}'\n"
            'Write-Output "SRC=$src"'
        )
        result = _run_harness(tmp_path, body)
        assert result.returncode == 0, result.stderr
        resolved = result.stdout.split("SRC=", 1)[1].strip().replace("\\", "/")
        assert resolved == runtime.as_posix()


def _make_fake_repo(root: Path) -> None:
    """A miniature checkout: every required entry, plus every kind of junk.

    The junk is what a filtered copy of a working tree ships by accident: the
    private diligence pack, dev tooling, untracked harness state, per-user
    config, bytecode and the docs sources.

    Args:
        root: Directory to build the synthetic repository in.
    """
    required = (
        MASTER_DRIVER,
        "Tool_A.pyw",
        *PAYLOAD_ROOT_FILES,
        "toolpkg/__init__.py",
        "toolpkg/core.py",
        "toolpkg/refinery_settings.default.json",
        "plugins/example_plugin/MANIFEST.toml",
        "plugins/example_plugin/__init__.py",
        "documentation/user_guides/individual_programs/tool_a/Tool_A_User_Guide.docx",
        "documentation/user_guides/reference/Glossary.docx",
    )
    junk = (
        "toolpkg/tests/test_core.py",
        "toolpkg/__pycache__/core.cpython-311.pyc",
        "toolpkg/audio_suite_config.json",
        "toolpkg/album_art_config.key",
        "toolpkg/tag_prefs.json",
        "tests/__init__.py",
        "tests/test_root.py",
        "sale/Term_Sheet.md",
        "utilities/release.py",
        "typing_consumer/consumer.py",
        "logs/tool.log",
        ".git/config",
        ".freebuff/project.json",
        ".venv/pyvenv.cfg",
        "AGENTS.md",
        "README.md",
        "uv.lock",
        "documentation/docs/index.md",
        "documentation/user_guides/individual_programs/tool_a/images/setup.png",
        "documentation/user_guides/individual_programs/tool_a/Tool_A_User_Guide.md",
        "packaging/audiosuite.iss",
    )
    for relative in required + junk:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(relative + "\n", encoding="utf-8")


@requires_pwsh
class TestPayloadStagingBehaviour:
    """The real script, dot-sourced, staging a synthetic tree.

    ``$script:RepoRoot`` is reassigned in the harness, so the staging and the
    assertion are exercised without copying the real repository.
    """

    @staticmethod
    def _stage(tmp_path: Path) -> Path:
        repo = tmp_path / "repo"
        app = tmp_path / "app"
        _make_fake_repo(repo)
        body = (
            f"$script:RepoRoot = '{repo.as_posix()}'\n"
            f"Copy-SuiteTree -Destination '{app.as_posix()}'\n"
            'Write-Output "STAGED"'
        )
        result = _run_harness(tmp_path, body)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "STAGED" in result.stdout
        return app

    def test_the_staged_tree_holds_the_required_entries(self, tmp_path: Path) -> None:
        app = self._stage(tmp_path)
        for name in (*PAYLOAD_ROOT_FILES, MASTER_DRIVER, "Tool_A.pyw", "toolpkg"):
            assert (app / name).exists(), f"{name} was not staged"
        guide = app / "documentation/user_guides/individual_programs/tool_a"
        assert (guide / "Tool_A_User_Guide.docx").is_file()
        assert (app / "plugins/example_plugin/MANIFEST.toml").is_file()

        # The same staging run, read the other way: nothing else arrived.
        for name in (
            "sale",
            "utilities",
            "typing_consumer",
            "tests",
            "logs",
            "packaging",
            ".git",
            ".freebuff",
            ".venv",
            "AGENTS.md",
            "README.md",
            "uv.lock",
        ):
            assert not (app / name).exists(), f"{name} reached the staged payload"
        for name in (
            "toolpkg/tests",
            "toolpkg/__pycache__",
            "toolpkg/audio_suite_config.json",
            "toolpkg/album_art_config.key",
            "documentation/docs",
            "documentation/user_guides/individual_programs/tool_a/images",
            "documentation/user_guides/individual_programs/tool_a/Tool_A_User_Guide.md",
        ):
            assert not (app / name).exists(), f"{name} reached the staged payload"

    @staticmethod
    def _assert_harness(
        tmp_path: Path, extra: str = ""
    ) -> subprocess.CompletedProcess[str]:
        """Stage the synthetic repo, add the build's own folders, then assert.

        Args:
            tmp_path: pytest temp directory for the harness file and trees.
            extra: PowerShell run after staging and before the assertion.

        Returns:
            The completed process; the caller decides what a pass means.
        """
        repo = tmp_path / "repo"
        app = tmp_path / "app"
        _make_fake_repo(repo)
        body = "\n".join(
            filter(
                None,
                [
                    f"$script:RepoRoot = '{repo.as_posix()}'",
                    f"$app = '{app.as_posix()}'",
                    "Copy-SuiteTree -Destination $app",
                    "$bin = New-Item -ItemType Directory -Force "
                    "-Path (Join-Path $app 'bin')",
                    "Set-Content -LiteralPath "
                    "(Join-Path $bin.FullName 'audiosuite.cmd') -Value 'x'",
                    "$licences = New-Item -ItemType Directory -Force "
                    "-Path (Join-Path $app 'licenses')",
                    "Set-Content -LiteralPath "
                    "(Join-Path $licences.FullName 'LGPL-2.1.md') -Value 'x'",
                    "New-Item -ItemType Directory -Force "
                    "-Path (Join-Path $app 'runtime') | Out-Null",
                    extra,
                    "Assert-PayloadIsExactlyRequired -AppDir $app",
                ],
            )
        )
        return _run_harness(tmp_path, body)

    def test_the_assertion_accepts_the_list_then_names_a_stray(
        self, tmp_path: Path
    ) -> None:
        """One run proves both halves: a check that only ever fails is as
        useless as one that only ever passes."""
        extra = "\n".join(
            [
                "Assert-PayloadIsExactlyRequired -AppDir $app",
                'Write-Output "PAYLOAD-OK"',
                "Set-Content -LiteralPath (Join-Path $app 'stray.txt') -Value 'x'",
            ]
        )
        result = self._assert_harness(tmp_path, extra)
        assert "PAYLOAD-OK" in result.stdout, result.stdout + result.stderr
        assert result.returncode != 0
        clean = _strip_ansi(result.stderr)
        assert "stray.txt" in clean
        assert "no requirement names" in clean

    def test_the_assertion_names_a_missing_required_file(self, tmp_path: Path) -> None:
        extra = "Remove-Item -LiteralPath (Join-Path $app 'CHANGELOG.md')"
        result = self._assert_harness(tmp_path, extra)
        assert result.returncode != 0
        clean = _strip_ansi(result.stderr)
        assert "CHANGELOG.md" in clean
        assert "missing required entries" in clean

    def test_the_assertion_names_a_stray_documentation_file(
        self, tmp_path: Path
    ) -> None:
        extra = "\n".join(
            [
                "$docs = Join-Path $app 'documentation/docs'",
                "New-Item -ItemType Directory -Force -Path $docs | Out-Null",
                "Set-Content -LiteralPath (Join-Path $docs 'index.md') -Value 'x'",
            ]
        )
        result = self._assert_harness(tmp_path, extra)
        assert result.returncode != 0
        clean = _strip_ansi(result.stderr)
        assert "documentation/docs/index.md" in clean

    def test_the_assertion_reaches_inside_the_folders_it_names(
        self, tmp_path: Path
    ) -> None:
        """A package, ``bin`` and ``licenses`` are approved as names, so a file
        inside one is only caught by the file-level sweep."""
        extra = "\n".join(
            [
                "Set-Content -LiteralPath "
                "(Join-Path $app 'toolpkg/notes.txt') -Value 'x'",
                "Set-Content -LiteralPath "
                "(Join-Path $app 'toolpkg/album_art_config.json.tmp') -Value 'x'",
                "Set-Content -LiteralPath (Join-Path $app 'bin/notes.txt') -Value 'x'",
            ]
        )
        result = self._assert_harness(tmp_path, extra)
        assert result.returncode != 0
        clean = _strip_ansi(result.stderr)
        for name in (
            "toolpkg/notes.txt",
            "toolpkg/album_art_config.json.tmp",
            "bin/notes.txt",
        ):
            assert name in clean


# ---------------------------------------------------------------------------
# Layer 3 — end-to-end staging of the real tree
# ---------------------------------------------------------------------------


@requires_pwsh
class TestFullStaging:
    """What an installed user would actually receive, minus the runtime."""

    def test_the_payload_carries_everything_the_suite_needs(
        self, tmp_path: Path
    ) -> None:
        work = tmp_path / "work"
        out = tmp_path / "dist"
        # A relocatable runtime needs python.exe + pythonw.exe stubs and no
        # pyvenv.cfg.  The real tree is too expensive, but a two-file stub
        # exercises the full staging path including Copy-RuntimeTree.
        runtime_src = tmp_path / "runtime_src"
        runtime_src.mkdir()
        (runtime_src / "python.exe").write_bytes(b"stub")
        (runtime_src / "pythonw.exe").write_bytes(b"stub")
        (runtime_src / "Lib").mkdir()
        (runtime_src / "Lib" / "os.py").write_text("", encoding="utf-8")
        result = subprocess.run(
            [
                _PWSH,
                "-NoProfile",
                "-File",
                str(BUILD_PS1),
                "-SkipDeps",
                "-NoCompile",
                "-RuntimeSource",
                str(runtime_src),
                "-PythonExe",
                sys.executable,
                "-WorkDir",
                str(work),
                "-OutputDir",
                str(out),
            ],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            cwd=REPO_ROOT,
            timeout=900,
        )
        assert result.returncode == 0, result.stdout + result.stderr

        app = work / "app"
        # Only the required files: the private diligence pack, the dev tooling,
        # the docs sources and the working tree's untracked state stay behind.
        for name in NOT_PAYLOAD:
            assert not (app / name).exists(), f"{name} reached the staged payload"

        guides = sorted((app / "documentation").rglob("*.docx"))
        assert guides, "no user guides were staged; the Help button opens nothing"
        # Every per-tool guide ships, plus the one suite-level page a window
        # opens; the CLI reference and the suite-overview documents stay out.
        per_tool = REPO_ROOT / "documentation/user_guides/individual_programs"
        assert len(guides) == len(list(per_tool.rglob("*.docx"))) + 1
        glossary = app / "documentation" / "user_guides" / "reference" / "Glossary.docx"
        assert glossary.is_file(), "Help > Glossary would open nothing"
        assert not list((app / "documentation").rglob("*.png"))
        assert not list((app / "documentation").rglob("*.py"))

        assert (app / MASTER_DRIVER).is_file()
        assert (app / "pyproject.toml").is_file()
        assert (app / "LICENSE").is_file()
        for name in REQUIRED_BINARIES:
            assert (app / name).is_file(), f"{name} missing from the staged payload"

        for name in REQUIRED_LICENCE_FILES:
            staged = app / "licenses" / name
            assert staged.is_file(), f"{name} missing from the licenses folder"
            assert staged.stat().st_size > 0, f"{name} was staged empty"

        assert (app / "runtime" / "python.exe").is_file()
        assert (app / "runtime" / "pythonw.exe").is_file()

        shim = app / "bin" / "audiosuite.cmd"
        assert shim.is_file()
        assert "%~dp0" in shim.read_text(encoding="ascii")

        shortcuts = work / "shortcuts.iss"
        assert shortcuts.is_file()
        shortcut_text = shortcuts.read_text(encoding="ascii")
        assert "Audio Refinery" in shortcut_text
        assert MASTER_DRIVER not in shortcut_text

        # No secret or cache payload may ship to a user's machine.
        shipped = {p.name for p in app.rglob("*") if p.is_file()}
        for name in SECRET_FILES:
            assert name not in shipped, f"secret {name} reached the staged payload"
        assert not any(name.endswith(".key") for name in shipped)
        assert not any("__pycache__" in p.parts for p in app.rglob("*"))
        assert not any("packaging" in p.parts for p in app.rglob("*"))
        assert not any(p.suffix in {".pyc", ".pyo"} for p in app.rglob("*"))
