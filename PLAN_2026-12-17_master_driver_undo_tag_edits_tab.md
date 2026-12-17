# PLAN_2026-12-17 — Move Undo Tag Edits to its own Master Driver tab

Status: **Approved by Terry (2026-12-17). Implemented and reviewed.**
Owner: Terry. Reviewer: Buffy.
Governing plan: this new plan. It changes only the Undo Tag Edits card's tab; `PLAN_2026-11-08_util_card_grouping.md` stays the grouping record.

## Why

The Master Driver has work tabs REFINE, ENRICH and UTIL, plus SETTINGS at the bottom (`ui_panels.py::build_sidebar`, `app.py::_switch_tab`). UTIL builds its cards from the registry in six captioned groups (`utilities_window.py`). Undo Tag Edits is a special card there: `_build_undo_card` gives it `on_open_undo`, its shell has no checkbox (`build_card_shell(..., None, ...)`), and it gets a step number and Ready mark like batch cards. Select All and the batch path skip it by id; it starts no batch step. Open Undo starts `Undo_Tag_Edits.pyw` with no arguments (`app.py::_open_undo_ui`), so it ignores the folder bar, Mode, Auto Start, Auto End, Clear Logs and Parallel. Its constant presence among selectable batch cards is the mismatch.

UTIL holds every other utility card: Convert & Import (ASX, CD Ripper, CUE Sheet, Converter), Tags & Artwork (Album Art Normalizer, Artwork Extractor, Tag Editor, Tag Field Updater), Analysis & Inspection, Repair & Processing, Organise & File Handling, and Plugins. The move removes only Undo Tag Edits; all other cards, captions, order, launch button and controls stay.

## Proposed tab name and order

Pick **UNDO**. It matches the tool, the card button ("Open Undo") and the window. Keep REFINE, ENRICH, UTIL unchanged, put **UNDO** after UTIL, then keep SETTINGS at the bottom. It belongs with the work tabs but after the batch tabs because it is an action, not a batch step. Alternatives: **RESTORE** is broader and suggests file moves, which Undo does not restore; **HISTORY** suggests a read-only log, not an action. Check the strip at 1250x950 and the 1366x768 minimum; "UNDO" fits the existing width.

## Move mechanics

- Keep the registry manifest, `Undo_Tag_Edits.pyw`, `_open_undo_ui`, module toggle and undo data unchanged. Keep the card in `cards/undo_tag_edits_card.py` as the one implementation.
- Add `master_driver/ui/undo_tab.py`. It shows one Undo Tag Edits card, open by default so "Open Undo" and the guide link are visible without a second click, plus one `Guide: Undo Tag Edits` link to the new Master Driver guide section. No folder bar, control strip, LAUNCH button, step number or Ready mark. Add an optional initial-open flag to the shared card shell/card; default remains collapsed.
- Let the card stay unselectable by design: it is not a batch tool. Remove it from UTIL's card population, not from the registry. Add one registry helper for the UTIL card population that excludes this declared on-demand tool, and use it in the UTIL grid, UTIL Select All and utility argument building. Assert the result is non-empty and all other cards remain in order, so it cannot vanish or appear twice.
- In `app.py`, build `_frame_undo`, add the sidebar button, include it in frame hiding, active styling and accent refresh, and route it to `undo_tab.build(..., on_open=self._open_undo_ui)`. For UNDO, hide the directory bar, control strip and rule and do not bind shared controls to it. Keep REFINE as the start tab.
- Switching tabs only hides frames and rebinds controls. Do not clear, reset or rewrite saved selection, directory, Mode, Auto Start/End, Clear Logs or Parallel variables. Returning to UTIL rebinds the same variables. If a batch runs, its progress widgets stay in the hidden strip and show the latest status on return, as SETTINGS already does. Opening Undo remains independent of a batch.

## Guides, links and ledger

