# Building the Windows Installer

AudioSuite-Pro ships as a self-contained Windows installer built with
[Inno Setup 6](https://jrsoftware.org/isinfo.php). The build script stages a
relocatable CPython runtime, the first-party source tree and all runtime
dependencies into a single directory, then compiles the installer from that
payload.

## Prerequisites

* **Python 3.11 or newer** with `uv` (the build script uses `uv python find` to
  locate a relocatable CPython runtime — whatever version `uv` has available).
* **Inno Setup 6.3+** — install with `winget install JRSoftware.InnoSetup`.
  The build script searches the default install paths; pass `-IscC` if you
  installed it elsewhere.
* **ffmpeg and ffprobe on PATH** (for runtime). These are NOT bundled by
  default — the installer documents them as a prerequisite. Pass
  `-BundleFFmpeg <dir>` to bundle them (see below).

## Quick start

From the repository root:

```pwsh
pwsh -File packaging\build_installer.ps1
```

This stages the suite, copies the runtime from `uv python find`,
installs dependencies into the bundled runtime, generates the Start Menu
shortcuts, and compiles the installer. The output lands in
`packaging\dist\AudioSuite-Pro-Setup-<version>.exe`.

To stage only (no Inno Setup compile):

```pwsh
pwsh -File packaging\build_installer.ps1 -NoCompile
```

The staged payload is in `packaging\build\app\` — you can inspect it before
compiling.

## Parameters

| Parameter | Default | Description |
|---|---|---|
| `-Version` | Read from `pyproject.toml` | Installer version string (e.g. `1.0.0`). |
| `-PythonExe` | `.venv\Scripts\python.exe` or `python` on PATH | Python used to read `pyproject.toml`. |
| `-RuntimeSource` | `uv python find` | Path to a relocatable CPython install (directory containing `python.exe` + `pythonw.exe`). |
| `-BundleFFmpeg` | *(none)* | Path to a directory containing `ffmpeg.exe` + `ffprobe.exe` to bundle in `bin\`. |
| `-OutputDir` | `packaging\dist` | Where the compiled `.exe` is written. |
| `-WorkDir` | `packaging\build` | Staging working directory. |
| `-IscC` | Auto-detected | Path to `ISCC.exe` if not in the default location. |
| `-SkipDeps` | `$false` | Skip `pip install` into the bundled runtime (useful for re-runs). |
| `-SkipRuntime` | `$false` | Skip copying the Python runtime (requires a previously staged runtime). |
| `-NoCompile` | `$false` | Stage the payload only; do not run Inno Setup. |

### Examples

```pwsh
# Use a specific Python runtime (not the uv-managed one)
pwsh -File packaging\build_installer.ps1 -RuntimeSource C:\python-build-standalone\cpython-3.14

# Bundle ffmpeg/ffprobe from a local install
pwsh -File packaging\build_installer.ps1 -BundleFFmpeg "C:\ffmpeg\bin"

# Stage only, then compile manually
pwsh -File packaging\build_installer.ps1 -NoCompile
ISCC.exe /DAppVersion=1.0.0 /DStagingDir="packaging\build\app" /DOutputDir="packaging\dist" packaging\audiosuite.iss
```

## What happens during a build

1. **Version resolution** — reads `[project].version` from `pyproject.toml`
   using the build interpreter.
2. **Suite staging** — builds `packaging\build\app\` from a **requirement
   allowlist**, never from a copy of the working tree. Staged: every root
   `*.pyw` launcher, every first-party package (a root directory holding an
   `__init__.py`), `plugins\`, the `*.docx` user guides, and the root files
   shipped code or the installer reads — `pyproject.toml`, `CHANGELOG.md`,
   `LICENSE`, `THIRD_PARTY_NOTICES.md`, `fpcalc.exe`, `discid.dll`. Bytecode,
   per-package `tests\` and the per-user state the suite writes on first run
   (config, key files, logs) are pruned from every staged directory. Nothing
   else is copied: a filtered copy of the tree also ships whatever
   `.gitignore` hides, because robocopy never reads it.
   `Assert-PayloadIsExactlyRequired` (step 9) then proves both directions —
   nothing required is missing, and nothing else is present.
3. **Runtime staging** — copies the CPython runtime into
   `packaging\build\app\runtime\`. Virtualenvs are rejected (their
   `pyvenv.cfg` bakes in absolute paths and cannot be relocated).
4. **Dependency installation** — reads `[project].dependencies` plus the
   `analysis` and `cd-ripping` optional extras from `pyproject.toml` and
   installs them into the bundled runtime's `Lib\site-packages`.
5. **CLI shim** — writes `packaging\build\app\bin\audiosuite.cmd`, a
   relocatable batch file that resolves the runtime relative to itself
   (`%~dp0..\runtime\python.exe -m audio_suite_shared.cli_app`) and puts the
   install root (also resolved from `%~dp0`) on `PYTHONPATH`, so the command
   imports the suite from any working folder.
6. **Licence texts** — copies `packaging\licenses\` into the payload as
   `licenses\`, and refuses the build if one is missing. The two bundled
   binaries are LGPL, so their texts must travel with them.
7. **Payload verification** — `Assert-PayloadIsExactlyRequired` fails the
   build when a required entry is absent (the two binaries included, because
   the list names them), when the staged tree holds a top-level entry the
   requirement list does not name, or when any staged file is not one the
   rules allow. That last check reaches inside every folder the list names as
   a whole: a package may hold Python modules and the declared data files
   only, `bin\` the shim and any bundled ffmpeg, `licenses\` the three texts,
   and `documentation\` the guide `*.docx`. A stray `notes.txt`, a live
   `album_art_config.json.tmp` or a leaked `.key` fails the build.
8. **Shortcut generation** — enumerates every `*.pyw` in the staged payload
   (except `Master_Driver.pyw`, which is defined explicitly in the Inno
   script) and writes `packaging\build\shortcuts.iss` with Start Menu
   entries.
9. **Inno Setup compile** — drives `ISCC.exe` with `/D` defines for version,
   staging directory, output directory and shortcut include path.

## What the installer does

The installer is a standard Inno Setup wizard:

* **Per-user install** at `%LOCALAPPDATA%\AudioSuite-Pro` (`PrivilegesRequired=lowest`).
  No elevation required. The suite writes its config (`audio_suite_config.json`)
  and logs next to its own source tree.
* **Start Menu** — "AudioSuite-Pro" group with Master Driver and every tool
  launcher.
* **Desktop shortcut** — optional task in the wizard.
* **Glossary** — the one A to Z list of audio words ships as
  `documentation\user_guides\reference\Glossary.docx`, because every window
  with a Help control opens it from Help > Glossary. The build refuses a staging
  tree without it.
* **CLI on PATH** — optional task appends `bin\` to the user's `PATH`
  environment variable (HKCU, `REG_EXPAND_SZ`). Uninstalling removes that one
  entry again (`CurUninstallStepChanged` in `audiosuite.iss`) and keeps the
  rest of `PATH` as it was: Inno does not undo a `[Registry]` write by itself,
  and `uninsdeletevalue` would delete the whole `Path` value.
* **Post-install launch** — offers to open the Master Driver after install.
* **License** — displays the GPL-3.0 `LICENSE` file from the staged payload.
* **Third-party licences** — the Chromaprint and libdiscid texts are installed
  to `licenses\`, with `PROVENANCE.md` recording each one's upstream archive and
  digests (`packaging\licenses\PROVENANCE.md`).

### Installed layout

```
%LOCALAPPDATA%\AudioSuite-Pro\
  bin\audiosuite.cmd          CLI shim (relocatable)
  runtime\python.exe           bundled CPython (console)
  runtime\pythonw.exe          bundled CPython (GUI)
  runtime\Lib\site-packages\   all runtime dependencies
  Master_Driver.pyw            suite hub
  Audio_Refinery.pyw           refinery pipeline
  ...                          (30+ tool launchers)
  audio_suite_shared\          shared library
  plugins\example_plugin\      the plugin example
  documentation\user_guides\   the .docx guides Help opens (guides only)
  fpcalc.exe                   Chromaprint runtime
  discid.dll                   CD Ripper disc identification
  licenses\                    Chromaprint + LGPL-2.1 texts, with PROVENANCE.md
  pyproject.toml               version and checkout marker
  CHANGELOG.md                 Help > What's New
  LICENSE                      GPL-3.0
  THIRD_PARTY_NOTICES.md       Help > Licences
```

Nothing else is installed: no tests, no dev tooling (`utilities\`), no docs
sources (`documentation\docs\`), no working-tree state (`.git\`, `.venv\`,
`.freebuff\`, `logs\`) and no per-user config or key files.

## Troubleshooting

### "uv could not locate a Python interpreter"

Run `uv python install` to fetch a relocatable CPython runtime, or pass
`-RuntimeSource` pointing to an existing python-build-standalone directory.

### "Runtime source is a virtualenv (pyvenv.cfg present) and is not relocatable"

The build script rejects virtualenvs because their `pyvenv.cfg` and script
launchers bake in absolute paths. Use a plain python-build-standalone
install instead (the kind `uv python` manages).

### "ISCC.exe was not found"

Install Inno Setup 6: `winget install JRSoftware.InnoSetup`. If installed
to a non-default location, pass `-IscC "C:\path\to\ISCC.exe"`.

### "The staged payload is missing required entries"

The message names each one. `fpcalc.exe` and `discid.dll` must be present at
the repository root; both are committed, so a fresh `git clone` includes them.
A missing guide means `documentation/user_guides/individual_programs/` lost a
`.docx`, and a missing pattern means `PayloadFiles` names a file the tree no
longer has.

### "The staged payload carries files no requirement names"

A file reached a folder the allowlist names without being a file the rules
allow: only Python modules and the declared data files may sit in a package or
`plugins`, `bin` holds the shim (and any bundled ffmpeg), and `licenses` holds
the three texts. Move the file out of the tree, or name it in
`PayloadDataFiles` if it really ships.

The other likely cause is a leftover in a previously built
`packaging\build\app`: staging copies directories with `/MIR`, but a file at
the payload root from an older build is not removed. Delete
`packaging\build\app` and rebuild.

### A launcher fails with `No module named 'numpy'`

The `.pyw` launchers must run on the bundled runtime, not on a Python that is
on `PATH`. Start the app from the Start Menu group, or run
`runtime\pythonw.exe <Tool>.pyw` from the install folder. If you double-click a
`.pyw` file in Explorer, Windows uses the `.pyw` file association, which points
at whichever Python is registered on that machine (here Python 3.15 with no
numpy). The traceback then names the install folder, but the interpreter is the
wrong one. The Start Menu shortcuts and the post-install launch step pass the
launcher to `runtime\pythonw.exe` as an argument, so they do not have this
problem.

A launcher in an installed copy now checks this before it imports anything:
`venv_bootstrap.refuse_installed_launch` sees the `runtime` folder, sees that
the running interpreter is outside it, shows a notice that names the Start Menu
shortcut, and exits 1. The traceback is replaced by that panel, and the log
keeps one warning for triage. A source checkout has no `runtime` folder, so the
check never runs there.

### CLI shim not working after install

The shim resolves the runtime relative to itself (`%~dp0`). If the `bin\`
directory is moved independently of `runtime\`, the path breaks. The shim
uses `python.exe` (console), not `pythonw.exe`, so CLI output is visible. It
also sets `PYTHONPATH` to the install root inside a `setlocal`, because
`-m` puts the working directory on `sys.path` rather than the install
folder; without that line `audiosuite` failed with `ModuleNotFoundError`
from every folder but the install root.