# build_installer.ps1 - AudioSuite-Pro Windows installer build (Route A).
#
# Route A ships a relocatable CPython runtime beside the first-party source
# tree and wraps both with Inno Setup.  It preserves the suite's launch model
# (`sys.executable <Tool>.pyw`, see audio_suite_shared/secure_subprocess.py and
# master_driver/batch_orchestrator.py), so every entry point keeps working from
# the installed copy with no code change:
#
#   * Master Driver      -> {app}\runtime\pythonw.exe {app}\Master_Driver.pyw
#   * Standalone tool    -> {app}\runtime\pythonw.exe {app}\<Tool>.pyw
#   * CLI / headless     -> {app}\bin\audiosuite.cmd (relocatable shim on PATH)
#
# The runtime is a python-build-standalone interpreter (the builds `uv`
# manages).  By default `uv python find` picks whatever version is
# available; pass -RuntimeSource to override.  A virtualenv is deliberately
# rejected: its pyvenv.cfg and script launchers bake in absolute paths, so
# it is not relocatable.
#
# Usage (from the repository root):
#   pwsh -File packaging\build_installer.ps1
#   pwsh -File packaging\build_installer.ps1 -RuntimeSource C:\py\cpython-3.14
#   pwsh -File packaging\build_installer.ps1 -BundleFFmpeg C:\ffmpeg\bin
#   pwsh -File packaging\build_installer.ps1 -NoCompile   # stage only
#
# ASCII-only status markers per AGENTS.md ('[OK]', '[START]', '[INFO]',
# '[ERROR]'); no Unicode symbols.
#
# Changed in 3.3.1: the payload is staged from a requirement allowlist and
# checked file by file, so a gitignored or stray file can no longer ride in on
# a folder's name; the runtime resolver rejects a Microsoft Store alias folder
# and requires Lib\os.py; and pip installs into the bundled runtime with
# --break-system-packages, because a uv-managed python-build-standalone carries
# the PEP 668 marker.  The CLI shim now puts the install root on PYTHONPATH, so
# `audiosuite` resolves the package from any folder, not only the install root
# that -m otherwise finds it in through the working directory.

param(
    [string]$Version = "",
    [string]$PythonExe = "",
    [string]$RuntimeSource = "",
    [string]$BundleFFmpeg = "",
    [string]$OutputDir = "",
    [string]$WorkDir = "",
    [string]$IscC = "",
    [switch]$SkipDeps,
    [switch]$SkipRuntime,
    [switch]$NoCompile
)

$ErrorActionPreference = 'Stop'

$script:RepoRoot = Split-Path -Parent $PSScriptRoot
$script:AppDir = ""
$script:RuntimeDir = ""

#: Extract [project].version from pyproject.toml using the build interpreter.
#: The Python code uses only single quotes, escaped here as '' for PowerShell.
#: Windows PowerShell 5.1 strips the double quotes out of an argument it hands
#: to a native command, so `open(sys.argv[1], "rb")` reached Python as
#: `open(sys.argv[1], rb)` and the build died with NameError: name 'rb' is not
#: defined. The documented shell is pwsh 7, which passes the quotes through -
#: which is exactly why the breakage only appeared on a machine without it.
$script:VersionScript = 'import sys, tomllib; print(tomllib.load(open(sys.argv[1], ''rb''))[''project''][''version''])'

#: Extract the runtime dependency list (main + analysis + cd-ripping extras)
#: from pyproject.toml, so the dependency source stays single-sourced.
$script:DepsScript = @'
import sys, tomllib
project = tomllib.load(open(sys.argv[1], 'rb'))['project']
optional = project.get('optional-dependencies', {})
deps = list(project.get('dependencies', []))
deps += optional.get('analysis', [])
deps += optional.get('cd-ripping', [])
print("\n".join(deps))
'@

# The payload is an ALLOWLIST, not a filtered copy of the working tree.  A copy
# with a list of exclusions cannot answer "only the required files": every file
# nobody thought to exclude ships, and .gitignored paths ship too, because
# robocopy never reads .gitignore.  That is how `sale/` - the pre-sale
# diligence pack, with the buyer presentation, valuation report, term sheet and
# mutual NDA - reached a staged payload for every buyer while being absent from
# the repository, and how `utilities/`, `typing_consumer/` and `.freebuff/`
# would have shipped beside it.
#
# `Assert-PayloadIsExactlyRequired` proves both halves of the claim after
# staging: nothing the list names is missing, and nothing it does not name is
# present.

