# Contributing to AudioSuite-Pro

Thanks for looking at the codebase. Contributing is deliberately mechanical:
the suite defends its gates, so this file describes the gates and the
registration points you must satisfy — not taste.

## Setup

```pwsh
git clone <this-repository> AudioSuite-Pro
cd AudioSuite-Pro
uv sync --extra dev --extra analysis --extra cd-ripping
```

This gives you the runtime deps, the test stack (`pytest`/`pytest-cov`),
`ruff`, `mypy` and `bandit`. `ffmpeg` and `ffprobe` must also be on `PATH`
(see README "Prerequisites"); the launchers warn — they do not block — when
they are missing.

A launcher you double-click uses this `.venv` automatically: every `.pyw`
re-executes itself under `<root>/.venv` when that directory holds an
interpreter, so the extras installed above are the ones the tool runs with
instead of a second copy in the system Python.

## The mandatory Phase Gate

**Every change is gated before it is marked complete.** Run all six (from the
suite root, Windows/pwsh). The suite floor is Python 3.11, and `tomllib` is
standard library on every supported version, so the TOML-dependent config locks
run everywhere:

```pwsh
# 0. compile / import gate — mandatory first step after any edit
python -m compileall -q -f . -x '(^|/)(\.venv|\.git)/'

# 1. lint + formatting
python -m ruff check .
python -m ruff format --check .

# 2. static typing (strict is set in pyproject.toml)
python -m mypy .

# 3. security screening (UTF-8 enabled on Windows; -c loads pyproject skips)
$env:PYTHONUTF8='1'; python -X utf8 -m bandit -r . -x ./.venv -c pyproject.toml

# 4. the full test suite — a package-scoped run is NOT a substitute
python -m pytest -q

# 5. secrets staged for commit (primary + supplemental patterns)
git grep --cached -n -i -E -I -e "api[_-]?key|secret|passwd|password|token"
git grep --cached -n -i -E -I -e "[-_](key|secret|token|password|passwd|client)[^ ]*[=:][^A-Za-z0-9_][A-Za-z0-9+/=_-]{10,}"
git grep --cached -n -E -I -e '"[a-f0-9]{32}"'
git grep --cached -n -E -I -e '"[A-Za-z0-9+/]{44,}={0,2}"'
git grep --cached -n -E -I -e "-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"
```

Run all six in one shot with `utilities\run_gate.ps1`.

Zero failures, zero "fix later". A failing test is never deleted, skipped,
or `xfail`ed to make a gate green — resolve the cause. The coverage gate
(`fail_under = 75`) is enforced on the bare full-suite run only.

### Opt-in git hooks

`tests/test_numpy_annotations.py` locks the annotation forms only the 3.11
floor's numpy 1.26 stubs reject — the class that turned four pushes red before
`4462eaa` fixed it. The gate runs it, but a gate run is after the work; install
it as a hook and it answers before the push leaves the machine:

`utilities/install_git_hooks.py` installs two hooks:

- **`pre-push`** runs `tests/test_numpy_annotations.py` (about ten seconds),
  exits immediately for a push that carries no commit, and fails loudly when
  `.venv` is missing rather than reporting a check it never ran.
- **`post-commit`** refreshes the ignored `sale/` pack after every commit when
  that directory exists: it rewrites the commit counts in the sale Markdown
  sources and rebuilds the buyer deck and both sale PDFs. A checkout without
  `sale/` exits immediately.

```pwsh
python utilities/install_git_hooks.py              # install
python utilities/install_git_hooks.py --uninstall  # remove
```

The installer writes into `.git/hooks` (or the `core.hooksPath` directory when
that is set), installs nothing until you run the command, and refuses to
replace or remove a hook it did not generate without `--force`.
`git push --no-verify` remains the deliberate bypass.

### Test selection (markers)

- `integration` tests (require ffmpeg and real audio files) **run by
  default** wherever ffmpeg/ffprobe are found; where a binary is missing the
  root `conftest.py` auto-skips each one with a reason naming the missing
  executable.
- `hardware` tests (physical CD drive + Win32 drive API) are **deselected by
  default** and never run in CI. Run them locally with the documented
  opt-in:

  ```pwsh
  python -m pytest -m hardware
  ```

  Run this before considering any `cd_ripper` work complete — the 30
  hardware tests exist so release testing covers them.

