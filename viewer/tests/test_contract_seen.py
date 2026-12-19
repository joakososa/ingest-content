"""Contract test of the viewer's seen state against docs/contracts/local-store.odcs.yaml, object `seen` (1.3.0):
what the viewer writes in `data/seen.json` matches the contract, and it reads only what the contract allows.

Tests are Given-When-Then. Items are invented (conftest.py).
"""

from __future__ import annotations

import json

import pytest

from engine.tests.conftest import invented_news_result
from engine.tests.test_contract_local_store import contract_errors, schema_object
from viewer import serve
from viewer.tests.conftest import add_item

NEWS, OTHER = "news0000001", "news0000002"


def seen_rows(data_dir) -> list:
    return json.loads((data_dir / serve.SEEN_FILE).read_text(encoding="utf-8"))


def test_the_seen_object_of_the_contract_is_the_viewers_file():
    # Given the contract's seen object
    seen = schema_object("seen")

    # When its file and place are read
    location = next(c["value"] for c in seen["customProperties"] if c["property"] == "location")

    # Then it is the file the viewer writes, beside the item folders
    assert seen["physicalName"] == serve.SEEN_FILE
    assert location == f"data/{serve.SEEN_FILE}"


def test_the_seen_file_written_by_the_viewer_matches_the_contract(data_dir, viewer):
    # Given two ready items
    for video_id in (NEWS, OTHER):
        add_item(data_dir, video_id, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())

    # When both are marked as seen
    viewer.mark(NEWS, True)
    viewer.mark(OTHER, True)

    # Then the file is a list with one row per seen item, each matching the contract exactly
    rows = seen_rows(data_dir)
    assert isinstance(rows, list)
    assert [r["video_id"] for r in rows] == [NEWS, OTHER]
    for row in rows:
        assert contract_errors("seen", row, exact=True) == []


def test_unmarking_removes_the_items_row(data_dir, viewer):
    # Given two items marked as seen
    for video_id in (NEWS, OTHER):
        add_item(data_dir, video_id, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
        viewer.mark(video_id, True)

    # When one is unmarked
    viewer.mark(NEWS, False)

    # Then only its row is gone ("unmarking removes the row")
    assert [r["video_id"] for r in seen_rows(data_dir)] == [OTHER]


def test_marking_an_item_again_keeps_one_row_with_the_first_date(data_dir):
    # Given an item marked as seen
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    serve.write_seen(data_dir, NEWS, True, now="2026-12-10T10:00:00+00:00")

    # When it is marked again later
    serve.write_seen(data_dir, NEWS, True, now="2026-12-11T10:00:00+00:00")

    # Then it still has one row, with the first date
    assert seen_rows(data_dir) == [{"video_id": NEWS, "seen_at": "2026-12-10T10:00:00+00:00"}]


def test_a_row_of_an_item_not_in_the_inbox_is_ignored(data_dir, viewer):
    # Given a seen file with a row for a video that is not in data/items/
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    (data_dir / serve.SEEN_FILE).write_text(json.dumps([{"video_id": OTHER, "seen_at": "2026-12-10T10:00:00+00:00"}]),
                                            encoding="utf-8")

    # When the items are listed
    # Then only the inbox's item is listed, not seen
    assert [(i["video_id"], i["seen"]) for i in viewer.items()] == [(NEWS, False)]


@pytest.mark.parametrize("rows", [
    {"video_id": NEWS, "seen_at": "2026-12-10T10:00:00+00:00"},
    [{"video_id": "corto", "seen_at": "2026-12-10T10:00:00+00:00"}],
    [{"video_id": NEWS}],
    [{"video_id": NEWS, "seen_at": 3}],
], ids=["not a list", "bad video id", "no seen_at", "seen_at not a text"])
def test_a_seen_file_outside_the_contract_is_reported_and_left_as_it_is(data_dir, viewer, rows):
    # Given a ready item and a seen file the contract does not allow
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    text = json.dumps(rows)
    (data_dir / serve.SEEN_FILE).write_text(text, encoding="utf-8")

    # When the items are listed and the item is marked
    listed, marked = viewer.request("GET", "/api/items"), viewer.mark(NEWS, True)

    # Then both fail, and the file is not overwritten
    assert (listed.status, marked.status) == (500, 500)
    assert (data_dir / serve.SEEN_FILE).read_text(encoding="utf-8") == text
