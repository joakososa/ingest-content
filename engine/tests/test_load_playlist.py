"""ENG-01 (the engine adds the next N videos of a playlist not added yet, from the last toward the first, and continues
where it left off), ENG-02 (original language), ENG-06 (a video that cannot be downloaded fails with a reason and
the run goes on) and ENG-09 (imported videos count as already added), against a fake YouTube.

Tests are Given-When-Then. Fixtures are invented (conftest.py): no network.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from engine import store
from engine.load_playlist import load_playlist, main
from engine.tests.conftest import FakeYouTube, caption_url, invented_info, snapshot
from engine.youtube import YouTubeError

URL = "https://www.youtube.com/playlist?list=PL_inventada"
NOW = datetime(2026, 12, 18, 15, 0, 0, tzinfo=timezone.utc)
# Seven invented video ids, in the playlist's order (the first is the oldest one added to the playlist).
IDS = [f"vid{n:08d}" for n in range(1, 8)]


def run(youtube: FakeYouTube, data_dir, n: int, sleeps: list | None = None):
    return load_playlist(URL, n, data_dir, youtube, sleep=(sleeps.append if sleeps is not None else lambda s: None),
                         now=lambda: NOW)


def added(data_dir) -> list[str]:
    folder = store.items_dir(data_dir)
    return sorted(p.name for p in folder.iterdir() if not p.name.startswith(".")) if folder.exists() else []


# --- ENG-01: which videos ------------------------------------------------------------------------------------------


def test_ENG_01_adds_the_next_N_videos_from_the_last_of_the_playlist_toward_the_first(data_dir, no_network):
    # Given a playlist of seven videos and an empty inbox
    youtube = FakeYouTube(video_ids=IDS)

    # When three are loaded
    report = run(youtube, data_dir, 3)

    # Then the last three of the playlist are added, last first, and no other video is asked for
    assert report.added == [IDS[6], IDS[5], IDS[4]]
    assert youtube.videos_asked() == [IDS[6], IDS[5], IDS[4]]
    assert added(data_dir) == sorted(IDS[4:])
    assert report.remaining == 4


def test_ENG_01_running_it_again_continues_where_it_left_off(data_dir):
    # Given a playlist whose last three videos were already loaded
    youtube = FakeYouTube(video_ids=IDS)
    run(youtube, data_dir, 3)
    youtube.requests.clear()

    # When three more are loaded
    report = run(youtube, data_dir, 3)

    # Then the next three toward the first are added, and the ones already added are not asked for again
    assert report.added == [IDS[3], IDS[2], IDS[1]]
    assert youtube.videos_asked() == [IDS[3], IDS[2], IDS[1]]
    assert report.remaining == 1


def test_ENG_01_when_fewer_than_N_are_left_it_adds_those_and_says_none_remain(data_dir, capsys):
    # Given a playlist with only two videos not added yet
    youtube = FakeYouTube(video_ids=IDS)
    run(youtube, data_dir, 5)

    # When five more are loaded, and then once more
    report = run(youtube, data_dir, 5)
    again = run(youtube, data_dir, 5)

    # Then the two are added, and the next run adds nothing and says no video is left
    assert report.added == [IDS[1], IDS[0]]
    assert report.remaining == 0
    assert again.added == [] and again.failed == []
    assert again.remaining == 0


def test_ENG_01_new_videos_at_the_end_of_the_playlist_are_added_first(data_dir):
    # Given a playlist whose last three videos were loaded, and then two new videos added at its end
    youtube = FakeYouTube(video_ids=IDS[:5])
    run(youtube, data_dir, 3)
    new = ["new00000001", "new00000002"]
    youtube.video_ids += new
    youtube.infos.update({v: invented_info(v) for v in new})

    # When three are loaded
    report = run(youtube, data_dir, 3)

    # Then the new ones are added first (from the last), then the next one not added yet
    assert report.added == [new[1], new[0], IDS[1]]


def test_ENG_09_videos_imported_from_the_prototype_count_as_already_added(data_dir):
    # Given the last two videos of the playlist already in the inbox (imported from the prototype)
    for video_id in IDS[5:]:
        store.create_item(data_dir, video_id, status=store.PENDING, origin="prototype",
                          added_at="2026-12-01T14:31:56+00:00", files={})
    before = snapshot(data_dir)
    youtube = FakeYouTube(video_ids=IDS)

    # When two are loaded
    report = run(youtube, data_dir, 2)

    # Then the imported ones are skipped without asking YouTube, and left as they were
    assert report.added == [IDS[4], IDS[3]]
    assert IDS[5] not in youtube.videos_asked() and IDS[6] not in youtube.videos_asked()
    assert {k: v for k, v in snapshot(data_dir).items() if k.split("/")[1] in IDS[5:]} == before


# --- What an added item holds --------------------------------------------------------------------------------------


def test_ENG_01_an_added_video_is_a_pending_item_with_the_metadata_and_transcript_from_youtube(data_dir):
    # Given a playlist with one video
    youtube = FakeYouTube(video_ids=[IDS[0]])

    # When it is loaded
    run(youtube, data_dir, 1)

    # Then it is a pending item from the playlist, added now
    item = store.read_item(data_dir, IDS[0])
    assert item == {"video_id": IDS[0], "status": "pending", "added_at": "2026-12-18T15:00:00+00:00",
                    "origin": "playlist", "reason": None, "processed_at": None, "rejected_reason": None}
    # with the video's data from YouTube (never from a model) and when it was downloaded
    folder = store.item_dir(data_dir, IDS[0])
    meta = json.loads((folder / store.METADATA_FILE).read_text(encoding="utf-8"))
    assert meta["id"] == IDS[0]
    assert meta["title"] == f"Video inventado {IDS[0]}"
    assert meta["url"] == f"https://www.youtube.com/watch?v={IDS[0]}"
    assert (meta["channel"], meta["upload_date"], meta["duration"]) == ("Canal de prueba", "20261120", 95)
    assert meta["fetched_at"] == "2026-12-18T15:00:00+00:00"
    assert meta["yt_dlp_version"] == FakeYouTube.version
    assert store.check_metadata(meta, IDS[0]) is None
    # and its transcript, with timestamps
    transcript = (folder / store.TRANSCRIPT_FILE).read_text(encoding="utf-8")
    assert "[00:00] Hola, esto es inventado. Sigue la charla." in transcript
    assert "[00:31] Segundo párrafo." in transcript
    assert store.check_transcript(transcript) is None


def test_ENG_02_the_transcript_comes_from_the_captions_of_the_original_audio(data_dir):
    # Given an English video dubbed into Spanish, offering original captions and a Spanish translation
    youtube = FakeYouTube(video_ids=[IDS[0]], infos={
        IDS[0]: invented_info(IDS[0], original="en", dubbed=("es",), translations=("es",), info_language="es")})

    # When it is loaded
    run(youtube, data_dir, 1)

    # Then only the original captions were downloaded, and the metadata says which and why
    assert youtube.captions_asked() == [caption_url(IDS[0], "en-orig")]
    meta = json.loads((store.item_dir(data_dir, IDS[0]) / store.METADATA_FILE).read_text(encoding="utf-8"))
    assert meta["captions"]["key"] == "en-orig"
    assert meta["captions"]["original_language"] == "en"


# --- ENG-06: videos that cannot be downloaded -----------------------------------------------------------------------


def test_ENG_06_a_video_without_captions_in_its_language_fails_with_the_reason_and_the_run_goes_on(data_dir):
    # Given a playlist whose last video only has an automatic translation, and two good videos before it
    youtube = FakeYouTube(video_ids=IDS[:3], infos={
        IDS[2]: invented_info(IDS[2], original="en", auto_orig=False, translations=("es",))})

    # When three are loaded
    report = run(youtube, data_dir, 3)

    # Then that video is failed with a reason in plain words, keeps its metadata, and the other two are added
    assert report.added == [IDS[1], IDS[0]]
    assert [v for v, _ in report.failed] == [IDS[2]]
    item = store.read_item(data_dir, IDS[2])
    assert item["status"] == "failed"
    assert "subtítulos" in item["reason"] and "en" in item["reason"]
    files = sorted(p.name for p in store.item_dir(data_dir, IDS[2]).iterdir())
    assert files == [store.ITEM_FILE, store.METADATA_FILE]
    assert youtube.captions_asked() == [caption_url(IDS[1], "en-orig"), caption_url(IDS[0], "en-orig")]


YOUTUBE_ERRORS = {
    "private": ("ERROR: [youtube] {id}: Private video. Sign in if you've been granted access to this video",
                "privado"),
    "deleted": ("ERROR: [youtube] {id}: Video unavailable. This video has been removed by the uploader",
                "no está disponible"),
    "unavailable": ("ERROR: [youtube] {id}: Video unavailable", "no está disponible"),
    "blocked (bot check)": ("ERROR: [youtube] {id}: Sign in to confirm you’re not a bot. Use --cookies",
                            "bloqueó"),
    "blocked (429)": ("ERROR: Unable to download webpage: HTTP Error 429: Too Many Requests", "bloqueó"),
    "members only": ("ERROR: [youtube] {id}: Join this channel to get access to members-only content",
                     "miembros"),
    "age restricted": ("ERROR: [youtube] {id}: Sign in to confirm your age. This video may be inappropriate",
                       "edad"),
}


@pytest.mark.parametrize("message,expected", YOUTUBE_ERRORS.values(), ids=YOUTUBE_ERRORS.keys())
def test_ENG_06_a_video_youtube_refuses_fails_with_the_reason_in_plain_words(data_dir, message, expected):
    # Given a playlist whose last video YouTube refuses, and a good video before it
    youtube = FakeYouTube(video_ids=IDS[:2], infos={IDS[1]: YouTubeError(message.format(id=IDS[1]))})

    # When two are loaded
    report = run(youtube, data_dir, 2)

    # Then that video is failed with the reason in Spanish, holding only its record, and the other one is added
    item = store.read_item(data_dir, IDS[1])
    assert item["status"] == "failed"
    assert expected in item["reason"]
    assert report.failed == [(IDS[1], item["reason"])]
    assert sorted(p.name for p in store.item_dir(data_dir, IDS[1]).iterdir()) == [store.ITEM_FILE]
    assert report.added == [IDS[0]]


def test_ENG_06_an_unknown_error_still_fails_the_video_with_what_youtube_said(data_dir):
    # Given a video that fails with an error the engine does not know
    youtube = FakeYouTube(video_ids=[IDS[0]], infos={IDS[0]: YouTubeError("ERROR: something new\nmore detail")})

    # When it is loaded
    run(youtube, data_dir, 1)

    # Then it is failed, with the first line of the error in the reason
    reason = store.read_item(data_dir, IDS[0])["reason"]
    assert "something new" in reason and "more detail" not in reason


def test_ENG_06_a_video_with_incomplete_data_from_youtube_fails_and_keeps_no_metadata(data_dir):
    # Given a video for which YouTube gives no duration (e.g. a live stream)
    youtube = FakeYouTube(video_ids=[IDS[0]], infos={IDS[0]: invented_info(IDS[0], duration=None)})

    # When it is loaded
    run(youtube, data_dir, 1)

    # Then it is failed with the reason, and its incomplete metadata is not kept
    item = store.read_item(data_dir, IDS[0])
    assert item["status"] == "failed" and "duración" in item["reason"]
    assert sorted(p.name for p in store.item_dir(data_dir, IDS[0]).iterdir()) == [store.ITEM_FILE]


def test_ENG_06_a_failed_video_counts_as_added_and_is_not_asked_for_again(data_dir):
    # Given a playlist whose last video failed in a previous run
    youtube = FakeYouTube(video_ids=IDS[:3], infos={IDS[2]: YouTubeError("ERROR: Private video")})
    run(youtube, data_dir, 1)
    youtube.requests.clear()

    # When one more is loaded
    report = run(youtube, data_dir, 1)

    # Then the next video is added and the failed one is not asked for again
    assert report.added == [IDS[1]]
    assert youtube.videos_asked() == [IDS[1]]
    assert store.read_item(data_dir, IDS[2])["status"] == "failed"


# --- Waiting, listing errors and the command ------------------------------------------------------------------------


def test_ENG_06_a_video_that_cannot_be_saved_is_reported_and_the_run_goes_on(data_dir, monkeypatch, capsys):
    # Given a playlist of three videos, and a disk that refuses to save the middle one (e.g. a folder held on Windows)
    youtube = FakeYouTube(title="Mi playlist inventada", video_ids=IDS[:3])
    create_item = store.create_item

    def refuse_one(folder, video_id, **kwargs):
        if video_id == IDS[1]:
            raise PermissionError(5, "Acceso denegado", "data/items/.new-x")
        create_item(folder, video_id, **kwargs)

    monkeypatch.setattr(store, "create_item", refuse_one)

    # When the three are loaded with the command
    code = main([URL, "3", "--data", str(data_dir), "--sleep", "0"], youtube=youtube)

    # Then the other two are added, the middle one is reported as failed with the reason in Spanish,
    # and it is left out of the inbox so the next run tries it again
    out = capsys.readouterr().out
    assert code == 0
    assert store.has_item(data_dir, IDS[2]) and store.has_item(data_dir, IDS[0])
    assert not store.has_item(data_dir, IDS[1])
    assert "2 agregados" in out and "1 fallido" in out
    assert f"{IDS[1]}: no se pudo guardar en la carpeta del inbox" in out
    assert "queda 1 sin agregar" in out

    # And the next run adds it
    monkeypatch.setattr(store, "create_item", create_item)
    report = run(FakeYouTube(title="Mi playlist inventada", video_ids=IDS[:3]), data_dir, 1)
    assert report.added == [IDS[1]]


def test_ADR_0016_it_waits_a_few_seconds_between_videos(data_dir):
    # Given a playlist of three videos
    youtube = FakeYouTube(video_ids=IDS[:3])
    sleeps: list[float] = []

    # When three are loaded with a five-second wait
    load_playlist(URL, 3, data_dir, youtube, sleep=sleeps.append, wait_seconds=5, now=lambda: NOW)

    # Then it waits five seconds between videos, not before the first one
    assert sleeps == [5, 5]


def test_ENG_06_a_playlist_that_cannot_be_listed_adds_nothing(data_dir, capsys):
    # Given a playlist YouTube refuses to list
    youtube = FakeYouTube(listing_error=YouTubeError("ERROR: [youtube:tab] PL_inventada: The playlist does not exist"))

    # When the command is run
    code = main([URL, "3", "--data", str(data_dir)], youtube=youtube)

    # Then it fails with a message in plain words, and the inbox is untouched
    assert code != 0
    assert "playlist" in capsys.readouterr().err.lower()
    assert added(data_dir) == []


@pytest.mark.parametrize("n", ["0", "-2", "tres"])
def test_ENG_01_the_number_of_videos_must_be_a_positive_whole_number(data_dir, n):
    # Given a playlist
    youtube = FakeYouTube(video_ids=IDS)

    # When the command is run with N that is not a positive whole number
    # Then it refuses it before asking YouTube anything
    with pytest.raises(SystemExit) as exit_info:
        main([URL, n, "--data", str(data_dir)], youtube=youtube)
    assert exit_info.value.code != 0
    assert youtube.requests == []


def test_ENG_06_the_command_reports_how_many_were_added_and_failed_and_why(data_dir, capsys):
    # Given a playlist of four videos, the last one private
    youtube = FakeYouTube(title="Mi playlist inventada", video_ids=IDS[:4],
                          infos={IDS[3]: YouTubeError("ERROR: [youtube] x: Private video")})

    # When three are loaded with the command
    code = main([URL, "3", "--data", str(data_dir), "--sleep", "0"], youtube=youtube)

    # Then it says, in Spanish, how many were added, how many failed and why, and how many are left
    out = capsys.readouterr().out
    assert code == 0
    assert "Mi playlist inventada" in out
    assert "2 agregados" in out
    assert "1 fallido" in out
    assert f"{IDS[3]}: el video es privado" in out
    assert "queda 1 sin agregar" in out