- `worker_memory` tests run real analysis batches to measure RSS across worker
  counts. They are **deselected by default**: the figures describe the host
  that ran them and the run costs about 25 s. Run them locally before
  changing `utilities/measure_worker_memory.py`:

  ```pwsh
  python -m pytest -m worker_memory
  ```

- `gui`-marked tests need a real Tk display; on a headless host they skip
  with an attributable reason, and the session summary states explicitly
  that GUI behaviour was not verified.

## Test file naming

One test file per source module, in `<package>/tests/`, named
`test_<module>.py` — `core/scrubber.py` → `tests/test_scrubber.py`. Do not
add descriptive suffixes (`test_app_audio_detection.py` is wrong;
`test_app.py` with a test class inside is right). Composite files testing
tightly-coupled modules (`test_tag_io.py` for `tag_reader.py` +
`tag_writer.py`) are the accepted exception. New or modified functions ship
with their tests in the same change — coverage targets 85%+ on modified
logic, and audio/correctness-relevant fixes are verified by decoding and
measuring the result, never by reading back internal state.

## UI quality (standing order)

**Every UI element must be as simple, logical and intuitive as possible.** This
is the standing order for every window, tab, dialog, button, label, field,
hint, status line, menu, list, card row, result summary and guide figure.
`AGENTS.md` owns the rule and its review steps in *UI Simplicity, Logic and
Intuition*, and *Field Order Follows Dependencies* owns control order.

Before UI work is done, apply the review rules there: give each element one
clear job in plain British English, show the next step, order controlling
settings before the controls they decide on every surface, check the guide and
captured figure, fix any violation found in touched UI in the same change, add
or update the locking test, and record the review outcome in the governing plan
or change description.

## Parameter consistency and launch overrides

A migrated or live tool, and every new parameter change, declares its settings
once in `core/parameters.py` as `ParameterSpec` records. The seven migrated
surfaces are the model in `tests/test_parameter_parity.py`; deferred tools
migrate in their plan waves. Every surface reads labels, defaults, choices,
bounds, steps and validation from those records: the standalone window, the
Master Driver card, the Click command, the CLI argument dataclass and its
validation. Do not copy a default, range or step into another file, and refuse
out-of-range or off-step CLI values through the shared validator instead of
clamping them.

CLI flags and Master Driver pre-fill are run-only. Track whether each explicit
flag was given, and apply only the flags the user supplied. Load saved
preferences and build the window first, apply the CLI values, then install
trace-driven saves. A deferred callback such as a folder scan must not replace
an explicit CLI value or persist its fallback choice. Never bulk-save
preferences when a run starts. Suspend trace saves around launcher pre-fill and
resume them in a `finally` block, so later user edits still save normally. Add
any new saved-preference reader or writer to `PREFERENCE_FLAGS` in
`tests/test_cli_preference_lock.py`, with its explicit CLI flag.

Lock every GUI or card parameter change with a real-window test that uses an
isolated config file, pumps Tk idle with `update()`, and checks that a CLI
launch leaves the saved JSON unchanged (ignoring only geometry or
last-directory keys). Then make a user edit and check that it saves. CLI-only
changes need CLI validation tests for the shared bounds, step and choices, not
a GUI window test. Each migrated wave moves its tool from `deferred` to `live`
or `pilot` in `tests/test_parameter_parity.py` and adds its `EXPECTED_*`
control contract there. Mock-only tests cover unit paths; they do not replace
the real window-and-trace test.

## Registering a new tool (checklist)

Every new tool must be wired into ALL of the following; missing one is a
silent runtime degradation:

1. **Tool manifest** — `audio_suite_shared/tool_plugin.py`
   (`_DEFAULT_MANIFESTS`; the `id` is the single source of truth used
   everywhere below).
2. **Master Driver card** — `master_driver/ui/cards/{tool_id}_card.py`;
   the filename must be exactly `{tool_id}_card.py`.
3. **CLI command** — the tool's `click` command + import in
   `audio_suite_shared/cli_app.py` (verify flag names against the CLI).
4. **Arg builder** — `master_driver/runner/arg_builder.py`; enrich tools
   emit `[path, mode_flag, start_flag, end_flag]`.
5. **Batch orchestration** — `master_driver/batch_orchestrator.py`
   `DEPENDENCY_GRAPH`.
6. **Driver state** — `master_driver/state/app_state.py` toggle key.
7. **Pyw launcher** — top-level `<Tool_Name>.pyw` with the
   `ensure_venv_interpreter()` re-exec (so `uv`-installed extras are the ones
   the tool runs with) and the `guard_or_exit()` pre-flight call.