- Master Driver guide: add `### UNDO` after UTIL, between UTIL and SETTINGS. Say it opens the standalone window, is not a batch step, uses none of the shared controls, and keeps the existing Open Undo route. Remove Undo from the UTIL paragraph and Tags & Artwork list; remove its Run Order Notes row and drop "and before Undo Tag Edits" from the Tag Field Updater row. Clarify in Shared Run Controls and Troubleshooting that these controls belong to REFINE/ENRICH/UTIL and Undo is opened from UNDO. Update the window screenshot/alt text to show four work tabs. Update Basic Workflow to mention UNDO for recovery only.
- Undo Tag Edits guide: replace steps 2–3 ("Click UTIL", "find the card in Tags & Artwork") with the UNDO tab. The Guides are the one source of truth; no explanation is removed from the UI, only its route moves.
- Add GuideLink target `master_driver.undo` (heading `UNDO`) in `guide_links.py`; use it on the new tab. Keep the card's existing `undo_tag_edits.overview` link. Update ledger `tests/data/guide_text_moves.tsv`: MD-11 moves from Run Order Notes to UNDO with its phrase; MD-10's required phrase drops the Undo reference. No new row is needed because no UI explanation is removed; the ledger stays at 161 rows. Regenerate both `.docx` guides and check `build_user_guides.py --check`.

## Tests

Add `master_driver/tests/test_undo_tab.py`: card is open, has no checkbox, shows both guide links, and Open Undo calls the callback once. Update `test_utilities_window.py` to remove Undo from the frozen order/group, assert 20 cells and no Undo cell, and move the undo-card tests. Update `test_app.py`: sidebar order; UNDO shows only its frame, hides bar/strip/rule, and switches styling; returning to UTIL preserves every shared variable and widget binding; the tab's button reaches `_open_undo_ui`; accent refresh handles the tab. Update `test_ui_cards.py` for the initial-open option if needed. Add registry/helper and argument-builder tests for exclusion and preserved order. Update `tests/test_guide_links.py` for the new target and ledger rows, plus guide wording and docx checks.

## Changelogs

Under `[Unreleased]` in `CHANGELOG.md` (`### Changed`): users now open Undo Tag Edits from its own UNDO tab after UTIL; the tab has no batch controls because the tool opens its own window and is not in a batch; UTIL keeps its other cards and controls; Undo behaviour is unchanged. Under `[Unreleased]` in `TECHNICAL_CHANGELOG.md` (`### Changed`): new tab module, sidebar/tab-switch wiring, initial-open card option, single UTIL card filter, guide target, ledger rows and tests. Add `Changed in` notes and re-record the changed-in budget if the gate requires it.

## Rollback and risks

The registry, launcher, state and undo database do not change, so reverting the single change commit restores the UTIL card with no data migration. Main risks: losing the Open Undo route (test the real callback and launcher); the card appearing in both tabs or nowhere (single filter plus order/count tests); shared state being reset (switch-away-and-back assertions); a stale tab strip or guide (measure the tall strip, rebuild docs, check both guides and the screenshot). Keep all current functions.

## Decision Log

- 2026-12-17 (review): `master_driver/tool_launcher.py` also uses
  `utility_tab_manifests`. A saved `undo_tag_edits` toggle could otherwise count
  as a selected utility and start an empty batch. Locked by
  `test_tool_launcher.py::TestLaunchUtilityValidation::test_undo_toggle_is_not_a_selected_utility`.

## Summary for Terry

Undo Tag Edits now opens from its own **UNDO** tab after UTIL. The card starts open, keeps both guide links and has no batch controls. UTIL keeps every other card. The Undo Tag Edits window now calls the shared bootstrap, so the saved palette, theme, typography and ttk styles apply. Guides, the Master Driver screenshot, changelogs and tests are updated. The full gate passed: compile, ruff, mypy, bandit (0 High / 0 Medium) and bare pytest (15177 passed, 2 skipped).
