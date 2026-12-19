"""Shared fixtures. Every fixture is invented for the tests: no real video, transcript or metadata (ENG-08)."""

from __future__ import annotations

import json
import socket
from pathlib import Path

import pytest

# An invented transcript in the prototype's format: a header, then `[mm:ss]` marks every ~30 s.
INVENTED_TRANSCRIPT = """\
# Una charla inventada para los tests

- Canal: Canal de prueba
- URL: https://www.youtube.com/watch?v={video_id}
- Publicado: 20261120
- Duración: 01:30
- Subtítulos: manual (es), idioma original: es

---

## [00:00] Introducción

[00:00] Hola, esta es una charla que no existe.

[00:31] Sirve solo para probar el importador.

[01:02] Fin de la charla inventada.
"""


def invented_metadata(video_id: str, **overrides) -> dict:
    """Metadata with the prototype's shape (fetch_transcript.py), all values invented."""
    meta = {
        "id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "title": "Una charla inventada para los tests",
        "channel": "Canal de prueba",
        "channel_url": "https://www.youtube.com/@canal-de-prueba",
        "upload_date": "20261120",
        "duration": 90,
        "chapters": [{"start_time": 0.0, "title": "Introducción", "end_time": 90.0}],
        "description": "Descripción inventada.",
        "captions": {"kind": "manual", "key": "es", "original_language": "es", "warning": None},
        "fetched_at": "2026-12-01T14:31:56+00:00",
        "yt_dlp_version": "2026.11.01",
    }
    meta.update(overrides)
    return meta


class Prototype:
    """Builds an invented folder with the prototype's layout: `<root>/data/<video_id>/`."""

    def __init__(self, root: Path):
        self.root = root
        self.data = root / "data"
        self.data.mkdir(parents=True)

    def add_video(self, video_id: str, *, metadata: dict | str | None = None, transcript: str | None = None,
                  folder: str | None = None, extra_files: dict[str, str] | None = None) -> Path:
        """Adds one video folder. `metadata` / `transcript` default to valid invented ones; pass "" to omit."""
        folder_path = self.data / (folder or video_id)
        folder_path.mkdir()
        if metadata != "":
            meta = invented_metadata(video_id) if metadata is None else metadata
            text = meta if isinstance(meta, str) else json.dumps(meta, ensure_ascii=False, indent=2)
            (folder_path / "metadata.json").write_text(text, encoding="utf-8")
        if transcript != "":
            body = INVENTED_TRANSCRIPT.format(video_id=video_id) if transcript is None else transcript
            (folder_path / "transcript.md").write_text(body, encoding="utf-8")
        for name, text in (extra_files or {}).items():
            (folder_path / name).write_text(text, encoding="utf-8")
        return folder_path


@pytest.fixture
def prototype(tmp_path: Path) -> Prototype:
    return Prototype(tmp_path / "ingest-ai")


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    """The engine's local data folder for one test (the real one is the git-ignored `data/`)."""
    return tmp_path / "data"


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fails the test if anything tries to open a connection or resolve a host name (e.g. ask YouTube)."""

    def refuse(*args, **kwargs):
        raise AssertionError("the test tried to use the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


def snapshot(folder: Path) -> dict[str, bytes]:
    """Every file under `folder` with its bytes, to check that something did not change."""
    if not folder.exists():
        return {}
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


# --- A fake YouTube for the engine's download steps (no network) ------------------------------------------------------

def invented_json3(lines: list[tuple[float, str]]) -> str:
    """Captions in YouTube's json3 shape: one event per (second, text)."""
    events = [{"tStartMs": int(t * 1000), "segs": [{"utf8": text}]} for t, text in lines]
    return json.dumps({"events": events})


def caption_url(video_id: str, key: str) -> str:
    return f"https://captions.invalid/{video_id}/{key}"


