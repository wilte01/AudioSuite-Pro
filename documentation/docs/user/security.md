# Security in AudioSuite-Pro

This page describes what the suite does to protect your files and your API
keys, and what to do when a security message appears. The reporting policy and
the threat model live in [SECURITY.md](../../../SECURITY.md); this page is the
user-facing half.

## What the suite blocks

Every program that runs another process goes through one wrapper
(`audio_suite_shared/secure_subprocess.py`), so the rules are the same
everywhere and there is nothing to configure.

- **Executables are allow-listed.** Only the Python interpreters the suite
  understands, the audio tools it ships against (`ffmpeg`, `ffprobe`,
  `fpcalc`), the operating system's file openers (`open`, `xdg-open`,
  `explorer`) and the two system utilities the suite calls (`icacls` for key
  file permissions, `eject` for a CD tray) may be launched. Anything else is
  refused before it starts.
- **Scripts must be first-party.** Script paths must end in `.py` or `.pyw` and
  must exist; the path is resolved first, so a symlink or `..` segment cannot
  redirect the suite to another file.
- **No shell runs, and arguments are screened for what argv cannot carry.**
  Every program is launched from a list of arguments with no `cmd.exe` or `sh`
  in between, so `;`, `|`, `` ` ``, `<`, `>`, `"` and `&` in a filename are
  ordinary text and are accepted - a file named `Shanks & Bigfoot - Sweet Like
  Chocolate.mp3` or a title storing `&amp;` is measured like any other. What a
  list cannot represent is refused: a NUL character, which would truncate the
  value. The wider shell-metacharacter rule is still enforced in the wrapper's
  shell mode, and the wrappers refuse a `shell` option outright, so no code path
  can change the assumption the screen rests on.
- **Paths are length-checked** against the platform limit (260 characters on
  Windows, 4096 on Linux and macOS), and directory traversal is refused.

**Your music library's names keep working.** The screen is for shell syntax,
not for punctuation: apostrophes (`Sam's Town`), parentheses
(`Greatest Hits (Deluxe Edition)`), brackets (`Artist - Album [2004]`),
ampersands and accented or non-Latin characters are all valid.

## API keys are encrypted

Credentials you enter for an online service are encrypted with Fernet
symmetric encryption before they are written to disk. Two stores exist:

- **Album Art Sync:** the Fanart.tv key, in `album_art_config.json`.
- **Audio Fingerprinter:** the AcoustID API key (`acoustid_api_key`) and the
  MusicBrainz submission token (`musicbrainz_token`), in the shared
  `audio_suite_config.json`.

For Album Art Sync, on first use the module creates a key file
(`album_art_config.key`) next to the configuration file. API keys are stored
encrypted in `album_art_config.json`. Both live in one place,
  `album_art_sync/config/`, and every entry point — the window and the
  command-line or batch runs — reads that same file. An installation from an
  earlier version may still hold a copy beside the module or in its `core/`
  folder; the first load copies it and its `.key` into `config/` and leaves the
  originals in place.

The shared store's key file is `audio_suite_config.key`, beside
`audio_suite_config.json`; the `KeyManager` derives it from the config file's
own path (`<config path>.key`).

- Every one of these files is git-ignored and must never be committed or
  shared. A backup copy of a replaced key file (`*.key.bak`) is secret-class
  too.
- If the key file is ever replaced, values encrypted under the old key stop
  decrypting and must be re-entered; the module logs a WARNING saying so at
  launch. Before overwriting a key file it copies the old one to
  `<key file>.bak`.
- To recover the old values: stop the module, put the `.bak` file back in place
  of the `.key` file, delete the new `.key`, and restart. If the key file was
  already corrupt when it was replaced, the `.bak` is a diagnostic copy only and
  the values cannot be recovered.

Keys are decrypted only in memory, when a request needs them. The suite never
writes a decrypted key to a log, a report or a screenshot-visible field.

## Safe file selection

