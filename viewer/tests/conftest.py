"""Fixtures of the viewer's tests. Every item is invented (engine/tests/conftest.py): no real video or result (ENG-08)."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from engine import results, store
from engine.tests.conftest import INVENTED_TRANSCRIPT, invented_metadata
from viewer import serve


def add_item(data_dir: Path, video_id: str, *, added_at: str, result: dict | None = None,
             status: str = store.PENDING, reason: str | None = None, title: str | None = None) -> None:
    """Adds an invented item: pending, failed (with `reason`) or, with `result`, ready."""
    files: dict[str, str | Path] = {}
    if status != store.FAILED:
        meta = invented_metadata(video_id, **({"title": title} if title else {}))
        files = {store.METADATA_FILE: json.dumps(meta, ensure_ascii=False),
                 store.TRANSCRIPT_FILE: INVENTED_TRANSCRIPT.format(video_id=video_id)}
    store.create_item(data_dir, video_id, status=status, origin="playlist", added_at=added_at, reason=reason,
                      files=files)
    if result is not None:
        assert results.save_result(data_dir, video_id, result, now=lambda: added_at).accepted


@dataclass
class Response:
    status: int
    body: object


@dataclass
class Viewer:
    """The viewer's server, started on a free port of 127.0.0.1 for one test."""

    data_dir: Path
    port: int

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def request(self, method: str, path: str, body: object = None, *, headers: dict[str, str] | None = None,
                raw: bytes | None = None) -> Response:
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        all_headers = {"Content-Type": "application/json"} if data is not None else {}
        all_headers.update(headers or {})
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=all_headers)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return Response(resp.status, _decode(resp.read(), resp.headers.get_content_type()))
        except urllib.error.HTTPError as error:
            return Response(error.code, _decode(error.read(), error.headers.get_content_type()))

    def items(self) -> list[dict]:
        response = self.request("GET", "/api/items")
        assert response.status == 200, response.body
        return response.body["items"]

    def item(self, video_id: str) -> dict:
        return next(i for i in self.items() if i["video_id"] == video_id)

    def mark(self, video_id: str, seen: bool) -> Response:
        return self.request("PUT", f"/api/items/{video_id}/seen", {"seen": seen})


def _decode(raw: bytes, content_type: str) -> object:
    return json.loads(raw) if content_type == "application/json" else raw.decode("utf-8")


def start_viewer(data_dir: Path) -> tuple[Viewer, callable]:
    server = serve.make_server(data_dir, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def stop() -> None:
        server.shutdown()
        server.server_close()

    return Viewer(data_dir, server.server_address[1]), stop


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def viewer(data_dir: Path) -> Iterator[Viewer]:
    running, stop = start_viewer(data_dir)
    yield running
    stop()