#: Required root files.  Each is read by shipped code or by the installer:
#:   pyproject.toml            [project].version (project_version), the
#:                             checkout marker install_map/doctor look for
#:   CHANGELOG.md              Help > What's New, the full release history
#:   LICENSE                   the installer's licence page, Help > Licences
#:   THIRD_PARTY_NOTICES.md    Help > Licences (licences.py)
#:   fpcalc.exe, discid.dll    the two committed binaries
#:   *.pyw                     every tool launcher; the Start Menu is built
#:                             from these (New-InstallerShortcutsInclude)
$script:PayloadFiles = @(
    'pyproject.toml', 'CHANGELOG.md', 'LICENSE', 'THIRD_PARTY_NOTICES.md',
    'fpcalc.exe', 'discid.dll', '*.pyw'
)

#: Required root directories, beyond the first-party packages.  Packages are
#: enumerated from the tree (every root directory holding an `__init__.py`), so
#: a new tool cannot be forgotten instead of listed.  The entries here are the
#: ones that are not packages:
#:   plugins                   the plugin home.  It ships the example plugin on
#:                             purpose: documentation/docs/plugins.md points a
#:                             plugin author at it as the template to copy.
$script:PayloadDirs = @('plugins')

#: The documents a Help control opens, relative to the repository root.  Only
#: the .docx: platform_utils.open_help opens that file and nothing else.
#: The Markdown sources, the screenshot folders (images/*.png and their .json
#: sidecars) and documentation/docs are the documentation build's inputs, and
#: no shipped code reads them.
#: Changed in 3.3.1: the suite glossary ships too, because Help > Glossary in a
#: window opens it.  It is named on its own line rather than by widening the
#: tool pattern, so the CLI reference stays out of the payload.
$script:PayloadGuideGlobs = @(
    'documentation/user_guides/individual_programs/*/*.docx',
    'documentation/user_guides/reference/Glossary.docx'
)

#: Root directories that hold an `__init__.py` but are not first-party
#: packages, so the package scan must skip them.  `tests` is the repo-root test
#: package: no test file ships.
$script:NotPackages = @('tests')

#: Things robocopy drops inside a staged directory.  None is ever required:
#: bytecode caches, per-package tests, and the state the suite writes on first
#: run (per-user config and key material, logs, the Refinery's live settings,
#: the atomic-write temporaries beside them, and the retired per-tool tag
#: preferences).  A file here that still reaches the payload fails the build.
$script:PruneDirs = @('__pycache__', 'tests')
$script:PruneFiles = @(
    '*.pyc', '*.pyo', '*.key', '*.key.bak', '*.log', '*.tmp', '*.tmp.*',
    'audio_suite_config.json', 'audio_suite_config.json.lock',
    'album_art_config.json', 'refinery_settings.json', 'tag_prefs.json',
    'audio_plugin_scan.json'
)

#: Non-Python files a shipped *code* folder (a package, or `plugins`) may hold.
#: Each is package data the suite reads, or the example plugin's manifest:
#:   cli_schema.json                `--json-schema` prints it (package-data)
#:   py.typed                       PEP 561 marker (package-data)
#:   refinery_settings.default.json  the Refinery's shipped pipeline defaults
#:   MANIFEST.toml                  the example plugin's metadata
#: A file that is neither a Python module nor named here fails the build, so an
#: undeclared data file is a decision someone made rather than an accident.
$script:PayloadDataFiles = @(
    'cli_schema.json', 'py.typed', 'refinery_settings.default.json',
    'MANIFEST.toml'
)

#: Files the build itself writes into `bin`.  `ffmpeg.exe` and `ffprobe.exe`
#: appear only when -BundleFFmpeg is passed.
$script:PayloadBinFiles = @('audiosuite.cmd', 'ffmpeg.exe', 'ffprobe.exe')

# Changed in 2.7.0: the two bundled binaries are LGPL, so their licence texts
# now ship in the payload.  This is a payload requirement, not a documentation
# nicety: packaging\licenses\ is copied into the staged app and asserted below.
# The texts are verbatim upstream files - never edit one in place, or the
# digests recorded in licenses\PROVENANCE.md stop describing what ships.
$script:RequiredLicenceFiles = @(
    'Chromaprint-LICENSE.md', 'LGPL-2.1.md', 'PROVENANCE.md'
)


