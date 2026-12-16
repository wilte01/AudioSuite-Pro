"""Tests for ``master_driver.ui.enrich_tab``'s grouping.

The Enrich tab is a single-column stack of collapsible panels, one full-width
caption per group.  The groups are contiguous runs of the enrich order, so
these tests freeze three things together: the cards that render, the captions
and their membership, and the fact that grouping did not reorder the run the
tab's LAUNCH button hands to a sequential batch.

Changed in 2.6.0: initial version, with the Enrich tab's grouping
(PLAN_2026-11-08_enrich_card_grouping.md).
Changed in 3.2.0: the stack holds captions and card frames only, so a card
that builds a control beside itself fails the suite (plan D-33).
Changed in 3.2.0: the tab's global *Include subfolders* switch, and the lock
that every enrich card's own switch is in its list (Q-2 follow-up).
Changed in 3.3.0: Album Art Sync's card joins the frozen map when its own album
grouping item landed (PLAN_2026-12-06_3.3.0_album_grouping.md).
Changed in 3.3.0: the scope lock reads all three declarations a card can use -
``add_scope_row``, ``SimpleCardSpec.scope_attr`` and a literal Checkbutton.
Changed in 3.5.1: the global scope switch links to the Master Driver guide.
"""

from __future__ import annotations

import ast
import tkinter as tk
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.tool_plugin import get_registry
from master_driver.state.app_state import AppState
from master_driver.ui import enrich_tab
from master_driver.ui.group_caption import GroupCaption

#: The Enrich tab's order, frozen.  It is the display order *and* the
#: sequential batch order, and the dependency-vetted one: Tempo Analyzer reads
#: the BPM tag BPM Analyzer writes.
EXPECTED_ENRICH_ORDER: tuple[str, ...] = (
    "scrubber",
    "fingerprinter",
    "replaygain",
    "album_genre",
    "genre_sync",
    "bpm",
    "tempo",
    "key",
    "mood_analyzer",
    "art",
    "lyrics_manager",
)

#: The captions, in render order, with the ids each one introduces.
EXPECTED_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Tag Cleanup", ("scrubber",)),
    ("Identification", ("fingerprinter",)),
    ("Loudness & Genre", ("replaygain", "album_genre", "genre_sync")),
    ("Analysis", ("bpm", "tempo", "key", "mood_analyzer")),
    ("Artwork & Lyrics", ("art", "lyrics_manager")),
)

#: The card that owns each *Include subfolders* switch, frozen.  Album Art Sync
#: is in here since its own grouping item landed (see the module docstring), so
#: the global switch writes these cards only, never a Utility or Refinery
#: scope.
EXPECTED_RECURSIVE_CARD_VARS: dict[str, str] = {
    "scrubber": "scrubber_recursive",
    "fingerprinter": "fingerprinter_recursive",
    "replaygain": "rg_recursive",
    "album_genre": "album_genre_recursive",
    "art": "art_sync_recursive",
    "genre_sync": "genre_sync_recursive",
    "bpm": "bpm_recursive",
    "tempo": "tempo_recursive",
    "key": "key_recursive",
    "mood_analyzer": "mood_recursive",
    "lyrics_manager": "lyrics_recursive",
}


@dataclass
class _Tab:
    """One built Enrich tab, with the pieces the tests reach into."""

    frame: tk.Frame
    state: AppState
    run_button: tk.Button


@pytest.fixture()
def tab(root: tk.Misc) -> Iterator[_Tab]:
    frame = tk.Frame(root)
    state = AppState()
    run_button = enrich_tab.build(frame, state, on_run=lambda: None)
    frame.update_idletasks()
    try:
        yield _Tab(frame=frame, state=state, run_button=run_button)
    finally:
        frame.destroy()


def _find(widget: tk.Misc, kind: type) -> list[Any]:
    found: list[Any] = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found.extend(_find(child, kind))
    return found


def _scroll_frame(tab: _Tab) -> tk.Frame:
    canvases = _find(tab.frame, tk.Canvas)
    assert len(canvases) == 1
    children = canvases[0].winfo_children()
    assert len(children) == 1
    scroll_frame: tk.Frame = children[0]
    return scroll_frame


