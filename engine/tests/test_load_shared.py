"""CAP-06 (when Joaquin runs the engine, it first takes the videos waiting in the app, without manual steps; the ones it
cannot process become failed in the app, with the reason in plain words): the script that asks for them (ADR-0023, How a
shared video gets in).

Tests are Given-When-Then, against a fake app and a fake Access on 127.0.0.1 (fake_cloud.py) and a fake YouTube.
Videos are invented.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from engine import access_login, load_shared, pending, store
from engine.tests.conftest import FakeYouTube, invented_info, snapshot
from engine.tests.fake_cloud import FakeCloud, MemoryVault
from engine.tests.test_contract_local_store import contract_errors
from engine.youtube import YouTubeError

ONE, TWO, THREE = "compart0001", "compart0002", "compart0003"
NOW = datetime(2026, 12, 22, 15, 0, 0, tzinfo=timezone.utc)
PRIVATE = YouTubeError("ERROR: [youtube] Private video. Sign in if you've been granted access to this video")


@pytest.fixture
def cloud():
    fake = FakeCloud()
    yield fake
    fake.close()


def run(data_dir: Path, cloud: FakeCloud, youtube: FakeYouTube, sleeps: list | None = None) -> load_shared.Report:
    login = access_login.AccessLogin(cloud.url, vault=MemoryVault(), open_browser=cloud.browser, wait=5)
    return load_shared.load_shared(data_dir, login, youtube, sleep=(sleeps.append if sleeps is not None else lambda s: None),
                                   now=lambda: NOW)


def share(cloud: FakeCloud, *video_ids: str) -> FakeYouTube:
    """The videos are waiting in the app, and YouTube has them."""
    cloud.captures.update({video_id: "waiting" for video_id in video_ids})
    return FakeYouTube(infos={video_id: invented_info(video_id) for video_id in video_ids})


def test_CAP_06_the_waiting_videos_become_pending_items(data_dir, cloud):
    # Given two videos waiting in the app and one that Joaquin removed
    youtube = share(cloud, ONE, TWO)
    cloud.captures[THREE] = "removed"
    sleeps: list[float] = []
    # When the engine starts
    report = run(data_dir, cloud, youtube, sleeps)
    # Then the waiting ones are ready to be processed, with a wait between them, and the app is told nothing yet
    assert report.added == [ONE, TWO]
    assert [entry["video_id"] for entry in pending.list_items(data_dir)] == [ONE, TWO]
    item = store.read_item(data_dir, ONE)
    assert item["origin"] == "share" and item["added_at"] == NOW.isoformat(timespec="seconds")
    assert contract_errors("item", item, exact=True) == []
    assert len(sleeps) == 1
    assert cloud.captures == {ONE: "waiting", TWO: "waiting", THREE: "removed"}


def test_CAP_06_a_video_that_fails_is_told_to_the_app_and_the_rest_go_on(data_dir, cloud):
    # Given two waiting videos, the first of them private
    youtube = share(cloud, ONE, TWO)
    youtube.infos[ONE] = PRIVATE
    # When the engine starts
    report = run(data_dir, cloud, youtube)
    # Then it is failed here and in the app with the same reason in plain words, and the other one is pending
    [(failed, reason)] = report.failed
    assert failed == ONE and "privado" in reason
    assert cloud.captures == {ONE: "failed", TWO: "waiting"} and cloud.reasons == {ONE: reason}
    assert store.read_item(data_dir, ONE)["reason"] == reason
    assert report.added == [TWO]


@pytest.mark.parametrize("status", [store.PENDING, store.READY])
def test_CAP_06_a_video_already_on_the_pc_is_not_downloaded_again(data_dir, cloud, status):
    # Given a waiting video that was already added from a playlist
    youtube = share(cloud, ONE)
    store.create_item(data_dir, ONE, status=status, origin="playlist", added_at="2026-12-18T15:00:00+00:00", files={})
    before = snapshot(data_dir)
    # When the engine starts
    report = run(data_dir, cloud, youtube)
    # Then YouTube is not asked and the item does not change
    assert youtube.requests == [] and snapshot(data_dir) == before
    assert report.already == [ONE]


def test_CAP_06_a_video_that_had_failed_is_tried_again(data_dir, cloud):
    # Given a video that failed before, sent again from the app
    youtube = share(cloud, ONE)
    store.create_item(data_dir, ONE, status=store.FAILED, origin="playlist", added_at="2026-12-18T15:00:00+00:00",
                      reason="es privado", files={})
    # When the engine starts and now it can be downloaded
    report = run(data_dir, cloud, youtube)
    # Then it is pending
    assert report.added == [ONE]
    assert store.read_item(data_dir, ONE)["status"] == store.PENDING


@pytest.mark.parametrize("trouble", ["app error", "connection lost"])
def test_CAP_06_a_failure_the_app_did_not_hear_is_tried_again_the_next_time(data_dir, cloud, monkeypatch, trouble):
    # Given a private video, and an app that does not take the news of the failure
    youtube = share(cloud, ONE, TWO)
    youtube.infos[ONE] = PRIVATE
    if trouble == "app error":
        cloud.broken.add(ONE)
    else:
        real = access_login.request

        def lost(method, url, **options):
            if method == "PUT":
                raise access_login.Unreachable("la app no responde")
            return real(method, url, **options)

        monkeypatch.setattr(access_login, "request", lost)
    # When the engine starts
    report = run(data_dir, cloud, youtube)
    # Then the rest go on, and it says that the app does not know
    assert report.added == [TWO] and report.not_told == [ONE]
    assert cloud.captures[ONE] == "waiting"
    # And the next time it is told
    cloud.broken.clear()
    monkeypatch.undo()
    run(data_dir, cloud, youtube)
    assert cloud.captures[ONE] == "failed"


def test_CAP_06_a_video_that_the_disk_refuses_stays_waiting(data_dir, cloud, monkeypatch):
    # Given a waiting video and a disk that refuses to save it
    youtube = share(cloud, ONE)

    def refuse(*args, **kwargs):
        raise OSError(28, "No queda espacio")

    monkeypatch.setattr(store, "create_item", refuse)
    # When the engine starts
    report = run(data_dir, cloud, youtube)
    # Then it is not the video's fault: it stays waiting for the next run
    assert report.not_saved == [(ONE, "No queda espacio")]
    assert cloud.captures == {ONE: "waiting"}


def test_CAP_06_an_id_that_is_not_a_videos_is_ignored(data_dir, cloud):
    # Given an app that answers something that is not a video's id
    cloud.captures["../../fuera"] = "waiting"
    # When the engine starts
    report = run(data_dir, cloud, FakeYouTube())
    # Then nothing is written
    assert report.added == [] and not store.items_dir(data_dir).exists()


# --- The command -------------------------------------------------------------------------------------------------------


def command(data_dir: Path, cloud: FakeCloud, youtube: FakeYouTube, monkeypatch) -> int:
    monkeypatch.setattr(access_login, "SystemVault", MemoryVault)
    monkeypatch.setattr(load_shared.webbrowser, "open", cloud.browser)
    return load_shared.main(["--data", str(data_dir), "--url", cloud.url, "--sleep", "0"], youtube=youtube)


def test_CAP_06_the_command_says_what_it_took_and_what_failed(data_dir, cloud, monkeypatch, capsys):
    # Given a video that works and a private one
    youtube = share(cloud, ONE, TWO)
    youtube.infos[TWO] = PRIVATE
    # When the command runs
    code = command(data_dir, cloud, youtube, monkeypatch)
    # Then it names both, with the reason
    out = capsys.readouterr().out
    assert code == 0
    assert ONE in out and f"{TWO}: " in out and "privado" in out


def test_CAP_06_with_nothing_waiting_the_command_says_so(data_dir, cloud, monkeypatch, capsys):
    # Given no shared videos
    # When the command runs
    code = command(data_dir, cloud, FakeYouTube(), monkeypatch)
    # Then it says it in one line
    assert code == 0 and "ningún video" in capsys.readouterr().out


@pytest.mark.parametrize("trouble", ["no connection", "no login"])
def test_CAP_06_without_the_app_the_command_says_that_it_goes_on_with_what_is_on_the_pc(data_dir, cloud, monkeypatch, capsys, trouble):
    # Given an app that is not there, or nobody logging in
    if trouble == "no connection":
        cloud.close()
    else:
        cloud.login_answer = "deny"
    # When the command runs
    code = command(data_dir, cloud, FakeYouTube(), monkeypatch)
    # Then it says why in a plain message, and that what is on the PC can be processed
    out = capsys.readouterr().out
    assert code == 1 and "ya está en la PC" in out and "Traceback" not in out


def test_CAP_06_procesar_starts_by_taking_the_shared_videos():
    # Given the /procesar command
    text = (Path(__file__).resolve().parents[2] / ".claude" / "commands" / "procesar.md").read_text(encoding="utf-8")
    # When its steps are read
    # Then the shared videos are taken before listing what to process
    assert 0 < text.index("uv run engine/load_shared.py") < text.index("uv run engine/pending.py")