8. **User guide** — Markdown source
   `documentation/user_guides/individual_programs/<module_dir>/<Guide>_User_Guide.md`,
   rendered
   by `python utilities/build_user_guides.py <module_dir>` (the `.docx` is an
   artifact), and the filename registered in
   `audio_suite_shared/platform_utils.py` `guide_to_program`.
9. **Test registration** — `<module>/tests` in `pyproject.toml` `testpaths`
   + coverage `source`.
10. **Tests** — a new `<module>/tests/` suite, and the expected-set tests
    updated in lockstep.
11. **UI quality and field order** — meet the UI standing order above, order the
    Setup tab and Master Driver card by dependency, and lock the order and labels
    in a widget test.

When you are done, regenerate the README tool index — the table is produced
from the manifest and the full-suite lock tests fail if it drifts:

```pwsh
.venv\Scripts\python.exe utilities\generate_readme_tool_index.py
[OK] Tool index regenerated: ... rows
```

## Documentation

Every document lives under `documentation/`: `documentation/docs/` is Markdown
rendered by Sphinx + MyST, and `documentation/user_guides/` is Markdown rendered
into a Word file. The per-tool guides are what each Help button opens, and the
suite-wide reference page (the CLI commands reference) is rendered by the same
script. In both cases the Markdown is the source and the rendered thing is an
artifact no one edits by hand.

When you change behaviour, read the guides under `documentation/` against it:
search the whole tree for the flag, default, count or message you changed rather
than guessing which folder holds the prose.

Any suite change that affects the user interface or command-line input must be
reflected under both `documentation/` and `sale/` (the sales directory) in the
same change.
"Documentation" means every file under those two directories. "Changes" means
the relevant text and, as appropriate, new or revised screen shots,
presentation slides, or both. Recapture stale figures with
`utilities/capture_guide_shots.py`, rebuild the `.docx` guides with
`utilities/build_user_guides.py`, rebuild the new-user presentation with
`documentation/user_guides/suite_overview/generate_presentation.py`, rebuild the
buyer deck with `utilities/generate_buyer_presentation.py`, and rebuild the sale
PDFs in `sale/` with `utilities/rebuild_sale_pdfs.py`. If the UI did not
visibly change, no screen shot or slide edit is needed; record that decision in
the change.

```pwsh
# the site, straight from documentation/docs/conf.py (the build gate reads the
# same config)
python -m sphinx -b html documentation/docs documentation/docs/_build/html

# the publish-ready tree: html/ plus every file the pages link to, and a root
# index.html that opens on the front door
python utilities/build_docs_site.py

# one tool's guide from its Markdown source, the CLI reference, or all of them
python utilities/build_user_guides.py <module_dir>
python utilities/build_user_guides.py reference
python utilities/build_user_guides.py --check

# the two generated tables
python utilities/generate_docs_index.py
python utilities/generate_readme_tool_index.py
```

Two rules no generator can enforce:

* a `.docx` or `.pptx` under `documentation/user_guides/` is never edited in
  Word — change the `.md` beside it and re-render, because the freshness lock
  compares the committed artifact against what the renderer produces today;
* the tool table in `documentation/docs/index.md` and the one in `README.md` are
  generated from the manifest; re-run the generator instead of editing a row.

`docs-locks` is the CI job that runs the document locks on their own, ahead of
the full suite, so a stale artifact or a reintroduced format fails in a couple
of minutes instead of half an hour. The same modules run locally with:

```pwsh
python -m pytest tests/test_user_guide_hygiene.py tests/test_docs_formats.py `
  tests/test_docs_index.py tests/test_guide_resolution.py tests/test_api_reference.py `
  tests/test_readme.py tests/test_changelog_format.py `
  tests/test_suite_docs_tool_coverage.py --no-cov -q