def _captions(tab: _Tab) -> list[GroupCaption]:
    """The group captions, in render order."""
    captions: list[GroupCaption] = [
        child
        for child in _scroll_frame(tab).winfo_children()
        if isinstance(child, GroupCaption)
    ]
    return captions


def _card_count(tab: _Tab) -> int:
    """Frames in the scroll area that are not the LAUNCH button's container."""
    frames = [
        child
        for child in _scroll_frame(tab).winfo_children()
        if isinstance(child, tk.Frame)
    ]
    launch_holder = tab.run_button.master
    return len([frame for frame in frames if frame is not launch_holder])


class TestGroupedSections:
    """Every card sits under a visible caption, in the frozen order."""

    def test_the_tab_order_is_the_frozen_order(self, tab) -> None:
        ids = tuple(
            manifest.id for manifest in get_registry().driver_by_category("enrich")
        )

        assert ids == EXPECTED_ENRICH_ORDER

    def test_one_card_per_enrich_tool(self, tab) -> None:
        assert _card_count(tab) == len(EXPECTED_ENRICH_ORDER)

    def test_every_group_renders_one_caption_in_order(self, tab) -> None:
        assert [caption.cget("text") for caption in _captions(tab)] == [
            heading.upper() for heading, _ids in EXPECTED_GROUPS
        ]

    def test_captions_span_the_full_width(self, tab) -> None:
        for caption in _captions(tab):
            assert caption.pack_info()["fill"] == "x"

    def test_each_caption_takes_its_own_run_of_cards(self, tab) -> None:
        """Caption, its cards, next caption: nothing may sit between them."""
        runs: list[int] = []
        current: int | None = None
        for child in _scroll_frame(tab).winfo_children():
            if isinstance(child, GroupCaption):
                if current is not None:
                    runs.append(current)
                current = 0
            elif isinstance(child, tk.Frame) and child is not tab.run_button.master:
                assert current is not None, "a card rendered before any caption"
                current += 1
        if current is not None:
            runs.append(current)

        assert runs == [len(ids) for _heading, ids in EXPECTED_GROUPS]

    def test_the_launch_button_follows_the_last_group(self, tab) -> None:
        children = _scroll_frame(tab).winfo_children()
        launch_index = children.index(tab.run_button.master)

        assert tab.run_button.cget("text") == "LAUNCH ENRICH PROCESS"
        assert launch_index > children.index(_captions(tab)[-1])