function Write-Step {
    param([string]$Message)
    Write-Host "[START] $Message"
}

function Write-Ok {
    param([string]$Message)
    Write-Host "[OK] $Message"
}

function Write-Info {
    param([string]$Message)
    Write-Host "[INFO] $Message"
}

function Write-Err {
    param([string]$Message)
    Write-Host "[ERROR] $Message"
}

function Resolve-PythonExe {
    param([string]$Explicit)
    if ($Explicit) {
        return (Resolve-Path -LiteralPath $Explicit).Path
    }
    $venv = Join-Path $script:RepoRoot '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $venv) {
        return $venv
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }
    throw 'No Python interpreter found; pass -PythonExe or create .venv.'
}

function Get-ProjectVersion {
    param([string]$PythonExe, [string]$PyProject)
    $v = (& $PythonExe -c $script:VersionScript $PyProject).Trim()
    if (-not $v) {
        throw "Could not read [project].version from $PyProject."
    }
    return $v
}

function _Is-VenvPath {
    param([string]$Dir)
    if (Test-Path -LiteralPath (Join-Path $Dir 'pyvenv.cfg')) {
        return $true
    }
    $parent = Split-Path -Parent $Dir
    if ($parent -and (Test-Path -LiteralPath (Join-Path $parent 'pyvenv.cfg'))) {
        return $true
    }
    return $false
}

function _Is-FullRuntime {
    param([string]$Dir)
    #: A complete CPython install: both interpreters, the standard library, and
    #: no pyvenv.cfg.  The two executables alone are not enough - the Microsoft
    #: Store keeps its app aliases in %LOCALAPPDATA%\Microsoft\WindowsApps as
    #: *links* named python.exe and pythonw.exe, so a check for the two files
    #: accepted a folder holding eight shortcuts and bundled that as the
    #: runtime.  Measured on the first real build: it picked WindowsApps.
    return (
        (Test-Path -LiteralPath (Join-Path $Dir 'python.exe')) -and
        (Test-Path -LiteralPath (Join-Path $Dir 'pythonw.exe')) -and
        (Test-Path -LiteralPath (Join-Path $Dir 'Lib\os.py')) -and
        -not (_Is-VenvPath $Dir)
    )
}

function _Find-StandaloneRuntime {
    param([string]$UvExe)
    $lines = @(& $UvExe python list --only-installed 2>&1)
    $candidates = @()
    foreach ($line in $lines) {
        if ($line -notmatch '\S') { continue }
        if ($line -match '<download') { continue }
        # Format: "cpython-3.14.8-windows-x86_64-none    C:\...\python.exe"
        $parts = $line -split '\s{2,}'
        if ($parts.Count -lt 2) { continue }
        $exe = $parts[-1].Trim()
        if (-not (Test-Path -LiteralPath $exe)) { continue }
        $dir = Split-Path -Parent $exe
        if (_Is-FullRuntime $dir) {
            $candidates += $dir
        }
    }
    if ($candidates.Count -eq 0) {
        throw (
            'No complete CPython runtime found. Run "uv python install" to ' +
            'fetch a relocatable one, or pass -RuntimeSource.'
        )
    }
    #: Prefer the builds uv manages.  A python-build-standalone install is what
    #: this installer's launch model is tested against, and it carries none of
    #: a system install's extras (Doc, idlelib, the test suite) into the
    #: payload.
    foreach ($dir in $candidates) {
        if ($dir -like '*\uv\python\*') {
            return $dir
        }
    }
    return $candidates[0]
}

