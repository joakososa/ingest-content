"""SYNC-01 (what the engine processes appears in the app without manual steps; sending it again duplicates nothing) and
SYNC-02 (what was processed before is sent too, with its seen marks; transcripts never), from the PC's side: the
sending script and its login (ADR-0020, The engine sends its results with Access Managed OAuth).

Tests are Given-When-Then, against a fake app and a fake Access on 127.0.0.1 (fake_cloud.py). Items are invented.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
import yaml

from engine import access_login, results, send, store
from engine.tests.conftest import (INVENTED_TRANSCRIPT, invented_metadata, invented_news_result, invented_talk_result,
                                   snapshot)
from engine.tests.fake_cloud import FakeCloud, MemoryVault

TALK, NEWS, THIRD = "charla00001", "noticia0001", "charla00002"
OPENAPI = Path(__file__).resolve().parents[2] / "docs" / "contracts" / "openapi.yaml"


@pytest.fixture
def cloud():
    fake = FakeCloud()
    yield fake
    fake.close()


@pytest.fixture
def vault() -> MemoryVault:
    return MemoryVault()


def add_item(data_dir: Path, video_id: str, result: dict | None, *, written_at: str = "2026-12-19T10:00:00-03:00",
             **metadata) -> None:
    """An item of the local store: ready with `result`, or pending without one."""
    if not store.has_item(data_dir, video_id):
        files = {store.METADATA_FILE: json.dumps(invented_metadata(video_id, **metadata)),
                 store.TRANSCRIPT_FILE: INVENTED_TRANSCRIPT.format(video_id=video_id)}
        store.create_item(data_dir, video_id, status=store.PENDING, origin="playlist",
                          added_at="2026-12-18T09:00:00-03:00", files=files)
    if result is not None:
        assert results.save_result(data_dir, video_id, result, now=lambda: written_at).accepted


def run(data_dir: Path, cloud: FakeCloud, vault: MemoryVault, *, wait: float = 5) -> send.Report:
    """What the command does, with the fake app, vault and browser."""
    login = access_login.AccessLogin(cloud.url, vault=vault, open_browser=cloud.browser, wait=wait)
    return send.send_results(data_dir, login)


# --- What is sent ----------------------------------------------------------------------------------------------------


def test_SYNC_01_sends_the_ready_items_and_only_them(data_dir, cloud, vault):
    # Given a ready talk, a ready news card, a pending item and a failed one
    add_item(data_dir, TALK, invented_talk_result())
    add_item(data_dir, NEWS, invented_news_result())
    add_item(data_dir, "pendiente01", None)
    store.create_item(data_dir, "fallido0001", status=store.FAILED, origin="playlist",
                      added_at="2026-12-18T09:00:00-03:00", reason="sin subtítulos", files={})
    # When the results are sent
    report = run(data_dir, cloud, vault)
    # Then the app has the ready ones and nothing else
    assert set(cloud.items) == {TALK, NEWS}
    assert sorted(report.created) == sorted([TALK, NEWS])
    assert report.complete


def test_SYNC_01_sending_again_sends_nothing(data_dir, cloud, vault):
    # Given results already sent
    add_item(data_dir, TALK, invented_talk_result())
    run(data_dir, cloud, vault)
    cloud.requests.clear()
    # When the script runs again
    report = run(data_dir, cloud, vault)
    # Then it only asks what the app has, even if the app answers the dates in UTC
    assert cloud.sent() == []
    assert report.unchanged == 1 and report.complete


def test_SYNC_01_sends_an_item_processed_again(data_dir, cloud, vault):
    # Given two results already sent, and one of them processed again
    add_item(data_dir, TALK, invented_talk_result())
    add_item(data_dir, NEWS, invented_news_result())
    run(data_dir, cloud, vault)
    cloud.requests.clear()
    add_item(data_dir, TALK, invented_talk_result(thesis="Otra tesis."), written_at="2026-12-20T10:00:00-03:00")
    # When the script runs
    report = run(data_dir, cloud, vault)
    # Then only that one is sent
    assert cloud.sent() == [TALK]
    assert report.updated == [TALK]
    assert cloud.items[TALK]["result"]["thesis"] == "Otra tesis."


@pytest.mark.parametrize("trouble", ["refuse", "broken"])
def test_SYNC_01_one_item_that_cannot_be_sent_does_not_stop_the_rest(data_dir, cloud, vault, trouble):
    # Given three results, one of which the app refuses, or fails with
    for video_id in (TALK, NEWS, THIRD):
        add_item(data_dir, video_id, invented_news_result())
    if trouble == "refuse":
        cloud.refuse[NEWS] = "Two sections start at the same second"
    else:
        cloud.broken.add(NEWS)
    # When they are sent
    report = run(data_dir, cloud, vault)
    # Then the others arrive, and the report names the one that did not, and why
    assert set(cloud.items) == {TALK, THIRD}
    assert [video_id for video_id, _ in report.not_sent] == [NEWS]
    assert NEWS in send.format_report(report)
    if trouble == "refuse":
        assert "Two sections start at the same second" in send.format_report(report)
    assert not report.complete


def test_SYNC_02_seen_marks_of_the_local_viewer_are_sent(data_dir, cloud, vault):
    # Given two items, one marked as seen in the local viewer
    add_item(data_dir, TALK, invented_talk_result())
    add_item(data_dir, NEWS, invented_news_result())
    store.write_json(data_dir / "seen.json", [{"video_id": NEWS, "seen_at": "2026-12-20T10:00:00-03:00"}])
    # When they are sent
    run(data_dir, cloud, vault)
    # Then each one says whether it was seen
    assert {video_id: item["seen"] for video_id, item in cloud.items.items()} == {TALK: False, NEWS: True}


def test_SYNC_02_nothing_is_sent_if_the_seen_marks_cannot_be_read(data_dir, cloud, vault):
    # Given an item and a broken seen file
    add_item(data_dir, TALK, invented_talk_result())
    (data_dir / "seen.json").write_text("{", encoding="utf-8")
    # When the script runs
    # Then it stops before sending, because an item's mark is only taken the first time
    with pytest.raises(send.CannotSend, match="seen.json"):
        run(data_dir, cloud, vault)
    assert cloud.requests == []


def test_SYNC_02_neither_the_transcript_nor_other_data_of_the_video_is_sent(data_dir, cloud, vault):
    # Given an item with a transcript, and texts that only its transcript, description and chapters have
    add_item(data_dir, TALK, invented_talk_result(), description="DESCRIPCION-PRIVADA",
             chapters=[{"start_time": 0.0, "title": "CAPITULO-PRIVADO", "end_time": 90.0}])
    # When it is sent
    run(data_dir, cloud, vault)
    # Then none of them is in what the app received
    received = json.dumps(cloud.items, ensure_ascii=False)
    for private in ("una charla que no existe", "DESCRIPCION-PRIVADA", "CAPITULO-PRIVADO", "canal-de-prueba"):
        assert private not in received


def test_SYNC_02_the_old_longer_version_stays_on_the_pc(data_dir, cloud, vault):
    # Given a sheet from before talk-v3, with a longer version
    sections = [{"t": 0, "title": "Introducción", "short": "Corto.", "long": "VERSION-LARGA"}]
    add_item(data_dir, TALK, invented_talk_result(sections=sections))
    before = snapshot(data_dir)
    # When it is sent
    run(data_dir, cloud, vault)
    # Then the app gets the section without it, and nothing changes on the PC
    assert cloud.items[TALK]["result"]["sections"] == [{"t": 0, "title": "Introducción", "short": "Corto."}]
    assert snapshot(data_dir) == before


@pytest.mark.parametrize("result", [invented_talk_result(), invented_news_result()], ids=["talk", "news"])
def test_what_is_sent_matches_the_api_contract(data_dir, cloud, vault, result):
    # Given the SyncItem schema of the API's contract
    contract = yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))
    schema = {"$ref": "#/components/schemas/SyncItem", "components": contract["components"]}
    # When an item is sent
    add_item(data_dir, TALK, result)
    run(data_dir, cloud, vault)
    # Then it is valid for the contract, with the publication date as a date
    jsonschema.Draft202012Validator(schema).validate(cloud.items[TALK])
    assert cloud.items[TALK]["video"]["publishedOn"] == "2026-11-20"


# --- The login ---------------------------------------------------------------------------------------------------------


def test_ADR_0020_the_first_time_he_logs_in_and_then_no_more(data_dir, cloud, vault):
    # Given a PC that never logged in
    add_item(data_dir, TALK, invented_talk_result())
    # When the script runs twice
    run(data_dir, cloud, vault)
    add_item(data_dir, NEWS, invented_news_result())
    run(data_dir, cloud, vault)
    # Then he logged in once and both arrived
    assert cloud.logins == 1
    assert set(cloud.items) == {TALK, NEWS}


def test_ADR_0020_when_the_permission_expires_he_logs_in_again(data_dir, cloud, vault):
    # Given a permission that expired
    add_item(data_dir, TALK, invented_talk_result())
    run(data_dir, cloud, vault)
    cloud.expire_logins()
    add_item(data_dir, NEWS, invented_news_result())
    # When the script runs
    report = run(data_dir, cloud, vault)
    # Then it asks for the login again and sends
    assert cloud.logins == 2
    assert report.created == [NEWS]


def test_ADR_0020_a_token_that_expires_halfway_is_renewed_without_asking(data_dir, cloud, vault):
    # Given three results and a token that stops working after two calls
    for video_id in (TALK, NEWS, THIRD):
        add_item(data_dir, video_id, invented_news_result())
    cloud.expire_after = 2
    # When they are sent
    report = run(data_dir, cloud, vault)
    # Then all arrive with a single login
    assert set(cloud.items) == {TALK, NEWS, THIRD}
    assert cloud.logins == 1 and report.complete


@pytest.mark.parametrize("answer", ["deny", "wrong-state", "ignore"])
def test_ADR_0020_without_a_login_nothing_is_sent_and_nothing_is_lost(data_dir, cloud, vault, answer):
    # Given a result, and a login that is refused, that answers something not asked for, or that nobody does
    add_item(data_dir, TALK, invented_talk_result())
    before = snapshot(data_dir)
    cloud.login_answer = answer
    # When the script runs
    # Then it stops saying so, sends nothing and leaves the PC as it was
    with pytest.raises(send.CannotSend, match="login"):
        run(data_dir, cloud, vault, wait=0.3)
    assert cloud.items == {} and vault.value is None
    assert snapshot(data_dir) == before
    # And the next run sends it
    cloud.login_answer = "accept"
    assert run(data_dir, cloud, vault).created == [TALK]


def test_ADR_0020_only_the_permission_that_expires_is_kept_and_never_in_a_file(data_dir, cloud, vault, tmp_path, capfd):
    # Given a run with a login
    add_item(data_dir, TALK, invented_talk_result())
    run(data_dir, cloud, vault)
    # When what was kept, written and printed is read
    kept = json.loads(vault.value)
    printed = "".join(capfd.readouterr())
    files = b"".join(snapshot(tmp_path).values()).decode()
    # Then the vault has the client and the refresh token, and no token is in a file nor on the screen
    assert set(kept) == {"client_id", "refresh_token"}
    for text in (printed, files):
        assert kept["refresh_token"] not in text and "access-" not in text


def test_ADR_0020_if_the_vault_does_not_accept_it_the_results_are_sent_anyway(data_dir, cloud, capsys):
    # Given a vault that cannot keep the permission
    add_item(data_dir, TALK, invented_talk_result())
    # When the script runs
    report = run(data_dir, cloud, MemoryVault(broken=True))
    # Then the results are sent, and it says that he will have to log in next time
    assert report.created == [TALK]
    assert "volver a entrar" in capsys.readouterr().out


@pytest.mark.parametrize("kept", ["{", "[]", '{"client_id": "x"}'])
def test_ADR_0020_a_kept_permission_that_cannot_be_read_means_logging_in(data_dir, cloud, kept):
    # Given something in the vault that is not a permission
    add_item(data_dir, TALK, invented_talk_result())
    # When the script runs
    run(data_dir, cloud, MemoryVault(kept))
    # Then he logs in
    assert cloud.logins == 1 and set(cloud.items) == {TALK}


def test_ADR_0020_an_address_without_https_is_refused_outside_this_pc():
    # Given an address that would send the token in the clear
    # When a login is prepared for it
    # Then it is refused
    with pytest.raises(access_login.LoginError, match="https"):
        access_login.AccessLogin("http://ingest.example", vault=MemoryVault(), open_browser=lambda url: None)


# --- The command -------------------------------------------------------------------------------------------------------


def test_SYNC_01_if_the_app_does_not_answer_the_command_says_so_without_failing_badly(data_dir, monkeypatch, capsys):
    # Given a result and an app that is not there
    add_item(data_dir, TALK, invented_talk_result())
    monkeypatch.setattr(access_login, "SystemVault", MemoryVault)
    gone = FakeCloud()
    gone.close()
    # When the command runs
    code = send.main(["--data", str(data_dir), "--url", gone.url])
    # Then it ends with an error code and a plain message, and the result waits for the next run
    out = capsys.readouterr().out
    assert code == 1
    assert "no se enviaron" in out and "próxima" in out


def test_SYNC_01_procesar_ends_by_sending_the_results():
    # Given the /procesar command
    text = (Path(__file__).resolve().parents[2] / ".claude" / "commands" / "procesar.md").read_text(encoding="utf-8")
    # When its steps are read
    # Then the results are sent after keeping them and before the report, which says how it went
    sending = text.index("uv run engine/send.py")
    assert text.index("uv run engine/save_result.py") < sending < text.index("uv run engine/report.py")
    # And also when there is nothing to process: an earlier run may have left results without sending
    assert "If the list is empty, say so and go to step 6" in text