```

The built site is a CI artifact (`docs-html`), not a website: GitHub Pages cannot
be enabled for this repository, so the artifact is the delivery, and
`utilities/build_docs_site.py` stages it so every link inside it resolves
(PLAN_feature_expansion.md D9). A downloaded artifact is opened through its root
`index.html`.

## CLI JSON schema conformance

Every CLI command publishes a JSON payload through
`audio_suite_shared/cli_schema.py`. Two artifacts are committed: the schema
document (`audio_suite_shared/cli_schema.json`, generated from that table) and
one recorded payload per command (`tests/data/cli_payloads.json`). The CI job
"CLI schema conformance" validates the recordings against the document with the
real draft 2020-12 validator a consumer uses, and
`tests/test_cli_schema_conformance.py` makes the same check in the suite - plus
the mutations that prove it can fail. A new command fails the gate until it has
a recording.

After a deliberate schema change, re-record the corpus from the real commands:

```pwsh
python -m tests.cli_schema_conformance --record
```

Never let CI record: a gate that rewrites the artifact it judges reports no
drift.

CI also publishes the recordings for people who consume the CLI rather than
change it: the test job exports them as one file per command and uploads the
`cli-payloads` artifact, so a script author can download real payloads without
a checkout. Reproduce that directory locally with:

```pwsh
python -m tests.cli_schema_conformance --export-dir cli-payloads
```

`cue generate` becomes `cue-generate.json` for the recorded payload and
`cue-generate-error.json` for its fatal-error document — the file a run prints
when it dies before doing any work. The export refuses a corpus the gate
rejects, so a published document is always one the contract validates.
`cli-payloads/` is gitignored — it is a build artifact, not a second copy of
the corpus.

`audiosuite --json-schema` prints the committed document, and every command's
variant carries an `examples` array with the recorded payload for that command
followed by its fatal-error document, so a script author can see the shape of
both a successful and a failed run from an install without running anything.
`--record` rewrites the corpus **and** the document's examples from the same
run, and the conformance gate checks every promise: each example is present, it
validates against its own variant, it is the recorded document, and a failure
example really is the failure shape — zero counters, `errors: 1`, the reason in
`error`, and no tool-specific keys, so a failed run is readable with the code
that reads a successful one. The document ships as package data
(`[tool.setuptools.package-data]`), because the flag reads the installed file
rather than regenerating it.

## Dependency security scanning

CI's security job audits the graph the suite actually ships. It exports the
locked graph (`uv.lock`, all extras, project excluded) and runs `pip-audit`
against that file rather than against `.venv`, because the virtualenv also
carries environment-only packages such as `pip`, whose advisories are not this
project's to fix.

Run the same verdict locally:

```pwsh
uv export --frozen --all-extras --no-emit-project --format requirements-txt --no-hashes -o requirements-audit.txt
uvx pip-audit -r requirements-audit.txt --no-deps -f json -o pip-audit.json
python utilities/check_dependency_audit.py --payload pip-audit.json
```

`--no-deps` is deliberate: the export is already resolved, and letting
pip-audit resolve again could audit versions the lock never installs.

The check is **blocking**: CI fails on any advisory that is not accepted in
`security/pip_audit_allowlist.toml`. The step's verdict is
`utilities/check_dependency_audit.py`, not pip-audit's exit status - pip-audit
exits 1 for any finding, which cannot express "accepted until a date, with a
reason". No `--ignore-vuln` is passed anywhere, so the raw advisory always
reaches the log and the allowlist is the only place an acceptance can live.

`.github/workflows/dependency-audit.yml` runs the same checker against `main`
weekly and on demand, so an advisory published between commits surfaces without
waiting for a push, and an entry's expiry can be exceeded on a week nobody
commits.

- A finding that can be upgraded away is fixed in the change that found it,
  with the scan re-run to prove it: `urllib3>=2.8.0` landed with the step that
  reported the three advisories against 2.7.0.
- A finding that cannot be upgraded yet gets an `[[advisory]]` entry with its
  `id`, `package`, `reason` and an `expires` date (`YYYY-MM-DD`); the schema is
  in that file's header. An expired entry, a stale one (pip-audit no longer
  reports the advisory) and one naming a different package than the finding all
  fail the build - an allowlist that never shrinks is a permanent blind spot.
  Do not delete the step to silence a finding, and do not move the audit onto
  `.venv`.

## Audio correctness

This suite writes audio and tag data. A defect that could corrupt,
mis-normalize, or mis-tag user audio is the highest-priority fix class:
validate such changes by decoding the output and measuring it (RMS, frames,
tag payload), not by asserting the function returned a value. Dry-run flags
must be traced end-to-end to the write site.

## Security

See `SECURITY.md` for reporting vulnerabilities and for what the suite
treats as untrusted input. API keys and runtime config files
(`audio_suite_config.json`, `album_art_config.json`) are gitignored on
purpose — never stage them.

## Licence

Contributions are licensed under the GPL-3.0-or-later, like the rest of the
project — see `LICENSE`.