function Resolve-RuntimeSource {
    param([string]$Explicit)
    if ($Explicit) {
        $item = Get-Item -LiteralPath $Explicit
        $src = if ($item.PSIsContainer) {
            $item.FullName
        }
        else {
            Split-Path -Parent $item.FullName
        }
    }
    else {
        $uv = Get-Command uv -ErrorAction SilentlyContinue
        if (-not $uv) {
            throw 'uv was not found and no -RuntimeSource was supplied.'
        }
        $raw = (& uv python find 2>&1)
        if ($LASTEXITCODE -ne 0) {
            $msg = ($raw | Out-String).Trim()
            throw "uv could not locate a Python interpreter: $msg. Run 'uv python install' or pass -RuntimeSource."
        }
        $found = $raw.Trim()
        if (-not $found) {
            throw 'uv returned an empty path; pass -RuntimeSource explicitly.'
        }
        $src = Split-Path -Parent $found
        if (_Is-VenvPath $src) {
            Write-Info "uv python find returned a virtualenv ($found); searching for a standalone runtime."
            $src = _Find-StandaloneRuntime $uv.Source
        }
    }

    $py = Join-Path $src 'python.exe'
    $pyw = Join-Path $src 'pythonw.exe'
    if (-not (Test-Path -LiteralPath $py)) {
        throw "Runtime source has no python.exe: $src"
    }
    if (-not (Test-Path -LiteralPath $pyw)) {
        throw "Runtime source has no pythonw.exe (needed for the GUI launchers): $src"
    }
    if (_Is-VenvPath $src) {
        throw "Runtime source is a virtualenv (pyvenv.cfg present) and is not relocatable: $src. Use a python-build-standalone install."
    }
    if (-not (_Is-FullRuntime $src)) {
        throw "Runtime source has no Lib\os.py, so it holds the interpreters but not the standard library: $src. A Microsoft Store alias folder is a set of links, not a runtime; run 'uv python install' and pass -RuntimeSource with its folder."
    }
    return $src
}

function Invoke-Robocopy {
    param([string[]]$Arguments, [string]$Label)
    & robocopy @Arguments | Out-Null
    if ($LASTEXITCODE -ge 8) {
        throw "robocopy failed while $Label (exit $LASTEXITCODE)."
    }
}

function Get-PayloadPackageDirs {
    param([string]$Root)
    #: Every root directory that holds an `__init__.py` is a first-party
    #: package and ships whole.  Enumerated rather than listed so a new tool's
    #: package cannot be left out of the installer by an oversight.
    $packages = @(
        Get-ChildItem -LiteralPath $Root -Directory |
            Where-Object {
                $script:NotPackages -notcontains $_.Name -and
                -not $_.Name.StartsWith('.') -and
                (Test-Path -LiteralPath (Join-Path $_.FullName '__init__.py'))
            } |
            Sort-Object Name
    )
    if ($packages.Count -eq 0) {
        throw "No first-party packages found under $Root; refusing to stage an empty payload."
    }
    return $packages
}

function Copy-PayloadDir {
    param([string]$Source, [string]$Destination)
    #: robocopy creates the destination itself.
    $robocopyArgs = @(
        $Source, $Destination, '/MIR', '/NFL', '/NDL', '/NJH', '/NJS',
        '/NC', '/NS', '/NP', '/R:1', '/W:1'
    )
    foreach ($dir in $script:PruneDirs) {
        $robocopyArgs += '/XD'
        $robocopyArgs += $dir
    }
    foreach ($file in $script:PruneFiles) {
        $robocopyArgs += '/XF'
        $robocopyArgs += $file
    }
    Invoke-Robocopy -Arguments $robocopyArgs -Label "staging $(Split-Path -Leaf $Source)"
}

