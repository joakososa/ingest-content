"""ENG-09 (videos whose transcript Joaquin already has from the prototype can be imported) and ENG-08 (captured
content stays only on Joaquin's PC), as decided in ADR-0018 (Import the prototype's transcripts).

Tests are Given-When-Then (ADR-0014). Fixtures are invented (conftest.py).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from engine import store
from engine.import_prototype import import_prototype, main
from engine.tests.conftest import invented_metadata, snapshot

VIDEO = "abcDEF12345"
OTHER = "zyx_W-98765"
THIRD = "Q1w2E3r4T5y"


# --- Importing ---------------------------------------------------------------------------------------------------


def test_ENG_09_imports_a_prototype_video_as_a_pending_item_with_its_transcript_and_metadata(prototype, data_dir):
    # Given a prototype folder with one downloaded video
    source = prototype.add_video(VIDEO)

    # When it is imported
    report = import_prototype(prototype.root, data_dir)

    # Then the video is a pending item, marked as imported, with the prototype's metadata and transcript unchanged
    assert report.imported == [VIDEO]
    item = store.read_item(data_dir, VIDEO)
    assert item["video_id"] == VIDEO
    assert item["status"] == "pending"
    assert item["origin"] == "prototype"
    item_dir = store.item_dir(data_dir, VIDEO)
    assert (item_dir / "metadata.json").read_bytes() == (source / "metadata.json").read_bytes()
    assert (item_dir / "transcript.md").read_bytes() == (source / "transcript.md").read_bytes()


def test_ENG_09_an_imported_item_is_added_on_the_date_the_prototype_captured_it(prototype, data_dir):
    # Given a video the prototype downloaded on 2026-12-01 at 14:31:56 UTC
    prototype.add_video(VIDEO, metadata=invented_metadata(VIDEO, fetched_at="2026-12-01T14:31:56+00:00"))

    # When it is imported
    import_prototype(prototype.root, data_dir)

    # Then its "added" date is that capture date, so the viewer orders it by when it was captured (VIEW-01)
    assert store.read_item(data_dir, VIDEO)["added_at"] == "2026-12-01T14:31:56+00:00"


def test_ENG_09_import_asks_youtube_nothing(prototype, data_dir, no_network):
    # Given a prototype folder with several videos, and no network allowed
    for video_id in (VIDEO, OTHER, THIRD):
        prototype.add_video(video_id)

    # When they are imported
    report = import_prototype(prototype.root, data_dir)

    # Then all of them become pending items without any request (no_network fails the test on any connection)
    assert sorted(report.imported) == sorted([VIDEO, OTHER, THIRD])
    assert all(store.read_item(data_dir, v)["status"] == "pending" for v in (VIDEO, OTHER, THIRD))


def test_ENG_09_does_not_import_the_prototype_results_nor_its_raw_captions(prototype, data_dir):
    # Given a prototype video that also has the prototype's results and raw captions
    prototype.add_video(VIDEO, extra_files={"ideas.json": "[]", "news.json": "{}", "captions.json3": "{}"})

    # When it is imported
    import_prototype(prototype.root, data_dir)

    # Then only the metadata and the transcript are copied (cards and sheets are written from scratch)
    files = sorted(p.name for p in store.item_dir(data_dir, VIDEO).iterdir())
    assert files == ["item.json", "metadata.json", "transcript.md"]


def test_ENG_09_ignores_the_prototype_run_logs(prototype, data_dir):
    # Given a prototype folder with its run logs next to the videos
    prototype.add_video(VIDEO)
    (prototype.data / "_runs").mkdir()
    (prototype.data / "_runs" / "20261201-113346.json").write_text("{}", encoding="utf-8")

    # When it is imported
    report = import_prototype(prototype.root, data_dir)

    # Then the logs are neither imported nor reported as a failed video
    assert report.imported == [VIDEO]
    assert report.rejected == []


# --- Importing again ---------------------------------------------------------------------------------------------


def test_ENG_09_importing_a_video_already_in_the_inbox_changes_nothing(prototype, data_dir):
    # Given a video that is already in the inbox, processed and ready, with other files than the prototype's
    item_dir = store.item_dir(data_dir, VIDEO)
    item_dir.mkdir(parents=True)
    (item_dir / "item.json").write_text(json.dumps({"video_id": VIDEO, "status": "ready"}), encoding="utf-8")
    (item_dir / "metadata.json").write_text(json.dumps(invented_metadata(VIDEO, title="Otro título")), "utf-8")
    (item_dir / "transcript.md").write_text("[00:00] Otra transcripción.\n", encoding="utf-8")
    (item_dir / "result.json").write_text("{}", encoding="utf-8")
    before = snapshot(data_dir)
    # and the prototype has the same video
    prototype.add_video(VIDEO)

    # When the prototype is imported
    report = import_prototype(prototype.root, data_dir)

    # Then the item is left exactly as it was, and the report says it was already there
    assert snapshot(data_dir) == before
    assert report.imported == []
    assert report.already_present == [VIDEO]


def test_ENG_09_running_the_import_twice_is_safe(prototype, data_dir):
    # Given a prototype folder that was already imported once
    prototype.add_video(VIDEO)
    prototype.add_video(OTHER)
    import_prototype(prototype.root, data_dir)
    after_first = snapshot(data_dir)

    # When it is imported again
    report = import_prototype(prototype.root, data_dir)

    # Then nothing changes and both videos are reported as already present
    assert snapshot(data_dir) == after_first
    assert report.imported == []
    assert sorted(report.already_present) == sorted([VIDEO, OTHER])


def test_ENG_09_import_leaves_the_prototype_folder_untouched(prototype, data_dir):
    # Given a prototype folder with a video
    prototype.add_video(VIDEO)
    before = snapshot(prototype.root)

    # When it is imported
    import_prototype(prototype.root, data_dir)

    # Then the prototype's files are the same as before (it is only read)
    assert snapshot(prototype.root) == before


# --- Folders that cannot be imported (ADR-0018: checked before importing) ------------------------------------------


def _without(key: str) -> dict:
    meta = invented_metadata(VIDEO)
    del meta[key]
    return meta


REJECTED_CASES = {
    "no transcript (the video without subtitles)": dict(transcript=""),
    "no metadata": dict(metadata=""),
    "metadata is not valid JSON": dict(metadata="{ esto no es JSON"),
    "metadata is not an object": dict(metadata="[]"),
    "no id": dict(metadata=_without("id")),
    "no link": dict(metadata=_without("url")),
    "no title": dict(metadata=_without("title")),
    "blank title": dict(metadata=invented_metadata(VIDEO, title="  ")),
    "no channel": dict(metadata=_without("channel")),
    "no upload date": dict(metadata=_without("upload_date")),
    "upload date not YYYYMMDD": dict(metadata=invented_metadata(VIDEO, upload_date="2026-11-20")),
    "no duration": dict(metadata=_without("duration")),
    "duration zero": dict(metadata=invented_metadata(VIDEO, duration=0)),
    "duration not a whole number": dict(metadata=invented_metadata(VIDEO, duration="90")),
    "metadata id is another video": dict(metadata=invented_metadata(OTHER)),
    "transcript without timestamps": dict(transcript="# Título\n\nTexto sin marcas de tiempo.\n"),
    "folder name is not a video id": dict(folder="no-es-un-id"),
}


@pytest.mark.parametrize("case", REJECTED_CASES.values(), ids=REJECTED_CASES.keys())
def test_ENG_09_does_not_import_a_folder_that_lacks_what_the_cards_need(prototype, data_dir, case):
    # Given a prototype folder with one valid video and one that is broken in some way
    prototype.add_video(OTHER)
    folder = prototype.add_video(VIDEO, **case)

    # When it is imported
    report = import_prototype(prototype.root, data_dir)

    # Then the valid video is imported, the broken one is not, and the report lists it with a reason
    assert report.imported == [OTHER]
    assert [name for name, _ in report.rejected] == [folder.name]
    assert report.rejected[0][1].strip()
    assert not store.item_dir(data_dir, VIDEO).exists()
    assert sorted(p.name for p in store.items_dir(data_dir).iterdir()) == [OTHER]


def test_ENG_09_a_broken_folder_does_not_leave_a_half_imported_item(prototype, data_dir, monkeypatch):
    # Given a valid prototype video, and a copy that fails halfway through
    prototype.add_video(VIDEO)
    real_copy = shutil.copyfile
    calls = []

    def failing_copy(src, dst, *args, **kwargs):
        calls.append(src)
        if len(calls) == 2:
            raise OSError("disco lleno")
        return real_copy(src, dst, *args, **kwargs)

    monkeypatch.setattr(shutil, "copyfile", failing_copy)

    # When it is imported
    report = import_prototype(prototype.root, data_dir)

    # Then the video is reported as not imported and no item (complete or partial) is left in the inbox
    assert report.imported == []
    assert [name for name, _ in report.rejected] == [VIDEO]
    assert list(store.items_dir(data_dir).iterdir()) == []


# --- Command line -------------------------------------------------------------------------------------------------


def test_ENG_09_the_command_prints_a_report_in_plain_words(prototype, data_dir, capsys):
    # Given a prototype folder with two good videos, one already imported, and one without subtitles
    prototype.add_video(VIDEO)
    prototype.add_video(OTHER)
    import_prototype(prototype.root, data_dir)
    prototype.add_video(THIRD)
    prototype.add_video("noSubs00000", transcript="")

    # When the command is run
    code = main([str(prototype.root), "--data", str(data_dir)])

    # Then it succeeds and says, in Spanish, how many were imported, already there and not imported, and why
    out = capsys.readouterr().out
    assert code == 0
    assert "1 importado" in out
    assert "2 ya estaban" in out
    assert "1 no importado" in out
    assert "noSubs00000" in out and "transcript.md" in out


def test_ENG_09_the_command_refuses_a_folder_that_is_not_the_prototype(tmp_path, data_dir, capsys):
    # Given a folder without the prototype's `data/` folder
    not_prototype = tmp_path / "otra-carpeta"
    not_prototype.mkdir()

    # When the command is run with it
    code = main([str(not_prototype), "--data", str(data_dir)])

    # Then it fails with a message that says what it expected, and creates nothing
    assert code != 0
    assert "data" in capsys.readouterr().err
    assert not data_dir.exists()


# --- ENG-08: captured content stays out of the repository -----------------------------------------------------------


def test_ENG_08_the_engine_keeps_items_in_the_git_ignored_data_folder():
    # Given the engine's default data folder
    repo = Path(__file__).resolve().parents[2]

    # When an item's files are placed there
    default = store.DEFAULT_DATA_DIR
    item_files = [store.item_dir(default, VIDEO) / name for name in ("item.json", "metadata.json", "transcript.md")]

    # Then the folder is the repo's `data/`, and git ignores every file in it
    assert default == repo / "data"
    if shutil.which("git") is None or not (repo / ".git").exists():
        pytest.skip("not a git checkout")
    relative = [p.relative_to(repo).as_posix() for p in item_files]  # git takes and prints "/" on Windows too
    result = subprocess.run(["git", "check-ignore", "--no-index", *relative], cwd=repo, capture_output=True, text=True)
    assert sorted(result.stdout.split()) == sorted(relative)
