"""Tests of the local viewer's server (docs/specs/viewer.md, ADR-0017): its JSON API and the page it serves.

Tests are Given-When-Then. Items are invented (conftest.py). The page itself is tested with Playwright
(`e2e/viewer.spec.ts`).
"""

from __future__ import annotations

import json

from engine import results, store
from engine.tests.conftest import invented_news_result, invented_talk_result
from viewer import serve
from viewer.tests.conftest import add_item, start_viewer

NEWS, TALK, PENDING, FAILED = "news0000001", "talk0000001", "pend0000001", "fail0000001"


# --- VIEW-01: the items, last added first ---------------------------------------------------------------------------


def test_VIEW_01_the_server_listens_only_on_this_pc(data_dir):
    # Given the viewer's server made with its defaults
    server = serve.make_server(data_dir, port=0)

    # When its address is read
    host = server.server_address[0]
    server.server_close()

    # Then it listens only on 127.0.0.1, so nothing on the network can reach it (ADR-0017)
    assert host == "127.0.0.1"


def test_VIEW_01_it_serves_the_page_in_spanish(viewer):
    # Given the viewer running
    # When the page is asked for
    response = viewer.request("GET", "/")

    # Then it is an HTML page in Spanish with the Noticias and Charlas tabs
    assert response.status == 200
    assert '<html lang="es"' in response.body
    assert "Noticias" in response.body and "Charlas" in response.body


def test_VIEW_01_items_are_listed_last_added_first(data_dir, viewer):
    # Given three items added at different times, not in that order
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    add_item(data_dir, TALK, added_at="2026-12-03T10:00:00+00:00", result=invented_talk_result())
    add_item(data_dir, PENDING, added_at="2026-12-01T10:00:00-03:00")

    # When the viewer lists them
    listed = [i["video_id"] for i in viewer.items()]

    # Then the last added comes first
    assert listed == [TALK, NEWS, PENDING]


def test_VIEW_01_the_order_compares_moments_not_texts(data_dir, viewer):
    # Given two items whose dates sort the other way as text, because of their offsets
    add_item(data_dir, NEWS, added_at="2026-12-02T09:00:00-03:00")  # 12:00 UTC
    add_item(data_dir, TALK, added_at="2026-12-02T11:00:00+00:00")  # 11:00 UTC

    # When the viewer lists them
    listed = [i["video_id"] for i in viewer.items()]

    # Then the one added later in time comes first
    assert listed == [NEWS, TALK]


def test_VIEW_01_folders_in_progress_and_stray_files_are_skipped(data_dir, viewer):
    # Given one item, a folder being built by the engine (name starting with ".") and a stray file
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00")
    (store.items_dir(data_dir) / ".new-abc").mkdir()
    (store.items_dir(data_dir) / "notes.txt").write_text("x", encoding="utf-8")

    # When the viewer lists the items
    # Then only the item is listed
    assert [i["video_id"] for i in viewer.items()] == [NEWS]


def test_VIEW_01_an_empty_inbox_lists_nothing(viewer):
    # Given no data folder at all
    # When the viewer lists the items
    # Then the list is empty, not an error
    assert viewer.items() == []


# --- VIEW-02, VIEW-03: what a card or sheet needs --------------------------------------------------------------------


def test_VIEW_02_a_ready_news_item_comes_with_its_video_data_and_its_card(data_dir, viewer):
    # Given a ready news item
    card = invented_news_result()
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=card, title="Una noticia inventada")

    # When the viewer lists it
    item = viewer.item(NEWS)

    # Then it has the video's data from its metadata and the card as the engine kept it
    assert item["status"] == "ready"
    assert item["video"] == {"title": "Una noticia inventada", "channel": "Canal de prueba",
                             "upload_date": "20261120", "duration": 90}
    assert item["result"] == {**card, "written_at": "2026-12-02T10:00:00+00:00"}  # dated by the engine (1.3.1)


