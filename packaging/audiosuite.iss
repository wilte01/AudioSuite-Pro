; audiosuite.iss - Inno Setup 6 script for the AudioSuite-Pro installer.
;
; Route A: the staged payload already contains the first-party source tree,
; a relocatable CPython runtime (runtime\), and a CLI shim (bin\audiosuite.cmd),
; so this script only lays the payload down and wires up shortcuts, PATH and
; the optional post-install launch.
;
; Compile via packaging\build_installer.ps1, which supplies the /D defines:
;   AppVersion, StagingDir, OutputDir, ShortcutsFile (and BundleFFmpeg when set)
;
; Per-user install under {localappdata} on purpose: the suite writes its config
; (audio_suite_config.json) and logs next to its own source tree
; (audio_suite_shared/suite_config.py, audio_suite_shared/logging_setup.py), so
; {app} must be user-writable without elevation.

#define AppName "AudioSuite-Pro"
#define AppPublisher "AudioSuite-Pro"
#define MasterLauncher "Master_Driver.pyw"

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef StagingDir
  #define StagingDir "build\app"
#endif
#ifndef OutputDir
  #define OutputDir "dist"
#endif
#ifndef ShortcutsFile
  #define ShortcutsFile "build\shortcuts.iss"
#endif

[Setup]
AppId={{B7F2C1E4-5A3D-4E9B-8C6F-1D2E3F4A5B6C}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\AudioSuite-Pro
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename=AudioSuite-Pro-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#AppName}
#if FileExists(AddBackslash(StagingDir) + "LICENSE")
LicenseFile={#StagingDir}\LICENSE
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "addtopath"; Description: "Add the audiosuite command to my PATH"; GroupDescription: "Command line:"

[Files]
; Changed in 2.7.0: recursesubdirs carries the staged licenses\ folder - the
; Chromaprint and libdiscid licence texts - to {app}\licenses\ unchanged.
; LGPL-2.1 requires those texts to travel with the binaries they cover; see
; packaging\licenses\PROVENANCE.md for what each file is and where it came from.
Source: "{#StagingDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Master Driver is the suite hub and is always present; the per-tool launchers
; are enumerated from the staged payload by build_installer.ps1.
Name: "{group}\{#AppName}"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\{#MasterLauncher}"""; WorkingDir: "{app}"; IconFilename: "{app}\runtime\pythonw.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\{#MasterLauncher}"""; WorkingDir: "{app}"; IconFilename: "{app}\runtime\pythonw.exe"; Tasks: desktopicon
#include ShortcutsFile

[Registry]
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}\bin"; Check: NeedsAddPath('{app}\bin'); Tasks: addtopath

[Run]
Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\{#MasterLauncher}"""; WorkingDir: "{app}"; Description: "Launch {#AppName}"; Flags: postinstall nowait skipifsilent

[Code]
// Changed in 3.3.1: the uninstaller removes the PATH entry the install added.
// Inno never undoes this [Registry] write by itself - the uninsdeletevalue flag
// deletes the whole Path value, not this entry - so an uninstall left the bin
// folder behind, naming a folder that no longer existed, and every shell
// started afterwards inherited a dead PATH entry.
function SendMessageTimeout(hWnd: Cardinal; Msg: Cardinal; wParam: Cardinal;
  lParam: String; fuFlags: Cardinal; uTimeout: Cardinal;
  var lpdwResult: Cardinal): Cardinal;
  external 'SendMessageTimeoutW@user32.dll stdcall';

// Drop the trailing backslashes, so the install folder's bin path and the same
// path typed with a final backslash count as one entry.
function WithoutTrailingBackslash(Value: String): String;
begin
  Result := Value;
  while (Length(Result) > 0) and (Result[Length(Result)] = '\') do
    Delete(Result, Length(Result), 1);
end;

// Remove every token that names Entry, and keep every other token in order.
// When nothing matches, the original string comes back untouched, so a PATH
// that never held the entry is never rewritten.
function RemovePathEntry(PathList: String; Entry: String): String;
var
  Remaining, Item, Target: String;
  Separator, Kept: Integer;
  Found: Boolean;
begin
  Result := '';
  Kept := 0;
  Found := False;
  Target := Uppercase(WithoutTrailingBackslash(Entry));
  Remaining := PathList;
  repeat
    Separator := Pos(';', Remaining);
    if Separator = 0 then
      Item := Remaining
    else
    begin
      Item := Copy(Remaining, 1, Separator - 1);
      Delete(Remaining, 1, Separator);
    end;

    // Case-insensitive, so an entry a user re-typed in another case still goes.
    if (Item <> '') and (Uppercase(WithoutTrailingBackslash(Item)) = Target) then
      Found := True
    else
    begin
      if Kept > 0 then
        Result := Result + ';';
      Result := Result + Item;
      Kept := Kept + 1;
    end;
  until Separator = 0;

  if not Found then
    Result := PathList;
end;

procedure AnnouncePathChange();
var
  Ignored: Cardinal;
begin
  // WM_SETTINGCHANGE, so Explorer's copy of the environment is refreshed and a
  // command window opened after the uninstall has the new PATH. Best effort: a
  // failure here must never fail the uninstall.
  try
    SendMessageTimeout($FFFF, $001A, 0, 'Environment', $0002, 5000, Ignored);
  except
    Log('The PATH change could not be announced to Explorer.');
  end;
end;

procedure RemoveInstalledPathEntry();
var
  CurrentPath, NewPath, Entry: String;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', CurrentPath) then
  begin
    Log('No user PATH value to clean.');
    exit;
  end;

  Entry := ExpandConstant('{app}\bin');
  NewPath := RemovePathEntry(CurrentPath, Entry);
  if NewPath = CurrentPath then
  begin
    Log('The PATH does not hold ' + Entry + '; nothing removed.');
    exit;
  end;

  if RegWriteExpandStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', NewPath) then
  begin
    Log('Removed ' + Entry + ' from the user PATH.');
    AnnouncePathChange();
  end
  else
    Log('The user PATH could not be rewritten.');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  // After Inno has removed the files: the folder the entry names is gone by
  // then, and the entry must not outlive it.
  if CurUninstallStep = usPostUninstall then
    RemoveInstalledPathEntry();
end;

function NeedsAddPath(Param: string): Boolean;
var
  OrigPath: string;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', OrigPath) then
  begin
    Result := True;
    exit;
  end;
  { Look for the path with a leading semicolon so we do not match a prefix
    of another directory. }
  Result := Pos(';' + Uppercase(Param) + ';', ';' + Uppercase(OrigPath) + ';') = 0;
end;