function Copy-SuiteTree {
    param([string]$Destination)
    #: This function only copies what the requirement lists name.  Whether the
    #: result is complete is decided once, by Assert-PayloadIsExactlyRequired.
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    $rootPrefix = $script:RepoRoot.TrimEnd([IO.Path]::DirectorySeparatorChar) +
        [IO.Path]::DirectorySeparatorChar

    foreach ($pattern in $script:PayloadFiles) {
        $matched = @(Get-ChildItem -LiteralPath $script:RepoRoot -Filter $pattern -File)
        foreach ($file in $matched) {
            Copy-Item -LiteralPath $file.FullName -Destination (Join-Path $Destination $file.Name) -Force
        }
    }

    $packages = @(Get-PayloadPackageDirs -Root $script:RepoRoot)
    foreach ($package in $packages) {
        Copy-PayloadDir -Source $package.FullName -Destination (Join-Path $Destination $package.Name)
    }

    foreach ($name in $script:PayloadDirs) {
        $source = Join-Path $script:RepoRoot $name
        if (Test-Path -LiteralPath $source) {
            Copy-PayloadDir -Source $source -Destination (Join-Path $Destination $name)
        }
    }

    $guides = New-Object System.Collections.Generic.List[System.IO.FileInfo]
    foreach ($pattern in $script:PayloadGuideGlobs) {
        $guideSearch = Join-Path $script:RepoRoot ($pattern.Replace('/', '\'))
        $matched = @(Get-ChildItem -Path $guideSearch -File -ErrorAction SilentlyContinue)
        foreach ($guide in $matched) {
            $relative = $guide.FullName.Substring($rootPrefix.Length)
            $target = Join-Path $Destination $relative
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            Copy-Item -LiteralPath $guide.FullName -Destination $target -Force
            $guides.Add($guide)
        }
    }

    Write-Info ("Staged {0} packages and {1} user guides." -f $packages.Count, $guides.Count)
}

function Get-PayloadTopLevelNames {
    param([string]$Root)
    #: The complete set of top-level names a staged payload may hold.  Kept as
    #: one function so the assertion cannot drift from the staging code.
    $names = New-Object System.Collections.Generic.List[string]
    foreach ($pattern in $script:PayloadFiles) {
        foreach ($file in @(Get-ChildItem -LiteralPath $Root -Filter $pattern -File)) {
            $names.Add($file.Name)
        }
    }
    foreach ($package in @(Get-PayloadPackageDirs -Root $Root)) {
        $names.Add($package.Name)
    }
    foreach ($name in $script:PayloadDirs) {
        $names.Add($name)
    }
    # Written by the build itself, after the suite tree is staged.
    foreach ($name in @('documentation', 'bin', 'licenses', 'runtime')) {
        $names.Add($name)
    }
    return @($names)
}

function Assert-PayloadIsExactlyRequired {
    param([Parameter(Mandatory = $true)][string]$AppDir)
    #: Two directions, because one of them alone is not a check.  A missing
    #: file is a broken install the user discovers; an extra one is private
    #: material leaving the author's machine, which nobody would notice.
    #:
    #: `$script:RepoRoot` is read through Get-PayloadTopLevelNames, so a test
    #: can point both halves at a synthetic tree.
    $allowed = @(Get-PayloadTopLevelNames -Root $script:RepoRoot)

    $unexpected = @(
        foreach ($entry in @(Get-ChildItem -LiteralPath $AppDir -Force)) {
            if ($allowed -notcontains $entry.Name) {
                $entry.Name
            }
        }
    )
    if ($unexpected.Count -gt 0) {
        $message = (
            'The staged payload carries entries no requirement names: {0}. ' +
            'Add it to PayloadFiles/PayloadDirs, or stop staging it.'
        ) -f ($unexpected -join ', ')
        throw $message
    }

    $missing = @(
        foreach ($name in @('documentation', 'plugins', 'bin', 'licenses', 'runtime')) {
            if (-not (Test-Path -LiteralPath (Join-Path $AppDir $name))) {
                $name
            }
        }
        foreach ($pattern in $script:PayloadFiles) {
            if (-not (Get-ChildItem -LiteralPath $AppDir -Filter $pattern -File -ErrorAction SilentlyContinue)) {
                $pattern
            }
        }
    )
    if ($missing.Count -gt 0) {
        throw "The staged payload is missing required entries: $($missing -join ', ')."
    }

    $documentation = Join-Path $AppDir 'documentation'
    $guides = @(Get-ChildItem -LiteralPath $documentation -Filter '*.docx' -Recurse -File)
    if ($guides.Count -eq 0) {
        throw 'The staged payload carries no user guides; the Help button would open nothing.'
    }
    # Changed in 3.3.1: the glossary is a named requirement, not a nice-to-have.
    # Without it every window's Help > Glossary opens nothing.
    $glossary = Join-Path $documentation 'user_guides\reference\Glossary.docx'
    if (-not (Test-Path -LiteralPath $glossary)) {
        throw 'The staged payload carries no glossary; Help > Glossary would open nothing.'
    }

    Assert-PayloadFilesAreRequired -AppDir $AppDir
}

function Test-PayloadFileAllowed {
    param([string]$RelativePath)
    #: Whether one staged path is a file a requirement names.
    #:
    #: The top-level check approves a *folder* name, so without this a stray
    #: `notes.txt`, a live `album_art_config.json.tmp` or a leaked `.key` inside
    #: a package would ride in on the package's name.  Every path is checked
    #: here against the rule for its top-level folder.
    $parts = $RelativePath -split '[\\/]'
    $top = $parts[0]
    $name = $parts[-1]
    if ($parts.Count -eq 1) {
        # A file at the payload root: allowed when PayloadFiles names it.
        foreach ($pattern in $script:PayloadFiles) {
            if ($name -like $pattern) {
                return $true
            }
        }
        return $false
    }
    switch ($top) {
        'runtime' { return $true }  # the bundled interpreter ships as it is
        'documentation' {
            $normalised = $RelativePath.Replace('\', '/')
            foreach ($pattern in $script:PayloadGuideGlobs) {
                if ($normalised -like $pattern) { return $true }
            }
            return $false
        }
        'bin' { return ($script:PayloadBinFiles -contains $name) }
        'licenses' { return ($script:RequiredLicenceFiles -contains $name) }
    }
    if ($name.EndsWith('.py') -or $name.EndsWith('.pyw')) {
        return $true
    }
    return ($script:PayloadDataFiles -contains $name)
}

function Assert-PayloadFilesAreRequired {
    param([Parameter(Mandatory = $true)][string]$AppDir)
    $rootPrefix = $AppDir.TrimEnd([IO.Path]::DirectorySeparatorChar) +
        [IO.Path]::DirectorySeparatorChar
    $offenders = @(
        Get-ChildItem -LiteralPath $AppDir -Recurse -File -Force |
            ForEach-Object {
                $_.FullName.Substring($rootPrefix.Length).Replace(
                    [IO.Path]::DirectorySeparatorChar, '/')
            } |
            Where-Object { -not (Test-PayloadFileAllowed -RelativePath $_) }
    )
    if ($offenders.Count -gt 0) {
        $message = (
            'The staged payload carries files no requirement names: {0}. Add ' +
            'each to PayloadDataFiles or PayloadFiles, or stop staging it.'
        ) -f ($offenders -join ', ')
        throw $message
    }
}

function Copy-RuntimeTree {
    param([string]$Source, [string]$Destination)
    $robocopyArgs = @(
        $Source, $Destination, '/MIR', '/NFL', '/NDL', '/NJH', '/NJS',
        '/NC', '/NS', '/NP', '/R:1', '/W:1'
    )
    Invoke-Robocopy -Arguments $robocopyArgs -Label 'staging the Python runtime'
}

function Install-RuntimeDependencies {
    param([string]$RuntimeDir, [string]$PythonExe, [string]$PyProject)
    $runtimePy = Join-Path $RuntimeDir 'python.exe'
    & $runtimePy -m pip --version *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Info 'pip missing from the bundled runtime; bootstrapping with ensurepip.'
        & $runtimePy -m ensurepip --upgrade | Out-Null
    }
    $deps = @(
        & $PythonExe -c $script:DepsScript $PyProject |
            Where-Object { $_ -and $_.Trim() -ne '' }
    )
    if ($deps.Count -eq 0) {
        throw "No runtime dependencies were read from $PyProject."
    }
    Write-Info ("Installing {0} runtime dependencies into the bundled runtime." -f $deps.Count)
    # --break-system-packages is deliberate: the target is a private copy of the
    # interpreter staged for the installer, not the machine's Python.  A
    # uv-managed python-build-standalone ships an EXTERNALLY-MANAGED marker
    # (PEP 668), so pip refused the install and the first real build stopped
    # here with "This environment is externally managed".
    & $runtimePy -m pip install --break-system-packages --no-warn-script-location --disable-pip-version-check @deps
    if ($LASTEXITCODE -ne 0) {
        throw "pip install into the bundled runtime failed (exit $LASTEXITCODE)."
    }
}

function New-CliShim {
    param([Parameter(Mandatory = $true)][string]$BinDir)
    New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
    $shimPath = Join-Path $BinDir 'audiosuite.cmd'
    # %~dp0 is this file's folder (with trailing backslash), so the runtime is
    # located relative to the shim wherever the suite is installed.  python.exe
    # (console) is used, not pythonw.exe, or CLI/headless stdout would be lost.
    #
    # `-m` puts the working directory on sys.path, not the install folder, so
    # without PYTHONPATH the shim imported audio_suite_shared only when it was
    # run from the install root and failed with ModuleNotFoundError everywhere
    # else.  The install root is resolved from the shim's own path, which also
    # keeps a checkout that sits on PYTHONPATH out of the way of the bundled
    # copy.  setlocal confines the variable to this run, so calling the shim
    # from cmd does not change the caller's environment.
    $shim = @'
@echo off
setlocal
set "SUITE_ROOT=%~dp0.."
if defined PYTHONPATH (
    set "PYTHONPATH=%SUITE_ROOT%;%PYTHONPATH%"
) else (
    set "PYTHONPATH=%SUITE_ROOT%"
)
"%~dp0..\runtime\python.exe" -m audio_suite_shared.cli_app %*
endlocal
'@
    Set-Content -LiteralPath $shimPath -Value $shim -Encoding ascii
    return $shimPath
}

function New-InstallerShortcutsInclude {
    param(
        [Parameter(Mandatory = $true)][string]$AppDir,
        [Parameter(Mandatory = $true)][string]$ShortcutsPath
    )
    # Master_Driver is declared explicitly in audiosuite.iss; every other
    # launcher is enumerated from the staged tree so the Start Menu cannot
    # drift from the shipped tools.  An empty result is refused loudly (a scan
    # that matches nothing must never pass vacuously).
    $pyws = @(
        Get-ChildItem -LiteralPath $AppDir -Filter '*.pyw' -File |
            Where-Object { $_.Name -ne 'Master_Driver.pyw' } |
            Sort-Object Name
    )
    if ($pyws.Count -eq 0) {
        throw "No tool launchers found under $AppDir; refusing to write an empty shortcuts include."
    }
    $lines = New-Object System.Collections.Generic.List[string]
    $lines.Add('; Generated by build_installer.ps1 from the staged tool launchers - do not edit.')
    foreach ($pyw in $pyws) {
        $display = ($pyw.BaseName -replace '_', ' ')
        $line = 'Name: "{{group}}\{0}"; Filename: "{{app}}\runtime\pythonw.exe"; Parameters: """{{app}}\{1}"""; WorkingDir: "{{app}}"; IconFilename: "{{app}}\runtime\pythonw.exe"' -f $display, $pyw.Name
        $lines.Add($line)
    }
    $parent = Split-Path -Parent $ShortcutsPath
    if ($parent) {
        New-Item -ItemType Directory -Force -Path $parent | Out-Null
    }
    Set-Content -LiteralPath $ShortcutsPath -Value $lines -Encoding ascii
    return $ShortcutsPath
}

function Copy-LicenceTexts {
    param(
        [Parameter(Mandatory = $true)][string]$AppDir,
        [string]$SourceDir
    )
    # LGPL-2.1 requires the licence to travel with the binary it covers, so a
    # missing text fails the build rather than warning: an installer without it
    # would redistribute fpcalc.exe and discid.dll without their licence.
    if (-not $SourceDir) {
        $SourceDir = Join-Path $PSScriptRoot 'licenses'
    }
    $missingSource = @(
        foreach ($name in $script:RequiredLicenceFiles) {
            if (-not (Test-Path -LiteralPath (Join-Path $SourceDir $name))) {
                $name
            }
        }
    )
    if ($missingSource.Count -gt 0) {
        throw "Licence texts are missing from ${SourceDir}: $($missingSource -join ', ')"
    }
    $dest = Join-Path $AppDir 'licenses'
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    $notStaged = @(
        foreach ($name in $script:RequiredLicenceFiles) {
            Copy-Item -LiteralPath (Join-Path $SourceDir $name) -Destination $dest -Force
            $staged = Join-Path $dest $name
            if (-not (Test-Path -LiteralPath $staged) -or
                (Get-Item -LiteralPath $staged).Length -eq 0) {
                $name
            }
        }
    )
    if ($notStaged.Count -gt 0) {
        throw "Licence texts did not reach the staged payload: $($notStaged -join ', ')"
    }
}

function Resolve-IscC {
    param([string]$Explicit)
    if ($Explicit) {
        return (Resolve-Path -LiteralPath $Explicit).Path
    }
    $candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'),
        (Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe')
    )
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) {
            return $candidate
        }
    }
    $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }
    return $null
}

