"""ENG-06 (the engine reports in plain words and the run goes on): the engine's commands print on a Windows console
(cp1252) without stopping, even when titles or descriptions have emojis or typographic quotes. Found on the first
/procesar run on Joaquin's PC (2026-12-19): `pending.py` stopped with UnicodeEncodeError.

Tests are Given-When-Then. Fixtures are invented (conftest.py): no network.
"""

from __future__ import annotations

import io
import json
import sys

import pytest

from engine import import_prototype, load_playlist, load_shared, pending, report, save_result, store
from engine.tests.conftest import INVENTED_TRANSCRIPT, invented_metadata

VIDEO = "emoji000001"


class WindowsConsole:
    """A stdout that encodes like a Windows console (cp1252), with no fallback for other characters. Installed
    inside the test body, because pytest sets its own stdout capture between the setup and the call."""

    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.raw = io.BytesIO()
        self.console = io.TextIOWrapper(self.raw, encoding="cp1252", errors="strict")

    def install(self) -> None:
        self.monkeypatch.setattr(sys, "stdout", self.console)

    def output(self) -> str:
        self.console.flush()
        return self.raw.getvalue().decode("utf-8")


@pytest.fixture
def windows_console(monkeypatch):
    return WindowsConsole(monkeypatch)


@pytest.fixture
def emoji_item(data_dir):
    meta = invented_metadata(VIDEO, title="Una charla inventada 🚀 «con comillas»", description="Inventada ✅ 🤖")
    store.create_item(data_dir, VIDEO, status=store.PENDING, origin="playlist", added_at="2026-12-18T15:00:00+00:00",
                      files={store.METADATA_FILE: json.dumps(meta, ensure_ascii=False),
                             store.TRANSCRIPT_FILE: INVENTED_TRANSCRIPT.format(video_id=VIDEO)})
    return data_dir


def test_ENG_06_pending_prints_emojis_on_a_windows_console(emoji_item, windows_console):
    # Given an item whose title and description have emojis, and a Windows console
    windows_console.install()

    # When the pending items are listed
    code = pending.main(["--data", str(emoji_item)])

    # Then the command does not stop, and prints the text as UTF-8
    assert code == 0
    assert "🚀" in json.loads(windows_console.output())[0]["title"]


def test_ENG_06_report_and_save_result_print_on_a_windows_console(emoji_item, windows_console, tmp_path):
    # Given a Windows console and a result file that is not JSON
    broken = tmp_path / "resultado.json"
    broken.write_text("{ roto 🤖", encoding="utf-8")
    windows_console.install()

    # When the result is saved and the report is printed
    save_result.main([VIDEO, str(broken), "--data", str(emoji_item)])
    report.main([VIDEO, "--data", str(emoji_item)])

    # Then neither stops, and both say what happened
    out = windows_console.output()
    assert "no es JSON" in out and "rechazado" in out


@pytest.mark.parametrize("module", [load_playlist, load_shared, import_prototype],
                         ids=["load_playlist", "load_shared", "import_prototype"])
def test_ENG_06_every_command_writes_utf_8(module, monkeypatch):
    # Given a Windows console
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", console)

    # When a command's console setup runs
    module.utf8_console()

    # Then its output is UTF-8
    assert sys.stdout.encoding.lower().replace("-", "") == "utf8"