Use the built-in folder browser. The Master Driver checks the folder you pick
with the shared validator before it keeps the path.

| Input | Result |
|---|---|
| `D:\Audio Files\Collection` | valid |
| `/home/user/music` | valid |
| `D:\Music\Rock [Live] (2025) - Don't Stop & Café` | valid |
| `C:\..\Windows\System32` | refused: directory traversal |
| `C:\My<Files>Music` | refused: a character a file name cannot contain |
| `CON` | refused: reserved Windows device name |

Folder and file names with apostrophes, brackets, parentheses, commas,
ampersands and accented letters are valid, because Windows accepts them.

A refused folder shows an **Invalid Path** warning — "Selected folder path is
invalid or potentially unsafe." — and the field keeps its previous value;
nothing is written. A folder reached through a symlink that resolves outside
your home or temporary folder is logged as a warning and still allowed, so a
library on a secondary drive keeps working.

## Network connections

All HTTPS requests verify certificates against the bundled certificate
authorities. A certificate that does not validate fails the request instead of
being ignored, so a proxy that intercepts traffic produces an error rather than
silently accepting a substituted certificate.

## Error messages

Two modes decide how much a message says:

- **Normal operation** shows a short, non-technical message. It names what
  failed and what to do next, without internal paths or stack detail.
- **Debug mode** shows the full detail and is what a bug report should include.
  Set `AUDIOSUITE_DEBUG=1` before launching:

  ```bat
  set AUDIOSUITE_DEBUG=1
  python Master_Driver.pyw
  ```

  ```bash
  export AUDIOSUITE_DEBUG=1
  python Master_Driver.py
  ```

Every error is written to the log either way, so a problem you saw once can
still be diagnosed later. See the
[logging system guide](../../user_guides/suite_overview/LOGGING_SYSTEM_GUIDE.docx)
for where the files live.

## Common messages

| Message | Cause | Fix |
|---|---|---|
| `Executable not allowed` | something tried to launch a program outside the allow-list | run the suite's own programs; if a first-party tool triggers this, report it |
| `Control character in argument` | a value contained a NUL character, which an argument cannot carry | rename the file; semicolons, pipes, angle brackets, backticks, quotes and `&` are all fine |
| `Path too long` | the full path exceeds the platform limit | shorten the folder name or move the library closer to the drive root |
| `Script file does not exist` | a program file is missing or was moved | reinstall or repair the suite |
| `Invalid Path` | the folder was refused by the path check: a `..` segment, a reserved Windows device name, a character a file name cannot contain (such as `<` or `|`), a control character, or a path over the platform limit | pick the folder with the browser, or rename the folder with characters Windows accepts |
| SSL certificate error | wrong system clock, or a proxy intercepting HTTPS | correct the date/time, then check the network |
| API keys stopped working | the key file was replaced | restore the `.bak` key file (see above) and re-enter the keys |

## What is your responsibility

The suite runs with your user account's privileges and cannot defend you
against someone who already has that account. It also does not manage your
backups. Practically:

1. **Back up the config directory.** Copy `audio_suite_config.json`,
   `audio_suite_config.key`, `album_art_config.json` and
   `album_art_config.key` together; a key without its config is useless and
   vice versa.
2. **Keep the key files private.** Restrict who can read them, and never paste
   one into a ticket or a chat.
3. **Rotate keys you have exposed.** Replace a key at the provider, then
   re-enter it.
4. **Keep the suite and Python current.** Dependency changes go through the
   locked environment (`uv sync`), and the project's gate screens dependencies
   for known advisories.

## For developers

The rules above are enforced by code, not convention: the allow-list and the
argument screen are in `audio_suite_shared/secure_subprocess.py`, and new
subprocess call sites must use it — a raw `subprocess.run` in a tool package is
a review finding. Its public functions are documented in the API reference.
Threat-model details, the reporting route and what is intentionally out of scope
are in [SECURITY.md](../../../SECURITY.md).
