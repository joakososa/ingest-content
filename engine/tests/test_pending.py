"""ENG-03 (the engine decides whether each video is news or a talk, asking Joaquin when unclear) and ENG-07 (processing
again): `engine/pending.py` lists what `/procesar` needs to decide the kind of each item and give it to a subagent.

Tests are Given-When-Then. Fixtures are invented (conftest.py): no network.
"""

from __future__ import annotations

import json

from engine import results, store
from engine.pending import list_items, main
from engine.tests.conftest import (
    INVENTED_TRANSCRIPT,
    invented_metadata,
    invented_news_result,
)


def add(data_dir, video_id: str, added_at: str, status: str = store.PENDING, **meta) -> None:
    files = {}
    if status != store.FAILED:
        files = {store.METADATA_FILE: json.dumps(invented_metadata(video_id, **meta)),
                 store.TRANSCRIPT_FILE: INVENTED_TRANSCRIPT.format(video_id=video_id)}
    store.create_item(data_dir, video_id, status=store.PENDING if status == store.READY else status,
                      origin="playlist", added_at=added_at, files=files,
                      reason="el video es privado" if status == store.FAILED else None)
    if status == store.READY:
        assert results.save_result(data_dir, video_id, invented_news_result()).accepted


def test_ENG_03_lists_the_pending_items_with_what_deciding_their_kind_needs(data_dir):
    # Given two pending items added at different times
    add(data_dir, "newer000001", "2026-12-18T15:00:00+00:00", title="Una noticia inventada", duration=300)
    add(data_dir, "older000001", "2026-12-17T15:00:00+00:00", title="Una charla inventada", duration=3600)

    # When the pending items are listed
    items = list_items(data_dir)

    # Then both come, oldest first, with their files and the metadata the kind decision reads
    assert [i["video_id"] for i in items] == ["older000001", "newer000001"]
    first = items[0]
    assert first["title"] == "Una charla inventada" and first["duration"] == 3600
    assert first["channel"] and first["description"] is not None and first["chapters"] == ["Introducción"]
    assert first["metadata_file"].endswith("metadata.json") and first["transcript_file"].endswith("transcript.md")
    assert first["status"] == store.PENDING


def test_ENG_03_ready_and_failed_items_are_not_listed_by_default(data_dir):
    # Given a ready, a failed and a pending item
    add(data_dir, "ready000001", "2026-12-17T15:00:00+00:00", status=store.READY)
    add(data_dir, "failed00001", "2026-12-17T15:00:00+00:00", status=store.FAILED)
    add(data_dir, "pending0001", "2026-12-18T15:00:00+00:00")

    # When the items to process are listed
    # Then only the pending one comes
    assert [i["video_id"] for i in list_items(data_dir)] == ["pending0001"]


def test_ENG_07_items_named_by_id_include_ready_ones_to_process_again(data_dir):
    # Given a ready item and a failed one
    add(data_dir, "ready000001", "2026-12-17T15:00:00+00:00", status=store.READY)
    add(data_dir, "failed00001", "2026-12-17T15:00:00+00:00", status=store.FAILED)

    # When both are asked for by id
    items = list_items(data_dir, ["ready000001", "failed00001", "missing0001"])

    # Then the ready one is listed to be processed again; the failed and missing ones are left out
    assert [i["video_id"] for i in items] == ["ready000001"]
    assert items[0]["status"] == store.READY


def test_ENG_05_a_pending_item_shows_why_its_last_result_was_refused(data_dir):
    # Given a pending item whose last result was refused
    add(data_dir, "pending0001", "2026-12-18T15:00:00+00:00")
    refused = results.save_result(data_dir, "pending0001", {"kind": "news"})

    # When it is listed
    # Then the reason comes with it, so the next try can avoid it
    assert list_items(data_dir)[0]["rejected_reason"] == refused.reason


def test_ENG_03_the_command_prints_the_list_as_json(data_dir, capsys):
    # Given a pending item
    add(data_dir, "pending0001", "2026-12-18T15:00:00+00:00")

    # When the command is run
    code = main(["--data", str(data_dir)])

    # Then it prints the list as JSON
    assert code == 0
    assert [i["video_id"] for i in json.loads(capsys.readouterr().out)] == ["pending0001"]