def invented_info(video_id: str, *, original: str = "en", dubbed: tuple[str, ...] = (),
                  manual: tuple[str, ...] = (), auto_orig: bool = True, translations: tuple[str, ...] = (),
                  info_language: str | None = None, mark_original_audio: bool = True, **overrides) -> dict:
    """What yt-dlp's extract_info returns for a video, reduced to what the engine reads. All invented.

    `original`: language of the original audio; `dubbed`: languages of dubbed audio tracks; `manual`: languages of
    subtitles uploaded by the creator; `auto_orig`: YouTube's automatic captions of the original audio
    (`<lang>-orig`); `translations`: automatic translations offered by YouTube.
    """
    audio = [{"acodec": "opus", "language": original, "language_preference": 10 if mark_original_audio else -1}]
    audio += [{"acodec": "opus", "language": lang, "language_preference": -1} for lang in dubbed]

    def track(key: str) -> list[dict]:
        return [{"ext": "srv1", "url": caption_url(video_id, key) + ".srv1"},
                {"ext": "json3", "url": caption_url(video_id, key)}]

    automatic = {f"{original}-orig": track(f"{original}-orig")} if auto_orig else {}
    automatic.update({lang: track(lang) for lang in translations})
    info = {
        "id": video_id,
        "webpage_url": f"https://www.youtube.com/watch?v={video_id}",
        "title": f"Video inventado {video_id}",
        "channel": "Canal de prueba",
        "channel_url": "https://www.youtube.com/@canal-de-prueba",
        "upload_date": "20261120",
        "duration": 95,
        "chapters": [],
        "description": "Descripción inventada.",
        "language": info_language or (dubbed[0] if dubbed else original),
        "formats": [{"acodec": "none", "vcodec": "avc1"}, *audio],
        "subtitles": {lang: track(lang) for lang in manual},
        "automatic_captions": automatic,
    }
    info.update(overrides)
    return info


INVENTED_CAPTION_LINES = [(0.0, "Hola, esto es inventado."), (12.5, "Sigue la charla."),
                          (31.0, "Segundo párrafo."), (64.2, "Tercer párrafo y fin.")]


class FakeYouTube:
    """Plays YouTube for the engine: a playlist, the info of each video and its caption files.

    A video whose info is an exception raises it, as yt-dlp does for a private, deleted or blocked video.
    Records every request, so tests can check what was (and was not) asked.
    """

    version = "2026.12.01-fake"

    def __init__(self, title: str = "Playlist inventada", video_ids: list[str] | None = None,
                 infos: dict[str, dict | Exception] | None = None, listing_error: Exception | None = None):
        self.title = title
        self.video_ids = list(video_ids or [])
        self.infos = {v: invented_info(v) for v in self.video_ids}
        self.infos.update(infos or {})
        self.listing_error = listing_error
        self.requests: list[str] = []

    def list_playlist(self, url: str) -> tuple[str, list[str]]:
        self.requests.append(f"playlist {url}")
        if self.listing_error:
            raise self.listing_error
        return self.title, list(self.video_ids)

    def video_info(self, video_id: str) -> dict:
        self.requests.append(f"video {video_id}")
        info = self.infos[video_id]
        if isinstance(info, Exception):
            raise info
        return info

    def fetch_text(self, url: str) -> str:
        self.requests.append(f"captions {url}")
        return invented_json3(INVENTED_CAPTION_LINES)

    def videos_asked(self) -> list[str]:
        return [r.split(" ", 1)[1] for r in self.requests if r.startswith("video ")]

    def captions_asked(self) -> list[str]:
        return [r.split(" ", 1)[1] for r in self.requests if r.startswith("captions ")]


# --- Invented results: a news card and a talk sheet, as a subagent writes them (ENG-04) -----------------------------


def invented_news_result(**overrides) -> dict:
    """A news card for a 90-second invented video (invented_metadata): every timestamp within it."""
    result = {
        "kind": "news",
        "prompt": "news-v2",
        "written_at": "2026-12-18T16:00:00+00:00",
        "summary": "Una noticia inventada para los tests. No pasó nada real.",
        "facts": [{"t": 0, "text": "Un hecho inventado con un número: 42."},
                  {"t": 61, "text": "Otro hecho inventado."}],
    }
    result.update(overrides)
    return result


def invented_talk_result(**overrides) -> dict:
    """A talk sheet for a 90-second invented video (invented_metadata): every timestamp within it."""
    result = {
        "kind": "talk",
        "prompt": "talk-v2",
        "written_at": "2026-12-18T16:00:00+00:00",
        "talk_type": "essay",
        "speakers": ["Oradora Inventada"],
        "thesis": "Una tesis inventada en dos oraciones. Sirve solo para los tests.",
        "sections": [
            {"t": 0, "title": "Introducción", "short": "Un párrafo corto.", "long": "Un párrafo más largo, con más."},
            {"t": 31, "title": "Desarrollo", "short": "Otro párrafo.", "long": "Otro párrafo, más largo."},
        ],
        "quality": {
            "content": "Casi todo es contenido; el gancho dura unos segundos.",
            "ads": [{"t": 50, "text": "Un sponsor inventado."}],
            "needs_image": [],
            "title_vs_content": "El título promete lo que la charla da.",
            "transcript_problems": [],
        },
    }
    result.update(overrides)
    return result
