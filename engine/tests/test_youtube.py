"""The yt-dlp client (engine/youtube.py) without network: it turns yt-dlp's errors into YouTubeError, so a refused
video fails with its reason (ENG-06) instead of stopping the run. Given-When-Then.
"""

from __future__ import annotations

import pytest
import yt_dlp

from engine.youtube import YouTubeError, YtDlpYouTube


def test_ENG_06_a_yt_dlp_error_reading_a_video_becomes_a_youtube_error(monkeypatch, no_network):
    # Given yt-dlp refusing a private video
    client = YtDlpYouTube()

    def refuse(*args, **kwargs):
        raise yt_dlp.utils.DownloadError("ERROR: [youtube] abcDEF12345: Private video")

    monkeypatch.setattr(client._reader, "extract_info", refuse)

    # When the video's info is read
    # Then the engine gets a YouTubeError with yt-dlp's message
    with pytest.raises(YouTubeError, match="Private video"):
        client.video_info("abcDEF12345")


def test_ENG_01_a_link_that_is_not_a_playlist_is_refused(monkeypatch, no_network):
    # Given a link to a single video
    client = YtDlpYouTube()
    monkeypatch.setattr(client._lister, "extract_info", lambda *a, **k: {"_type": "video", "id": "abcDEF12345"})

    # When it is listed as a playlist
    # Then it is refused
    with pytest.raises(YouTubeError, match="playlist"):
        client.list_playlist("https://www.youtube.com/watch?v=abcDEF12345")


def test_ENG_01_a_playlist_lists_its_videos_in_order_without_repeats(monkeypatch, no_network):
    # Given a playlist with a repeated video and an entry YouTube hides (None)
    client = YtDlpYouTube()
    entries = [{"id": "aaaaaaaaaaa"}, None, {"id": "bbbbbbbbbbb"}, {"id": "aaaaaaaaaaa"}]
    monkeypatch.setattr(client._lister, "extract_info",
                        lambda *a, **k: {"_type": "playlist", "title": "Inventada", "entries": entries})

    # When it is listed
    title, ids = client.list_playlist("https://www.youtube.com/playlist?list=PL_inventada")

    # Then its videos come in the playlist's order, once each
    assert (title, ids) == ("Inventada", ["aaaaaaaaaaa", "bbbbbbbbbbb"])