class TestCaptionDropping:
    """A caption over nothing would read as a broken group."""

    def test_a_group_with_no_built_card_loses_its_caption(
        self, root: tk.Misc, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        real_builder = enrich_tab._build_card

        def _skip_the_scrubber(tool_id: str, parent: tk.Frame, state: AppState) -> bool:
            if tool_id == "scrubber":
                return False
            return real_builder(tool_id, parent, state)

        monkeypatch.setattr(enrich_tab, "_build_card", _skip_the_scrubber)
        frame = tk.Frame(root)
        try:
            run_button = enrich_tab.build(frame, AppState(), on_run=lambda: None)
            frame.update_idletasks()
            built = _Tab(frame=frame, state=AppState(), run_button=run_button)
            texts = [caption.cget("text") for caption in _captions(built)]

            assert "TAG CLEANUP" not in texts
            assert texts == [
                heading.upper()
                for heading, _ids in EXPECTED_GROUPS
                if heading != "Tag Cleanup"
            ]
        finally:
            frame.destroy()


class TestCardsLiveInTheStack:
    """Captions and card frames are the stack's only children.

    The Enrich tab stacks its cards instead of gridding them, so a card that
    builds a control on the scroll frame would place it above its own card,
    under the group caption - the Channel Tools stray (plan D-33) in this
    tab's layout.  The launch button's own frame is a ``Frame`` and passes.
    """

    @staticmethod
    def _card_frames(children: list[tk.Misc]) -> list[tk.Frame]:
        """Return the card shells: ``build_card_shell``'s bordered outer frames."""
        return [
            child
            for child in children
            if isinstance(child, tk.Frame)
            and str(child.cget("highlightthickness")) == "1"
        ]

    @staticmethod
    def _strays(container: tk.Misc, allowed: tuple[tk.Misc, ...] = ()) -> list[str]:
        """Return the classes of children that are not captions or allowed frames."""
        return [
            child.winfo_class()
            for child in container.winfo_children()
            if not isinstance(child, GroupCaption) and child not in allowed
        ]

    def test_the_stack_holds_only_captions_and_card_frames(self, tab: _Tab) -> None:
        scroll = _scroll_frame(tab)
        children = scroll.winfo_children()
        cards = self._card_frames(children)
        captions = [child for child in children if isinstance(child, GroupCaption)]
        button_frame = tab.run_button.master

        assert len(cards) == len(EXPECTED_ENRICH_ORDER), (
            f"the stack holds {len(cards)} cards, not {len(EXPECTED_ENRICH_ORDER)}"
        )
        assert len(captions) == len(EXPECTED_GROUPS), (
            f"the stack holds {len(captions)} captions, not {len(EXPECTED_GROUPS)}"
        )
        assert len(children) == len(cards) + len(captions) + 1, (
            "the stack holds a frame that is neither a card nor the launch row: "
            f"{len(children)} children for {len(cards)} cards + "
            f"{len(captions)} captions + 1"
        )
        strays = self._strays(scroll, (*cards, button_frame))
        assert not strays, (
            "the Enrich stack holds widgets outside a card or its caption: "
            + ", ".join(strays)
        )

    def test_the_scan_reports_a_control_built_beside_a_card(self, tab: _Tab) -> None:
        """The check bites: a control beside a card is reported."""
        scroll = _scroll_frame(tab)
        stray = tk.Checkbutton(scroll, text="stray")
        stray.pack()
        try:
            strays = self._strays(
                scroll,
                (*self._card_frames(scroll.winfo_children()), tab.run_button.master),
            )
        finally:
            stray.destroy()

        assert strays == ["Checkbutton"]

    def test_the_scan_reports_a_frame_built_beside_a_card(self, tab: _Tab) -> None:
        """A frame beside a card is the same defect, and is reported too."""
        scroll = _scroll_frame(tab)
        stray = tk.Frame(scroll)
        stray.pack()
        try:
            strays = self._strays(
                scroll,
                (*self._card_frames(scroll.winfo_children()), tab.run_button.master),
            )
        finally:
            stray.destroy()

        assert strays == ["Frame"]


class TestGlobalSubfolderSwitch:
    """One switch on the tab drives every card's own scope, like SELECT ALL."""

    @staticmethod
    def _global_switch(tab: _Tab) -> tk.Checkbutton:
        """The one *Include subfolders* switch built above the scroll area."""
        switches = [
            child
            for bar in tab.frame.winfo_children()
            if isinstance(bar, tk.Frame)
            for child in bar.winfo_children()
            if isinstance(child, tk.Checkbutton)
            and str(child.cget("text")) == "Include subfolders"
        ]
        assert len(switches) == 1, (
            f"expected exactly one global Include subfolders, got {len(switches)}"
        )
        return switches[0]

    def test_it_starts_at_the_shared_default(self, tab: _Tab) -> None:
        assert tab.state.enrich_recursive.get() is DEFAULT_RECURSIVE_SCAN
        assert str(self._global_switch(tab).cget("variable")) == str(
            tab.state.enrich_recursive
        )

    def test_it_links_to_the_guide_explanation(self, tab: _Tab) -> None:
        from audio_suite_shared.ui_common import GuideLink

        bar = self._global_switch(tab).master
        links = [
            child for child in bar.winfo_children() if isinstance(child, GuideLink)
        ]
        assert len(links) == 1
        assert links[0].target_key == "master_driver.enrich.include_subfolders"
        assert str(links[0].cget("text")) == "Guide: Include Subfolders"

    def test_checking_it_checks_every_card_switch(self, tab: _Tab) -> None:
        self._global_switch(tab).invoke()

        for attr in enrich_tab.RECURSIVE_CARD_VARS:
            assert getattr(tab.state, attr).get() is True, attr

    def test_clearing_it_clears_every_card_switch(self, tab: _Tab) -> None:
        switch = self._global_switch(tab)
        switch.invoke()
        switch.invoke()

        for attr in enrich_tab.RECURSIVE_CARD_VARS:
            assert getattr(tab.state, attr).get() is False, attr

    def test_a_partly_ticked_tab_is_cleared_by_the_global_switch(
        self, tab: _Tab
    ) -> None:
        for attr in enrich_tab.RECURSIVE_CARD_VARS:
            getattr(tab.state, attr).set(True)
        tab.state.rg_recursive.set(False)

        self._global_switch(tab).invoke()

        for attr in enrich_tab.RECURSIVE_CARD_VARS:
            assert getattr(tab.state, attr).get() is True, attr

        self._global_switch(tab).invoke()
        assert tab.state.rg_recursive.get() is False

    def test_it_leaves_non_enrich_scopes_alone(self, tab: _Tab) -> None:
        others = (
            "artwork_recursive",
            "stem_recursive",
            "art_normalizer_recursive",
            "restoration_recursive",
            "channel_tools_recursive",
            "asx_recursive",
            "refinery_recursive",
        )
        for attr in others:
            getattr(tab.state, attr).set(False)

        self._global_switch(tab).invoke()

        for attr in others:
            assert getattr(tab.state, attr).get() is False, attr


class TestEveryCardScopeIsInTheGlobalSwitch:
    """A card cannot gain a scope row that the global switch does not write."""

    @staticmethod
    def _scope_vars(source: str) -> set[str]:
        """The state attributes a card's *Include subfolders* controls bind.

        Three shapes name a card's scope, and all three are read here: the
        shared ``add_scope_row(body, state, "var")`` call the hand-built cards
        use, the ``scope_attr="var"`` field on a ``SimpleCardSpec``, and a
        literal Checkbutton whose text is *Include subfolders*.
        """
        found: set[str] = set()
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.Call):
                continue
            keywords = {kw.arg: kw.value for kw in node.keywords if kw.arg}
            func = node.func
            name = (
                func.attr
                if isinstance(func, ast.Attribute)
                else func.id
                if isinstance(func, ast.Name)
                else ""
            )
            if name == "add_scope_row":
                if len(node.args) >= 3:
                    var_arg = node.args[2]
                    if isinstance(var_arg, ast.Constant) and isinstance(
                        var_arg.value, str
                    ):
                        found.add(var_arg.value)
                continue
            scope_attr = keywords.get("scope_attr")
            if isinstance(scope_attr, ast.Constant) and isinstance(
                scope_attr.value, str
            ):
                found.add(scope_attr.value)
                continue
            text = keywords.get("text")
            if not (
                isinstance(text, ast.Constant) and text.value == "Include subfolders"
            ):
                continue
            var_attr = keywords.get("var_attr")
            if isinstance(var_attr, ast.Constant) and isinstance(var_attr.value, str):
                found.add(var_attr.value)
            variable = keywords.get("variable")
            if isinstance(variable, ast.Attribute):
                found.add(variable.attr)
        return found

    def test_the_card_sources_name_exactly_the_frozen_map(self) -> None:
        cards = Path(enrich_tab.__file__).parent / "cards"
        found = {
            tool_id: self._scope_vars(
                (cards / f"{tool_id}_card.py").read_text(encoding="utf-8")
            )
            for tool_id in EXPECTED_ENRICH_ORDER
        }
        found = {tool_id: names for tool_id, names in found.items() if names}

        assert found == {
            tool_id: {var_attr}
            for tool_id, var_attr in EXPECTED_RECURSIVE_CARD_VARS.items()
        }
        assert set(enrich_tab.RECURSIVE_CARD_VARS) == set(
            EXPECTED_RECURSIVE_CARD_VARS.values()
        )