def test_VIEW_03_a_ready_talk_item_comes_with_its_sheet(data_dir, viewer):
    # Given a ready talk item
    sheet = invented_talk_result()
    add_item(data_dir, TALK, added_at="2026-12-02T10:00:00+00:00", result=sheet)

    # When the viewer lists it
    item = viewer.item(TALK)

    # Then it carries the whole sheet: speakers, type, thesis, sections with short and long text, and quality
    # (dated by the engine when it kept it: contract 1.3.1)
    assert item["result"] == {**sheet, "written_at": "2026-12-02T10:00:00+00:00"}


# --- VIEW-05: seen state ----------------------------------------------------------------------------------------------


def test_VIEW_05_an_item_marked_as_seen_is_listed_as_seen(data_dir, viewer):
    # Given a ready item not seen
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    assert viewer.item(NEWS)["seen"] is False

    # When it is marked as seen
    response = viewer.mark(NEWS, True)

    # Then the answer and the list say it is seen
    assert response.status == 200
    assert response.body == {"video_id": NEWS, "seen": True}
    assert viewer.item(NEWS)["seen"] is True


def test_VIEW_05_an_item_can_be_unmarked(data_dir, viewer):
    # Given a ready item marked as seen
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    viewer.mark(NEWS, True)

    # When it is unmarked
    response = viewer.mark(NEWS, False)

    # Then it is no longer seen
    assert response.status == 200
    assert viewer.item(NEWS)["seen"] is False
    # and its mark is gone from the seen file
    assert json.loads((data_dir / serve.SEEN_FILE).read_text(encoding="utf-8")) == []


def test_VIEW_05_the_seen_state_survives_restarting_the_viewer(data_dir, viewer):
    # Given an item marked as seen
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    viewer.mark(NEWS, True)

    # When another viewer is started on the same data (another browser, or the PC restarted)
    other, stop = start_viewer(data_dir)
    try:
        seen = other.item(NEWS)["seen"]
    finally:
        stop()

    # Then it is still seen: the state is in a file on the PC, not in the browser
    assert seen is True


def test_VIEW_05_the_seen_state_survives_processing_the_item_again(data_dir, viewer):
    # Given a ready item marked as seen
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    viewer.mark(NEWS, True)

    # When the engine keeps a new result for it (ENG-07)
    assert results.save_result(data_dir, NEWS, invented_news_result(summary="Otra versión. Inventada.")).accepted

    # Then it is still seen, and the new card is the one listed
    item = viewer.item(NEWS)
    assert item["seen"] is True
    assert item["result"]["summary"] == "Otra versión. Inventada."


def test_VIEW_05_marking_does_not_touch_the_item_folder(data_dir, viewer):
    # Given a ready item
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    folder = store.item_dir(data_dir, NEWS)
    before = {p.name: p.read_bytes() for p in folder.iterdir()}

    # When it is marked and unmarked
    viewer.mark(NEWS, True)
    viewer.mark(NEWS, False)

    # Then the engine's files are unchanged: the seen state lives in its own file (ADR-0017)
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before
    assert (data_dir / serve.SEEN_FILE).exists()


def test_VIEW_05_an_unknown_item_cannot_be_marked(data_dir, viewer):
    # Given an inbox without that item
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00")

    # When an unknown video, or a name that is not a video id, is marked
    unknown = viewer.mark("zzzzzzzzzzz", True)
    not_an_id = viewer.request("PUT", "/api/items/..%2Fitems/seen", {"seen": True})

    # Then both are refused and nothing is written
    assert unknown.status == 404
    assert not_an_id.status == 404
    assert not (data_dir / serve.SEEN_FILE).exists()


def test_VIEW_05_a_mark_without_a_yes_or_no_is_refused(data_dir, viewer):
    # Given a ready item
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())

    # When it is marked with a body that is not {"seen": true|false}
    answers = [viewer.request("PUT", f"/api/items/{NEWS}/seen", body).status
               for body in ({"seen": "sí"}, {}, [True], {"seen": True, "x": 1})]
    answers.append(viewer.request("PUT", f"/api/items/{NEWS}/seen", raw=b"{no es json").status)

    # Then each is refused and the item is still not seen
    assert answers == [400] * 5
    assert viewer.item(NEWS)["seen"] is False