function Invoke-InstallerCompile {
    param(
        [string]$IscC, [string]$AppDir, [string]$OutputDir,
        [string]$Version, [string]$BundleFFmpeg, [string]$IssPath,
        [string]$ShortcutsPath
    )
    $defines = @(
        "/DAppVersion=$Version",
        "/DStagingDir=$AppDir",
        "/DOutputDir=$OutputDir",
        "/DShortcutsFile=$ShortcutsPath"
    )
    if ($BundleFFmpeg) {
        $defines += "/DBundleFFmpeg=$BundleFFmpeg"
    }
    & $IscC @defines $IssPath
    if ($LASTEXITCODE -ne 0) {
        throw "Inno Setup compilation failed (exit $LASTEXITCODE)."
    }
}

function Main {
    $python = Resolve-PythonExe $PythonExe
    $pyproject = Join-Path $script:RepoRoot 'pyproject.toml'
    if (-not $Version) {
        $Version = Get-ProjectVersion -PythonExe $python -PyProject $pyproject
    }
    if (-not $WorkDir) {
        $WorkDir = Join-Path $PSScriptRoot 'build'
    }
    if (-not $OutputDir) {
        $OutputDir = Join-Path $PSScriptRoot 'dist'
    }
    $script:AppDir = Join-Path $WorkDir 'app'
    $script:RuntimeDir = Join-Path $script:AppDir 'runtime'
    $shortcutsPath = Join-Path $WorkDir 'shortcuts.iss'
    $issPath = Join-Path $PSScriptRoot 'audiosuite.iss'

    Write-Step "Building AudioSuite-Pro installer (version $Version)"
    New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

    Write-Step 'Staging the suite tree'
    Copy-SuiteTree -Destination $script:AppDir
    Write-Ok "Suite staged at $($script:AppDir)"

    Write-Step 'Staging third-party licence texts'
    Copy-LicenceTexts -AppDir $script:AppDir
    Write-Ok 'Licence texts staged in licenses'

    if (-not $SkipRuntime) {
        Write-Step 'Resolving a relocatable Python runtime'
        $runtimeSource = Resolve-RuntimeSource $RuntimeSource
        Write-Info "Runtime source: $runtimeSource"
        Copy-RuntimeTree -Source $runtimeSource -Destination $script:RuntimeDir
        Write-Ok 'Runtime staged'
    }
    elseif (-not (Test-Path -LiteralPath (Join-Path $script:RuntimeDir 'python.exe'))) {
        throw "-SkipRuntime was set but no staged runtime exists at $($script:RuntimeDir)."
    }

    if (-not $SkipDeps) {
        Write-Step 'Installing runtime dependencies into the bundled runtime'
        Install-RuntimeDependencies -RuntimeDir $script:RuntimeDir -PythonExe $python -PyProject $pyproject
        Write-Ok 'Runtime dependencies installed'
    }

    Write-Step 'Writing the relocatable CLI shim'
    $shim = New-CliShim -BinDir (Join-Path $script:AppDir 'bin')
    Write-Ok "CLI shim written at $shim"

    if ($BundleFFmpeg) {
        if (-not (Test-Path -LiteralPath (Join-Path $BundleFFmpeg 'ffmpeg.exe'))) {
            throw "BundleFFmpeg does not contain ffmpeg.exe: $BundleFFmpeg"
        }
        Write-Step 'Bundling ffmpeg/ffprobe into bin\'
        Copy-Item -LiteralPath (Join-Path $BundleFFmpeg 'ffmpeg.exe') -Destination (Join-Path $script:AppDir 'bin') -Force
        Copy-Item -LiteralPath (Join-Path $BundleFFmpeg 'ffprobe.exe') -Destination (Join-Path $script:AppDir 'bin') -Force
        Write-Ok 'ffmpeg/ffprobe bundled'
    }

    Write-Step 'Verifying the payload holds the required files, and only those'
    Assert-PayloadIsExactlyRequired -AppDir $script:AppDir
    Write-Ok 'Payload matches the requirement list'

    Write-Step 'Generating Start Menu shortcut include'
    New-InstallerShortcutsInclude -AppDir $script:AppDir -ShortcutsPath $shortcutsPath | Out-Null
    Write-Ok "Shortcut include written at $shortcutsPath"

    $isc = Resolve-IscC $IscC
    if ($NoCompile -or -not $isc) {
        Write-Info 'Inno Setup (ISCC.exe) was not found; staging is complete.'
        Write-Info "Compile later with: ISCC.exe /DAppVersion=$Version /DStagingDir=`"$($script:AppDir)`" /DOutputDir=`"$OutputDir`" `"$issPath`""
        Write-Info 'Install Inno Setup 6 (winget install JRSoftware.InnoSetup) and re-run, or pass -IscC.'
        return
    }

    Write-Step 'Compiling the installer with Inno Setup'
    Invoke-InstallerCompile -IscC $isc -AppDir $script:AppDir -OutputDir $OutputDir -Version $Version -BundleFFmpeg $BundleFFmpeg -IssPath $issPath -ShortcutsPath $shortcutsPath
    Write-Ok "Installer written to $OutputDir"
}

# Execute only when run (not when dot-sourced for testing).
if ($MyInvocation.InvocationName -ne '.') {
    Main
}
