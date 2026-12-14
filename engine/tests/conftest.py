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
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}