def test_VIEW_05_a_broken_seen_file_is_reported_and_not_overwritten(data_dir, viewer):
    # Given a ready item and a seen file that is not valid JSON (e.g. edited by hand)
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())
    (data_dir / serve.SEEN_FILE).write_text("[roto", encoding="utf-8")

    # When the items are listed and the item is marked
    listed = viewer.request("GET", "/api/items")
    marked = viewer.mark(NEWS, True)

    # Then both fail with the reason in Spanish, and the file is left as it was, so no state is lost
    assert listed.status == 500 and serve.SEEN_FILE in listed.body["error"]
    assert marked.status == 500
    assert (data_dir / serve.SEEN_FILE).read_text(encoding="utf-8") == "[roto"


# --- VIEW-06: pending and failed --------------------------------------------------------------------------------------


def test_VIEW_06_pending_and_failed_items_are_listed_with_their_reasons(data_dir, viewer):
    # Given a pending item whose last result was refused, and a failed item
    add_item(data_dir, PENDING, added_at="2026-12-02T10:00:00+00:00")
    store.update_item(data_dir, PENDING, rejected_reason="el resultado no se guardó: inventado")
    add_item(data_dir, FAILED, added_at="2026-12-01T10:00:00+00:00", status=store.FAILED,
             reason="el video es privado")

    # When the viewer lists them
    pending, failed = viewer.item(PENDING), viewer.item(FAILED)

    # Then the pending one has its title and why its result was refused, and the failed one its reason
    assert pending["status"] == "pending" and pending["result"] is None
    assert pending["video"]["title"]
    assert pending["rejected_reason"] == "el resultado no se guardó: inventado"
    assert failed["status"] == "failed" and failed["reason"] == "el video es privado"
    # and a failed item without metadata has no video data, not an error
    assert failed["video"] is None


# --- Only this PC's browser can use it (ADR-0017) -------------------------------------------------------------------


def test_ADR_0017_a_request_for_another_host_name_is_refused(data_dir, viewer):
    # Given a ready item
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())

    # When a page served under another name reaches the server (DNS rebinding) and asks for the items or marks one
    headers = {"Host": f"evil.example:{viewer.port}"}
    listed = viewer.request("GET", "/api/items", headers=headers)
    marked = viewer.request("PUT", f"/api/items/{NEWS}/seen", {"seen": True}, headers=headers)

    # Then both are refused
    assert listed.status == 403 and marked.status == 403
    assert viewer.item(NEWS)["seen"] is False


def test_ADR_0017_localhost_is_accepted_as_a_host_name(data_dir, viewer):
    # Given the viewer running
    # When the page is opened as localhost
    response = viewer.request("GET", "/api/items", headers={"Host": f"localhost:{viewer.port}"})

    # Then it is served
    assert response.status == 200


def test_ADR_0017_a_mark_that_is_not_json_is_refused(data_dir, viewer):
    # Given a ready item
    add_item(data_dir, NEWS, added_at="2026-12-02T10:00:00+00:00", result=invented_news_result())

    # When another site's form posts a mark as plain text (a "simple" request a browser sends without asking)
    response = viewer.request("PUT", f"/api/items/{NEWS}/seen", raw=json.dumps({"seen": True}).encode(),
                              headers={"Content-Type": "text/plain"})

    # Then it is refused
    assert response.status == 415
    assert viewer.item(NEWS)["seen"] is False


def test_ADR_0017_the_api_answers_are_not_cached(viewer):
    # Given the viewer running
    # When the items are asked for
    import urllib.request

    with urllib.request.urlopen(viewer.base + "/api/items", timeout=5) as response:
        cache = response.headers.get("Cache-Control")

    # Then the answer says not to keep it, so the page always shows the current state
    assert cache == "no-store"


def test_ADR_0017_unknown_paths_are_not_found(viewer):
    # Given the viewer running
    # When a path it does not serve is asked for, including one that tries to leave its folder
    answers = [viewer.request("GET", path).status for path in ("/nada", "/static/../serve.py", "/api/nada")]

    # Then each is not found
    assert answers == [404, 404, 404]
