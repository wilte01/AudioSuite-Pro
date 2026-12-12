"""Locks for the route every window's Glossary control takes.

Phase 3 of PLAN_2026-12-11_definitions.md puts the glossary one click away: the
Master Driver's Help menu, the shared shell's Help row, and the four windows
that build their own Help row. The pointer sentence in every guide sends a
reader to "Help > Glossary", so the route has to exist in the product and it has
to open one file.

Two layers, because they fail differently:

* **Behaviour** - ``open_help(GLOSSARY_GUIDE)`` opens
  ``documentation/user_guides/reference/Glossary.docx`` and not a tool's folder,
  a missing copy warns instead of raising, and the shared mixin delegates to the
  same opener. This is the part a reader notices.
* **Wiring** - each of the six windows that gained a control still names the
  glossary and still routes through the shared opener. The shell and the Master
  Driver are driven for real by their own suites (``test_suite_app_contract.py``
  and ``master_driver/tests/test_app.py``); this file pins the other four and the
  shared source, so a control cannot be renamed away from the route.

Changed in 3.3.1: new file - the glossary route's opener behaviour and the
per-window wiring lock.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from audio_suite_shared import platform_utils, ui_helpers

REPO_ROOT = Path(__file__).resolve().parents[1]

#: The page every Glossary control opens.
GLOSSARY = (
    REPO_ROOT
    / "documentation"
    / "user_guides"
    / "reference"
    / platform_utils.GLOSSARY_GUIDE
)

#: Windows that gained a Glossary control, and the exact line that wires it.
#: ``suite_app`` and ``master_driver`` are driven for real by their own suites.
WIRED: tuple[tuple[str, str], ...] = (
    ("audio_suite_shared/suite_app.py", "command=self._open_glossary_standard"),
    (
        "master_driver/app.py",
        'label="Glossary", command=self._open_glossary_standard',
    ),
    ("cd_ripper/app.py", "command=self._open_glossary_standard"),
    ("spectral_repair/app.py", "command=self._open_glossary_standard"),
    ("spectral_viewer/app.py", "command=self._open_glossary_standard"),
    ("audio_suite_shared/undo_gui.py", "command=self._open_glossary"),
)


class TestTheOpener:
    """One opener, one file, and a warning instead of a traceback."""

    def test_the_glossary_ships_where_the_opener_looks(self) -> None:
        assert GLOSSARY.is_file(), f"the glossary is missing at {GLOSSARY}"

    def test_it_is_not_a_tool_guide(self) -> None:
        """A tool entry would point the resolver at a folder that has no copy."""
        assert GLOSSARY.name not in _tool_guide_map()

    def test_the_opener_opens_the_reference_page(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        target = (
            tmp_path / "documentation" / "user_guides" / "reference" / GLOSSARY.name
        )
        target.parent.mkdir(parents=True)
        target.write_bytes(b"stub")
        monkeypatch.setattr(platform_utils, "suite_root", lambda: tmp_path)
        monkeypatch.setattr(platform_utils, "docx_handler_available", lambda: True)
        opened: list[str] = []
        monkeypatch.setattr(platform_utils.os, "startfile", opened.append)
        monkeypatch.setattr(platform_utils.sys, "platform", "win32")
        warned: list[object] = []
        monkeypatch.setattr(
            platform_utils.messagebox, "showwarning", lambda *a, **k: warned.append(a)
        )

        platform_utils.open_help(platform_utils.GLOSSARY_GUIDE)

        assert opened == [str(target)]
        assert warned == []

    def test_a_computer_with_no_word_program_warns_and_opens_the_folder(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Changed in 3.3.1: no .docx handler is a warning, not a dead button.

        This machine really has no .docx association, so the check is stubbed
        away: the branch under test is what the reader sees, not the registry.
        """
        target = (
            tmp_path / "documentation" / "user_guides" / "reference" / GLOSSARY.name
        )
        target.parent.mkdir(parents=True)
        target.write_bytes(b"stub")
        monkeypatch.setattr(platform_utils, "suite_root", lambda: tmp_path)
        monkeypatch.setattr(platform_utils, "docx_handler_available", lambda: False)
        opened: list[str] = []
        monkeypatch.setattr(platform_utils.os, "startfile", opened.append)
        monkeypatch.setattr(platform_utils.sys, "platform", "win32")
        warned: list[tuple[str, str]] = []
        monkeypatch.setattr(
            platform_utils.messagebox,
            "showwarning",
            lambda title, message, *a, **k: warned.append((title, message)),
        )
        errors: list[object] = []
        monkeypatch.setattr(
            platform_utils.messagebox, "showerror", lambda *a, **k: errors.append(a)
        )

        platform_utils.open_help(platform_utils.GLOSSARY_GUIDE)

        assert opened == [str(target.parent)], (
            "the reader must still reach the file through its folder"
        )
        assert str(target) not in opened, "the document must not be handed to Windows"
        assert errors == []
        assert len(warned) == 1
        title, message = warned[0]
        assert title == "No Word Program"
        assert str(target) in message
        assert ".docx" in message

    def test_a_missing_glossary_warns_and_opens_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(platform_utils, "suite_root", lambda: tmp_path)
        monkeypatch.setattr(platform_utils, "docx_handler_available", lambda: False)
        opened: list[str] = []
        monkeypatch.setattr(platform_utils.os, "startfile", opened.append)
        monkeypatch.setattr(platform_utils.sys, "platform", "win32")
        warned: list[str] = []
        monkeypatch.setattr(
            platform_utils.messagebox,
            "showwarning",
            lambda title, message, *a, **k: warned.append(message),
        )

        platform_utils.open_help(platform_utils.GLOSSARY_GUIDE)

        assert opened == []
        assert len(warned) == 1
        assert "reference/" in warned[0], (
            "the warning must name the folder it looked in"
        )

    def test_an_unknown_guide_still_gets_the_unknown_name_warning(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        warned: list[str] = []
        monkeypatch.setattr(
            platform_utils.messagebox,
            "showwarning",
            lambda title, message, *a, **k: warned.append(message),
        )

        platform_utils.open_help("No_Such_Guide.docx")

        assert warned and "Unknown help guide" in warned[0]

    def test_the_undo_window_opens_the_glossary(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """It has no shared mixin, so its own method must reach the same opener."""
        from audio_suite_shared.undo_gui import UndoTagEditsApp

        opened: list[tuple[str, object]] = []
        monkeypatch.setattr(
            ui_helpers,
            "open_help_guide",
            lambda name, path: opened.append((name, path)),
        )

        object.__new__(UndoTagEditsApp)._open_glossary()

        assert opened == [(platform_utils.GLOSSARY_GUIDE, None)]

    def test_the_shared_mixin_delegates_to_the_one_opener(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        opened: list[tuple[str, object]] = []
        monkeypatch.setattr(
            ui_helpers,
            "open_help_guide",
            lambda name, path: opened.append((name, path)),
        )

        object.__new__(ui_helpers.UIHelperMixin)._open_glossary_standard()

        assert opened == [(platform_utils.GLOSSARY_GUIDE, None)]


class _Key:
    """A stand-in for a registry key, usable in a ``with`` block."""

    def __init__(self, name: str) -> None:
        self.name = name

    def __enter__(self) -> str:
        return self.name

    def __exit__(self, *exc_info: object) -> bool:
        return False


class _FakeWinreg:
    """The two ``winreg`` calls the check makes, over a fixed name table."""

    HKEY_CLASSES_ROOT = object()

    def __init__(self, values: dict[str, str]) -> None:
        self.values = values

    def OpenKey(self, root: object, path: str) -> _Key:
        if path not in self.values:
            raise OSError(2, "The system cannot find the file specified", path)
        return _Key(path)

    def QueryValueEx(self, key: str, name: str) -> tuple[str, int]:
        return (self.values[key], 1)


class TestTheWordProgramCheck:
    """Changed in 3.3.1: the check that keeps a dead Glossary button visible."""

    def test_a_platform_that_is_not_windows_is_left_alone(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(platform_utils.sys, "platform", "linux")

        assert platform_utils.docx_handler_available() is True

    def test_no_entry_for_the_extension_means_no_handler(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(platform_utils.sys, "platform", "win32")
        monkeypatch.setitem(sys.modules, "winreg", _FakeWinreg({}))

        assert platform_utils.docx_handler_available() is False

    def test_an_empty_program_id_means_no_handler(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(platform_utils.sys, "platform", "win32")
        monkeypatch.setitem(sys.modules, "winreg", _FakeWinreg({".docx": ""}))

        assert platform_utils.docx_handler_available() is False

    def test_a_registered_open_command_is_a_handler(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        values = {
            ".docx": "Word.Document.12",
            r"Word.Document.12\shell\open\command": '"WINWORD.EXE" /n "%1"',
        }
        monkeypatch.setattr(platform_utils.sys, "platform", "win32")
        monkeypatch.setitem(sys.modules, "winreg", _FakeWinreg(values))

        assert platform_utils.docx_handler_available() is True

    def test_a_prog_id_without_a_command_means_no_handler(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(platform_utils.sys, "platform", "win32")
        monkeypatch.setitem(
            sys.modules, "winreg", _FakeWinreg({".docx": "Word.Document.12"})
        )

        assert platform_utils.docx_handler_available() is False


class TestTheWiring:
    """Every window that has a Help control also has a Glossary control."""

    def test_every_window_names_the_glossary(self) -> None:
        assert len(WIRED) == 6, "a window was added or dropped without this table"
        problems: list[str] = []
        for relative, wiring in WIRED:
            text = (REPO_ROOT / relative).read_text(encoding="utf-8")
            if 'text="Glossary"' not in text and 'label="Glossary"' not in text:
                problems.append(f"{relative}: no Glossary control")
            if wiring not in text:
                problems.append(f"{relative}: the control no longer uses {wiring}")
        assert not problems, "\n".join(problems)

    def test_the_undo_window_reaches_the_one_opener(self) -> None:
        """It has no shared mixin, so its own method must name the constant."""
        text = (REPO_ROOT / "audio_suite_shared" / "undo_gui.py").read_text(
            encoding="utf-8"
        )
        assert "open_help_guide(GLOSSARY_GUIDE, None)" in text


def _tool_guide_map() -> dict[str, str]:
    """Return the Help button's filename-to-folder map, read from source.

    The dict is function-local inside ``open_help``, so there is no module-level
    name to import.

    Returns:
        Every registered tool guide filename mapped to its folder.
    """
    import ast

    source = (REPO_ROOT / "audio_suite_shared" / "platform_utils.py").read_text(
        encoding="utf-8"
    )
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Assign):
            continue
        if not any(
            isinstance(target, ast.Name) and target.id == "guide_to_program"
            for target in node.targets
        ):
            continue
        if not isinstance(node.value, ast.Dict):
            continue
        return {
            str(key.value): str(value.value)
            for key, value in zip(node.value.keys, node.value.values)
            if isinstance(key, ast.Constant) and isinstance(value, ast.Constant)
        }
    raise AssertionError("guide_to_program not found in platform_utils.py")
