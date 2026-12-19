"""Local viewer of the MVP (docs/specs/viewer.md, ADR-0017): the page where Joaquin reads the news cards and talk
sheets, marks them as seen and sees what is pending or failed.

Usage, from the repo root:
    uv run viewer/serve.py [--port 8765]

then open http://127.0.0.1:8765 in the browser. It listens only on 127.0.0.1 and uses only Python's standard
library (plus `engine/store.py` to read the item store).

It reads the item store in `data/items/` (written by the engine) and keeps the seen state in `data/seen.json`, its own
file, so processing an item again keeps it (VIEW-05, ENG-07). Both are described in the store's contract,
`docs/contracts/local-store.odcs.yaml`.

API (same origin as the page; JSON; answers are never cached):
    GET /api/items                 every item, last added first: status, reasons, the video's data, result, seen
    PUT /api/items/<video_id>/seen  body {"seen": true|false}: marks or unmarks the item as seen
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __package__ in (None, ""):  # run as a script: make `engine` and `viewer` importable from the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import store

HOST = "127.0.0.1"
DEFAULT_PORT = 8765
SEEN_FILE = "seen.json"
STATIC_DIR = Path(__file__).resolve().parent / "static"
_STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
           "/app.js": ("app.js", "text/javascript; charset=utf-8"),
           "/style.css": ("style.css", "text/css; charset=utf-8")}
# Names the page may be opened with. Any other Host is refused, so a page of another site that gets its name
# resolved to 127.0.0.1 (DNS rebinding) cannot read or change the inbox.
_LOCAL_NAMES = {"127.0.0.1", "localhost"}


class SeenFileError(Exception):
    """The seen file exists but cannot be read; it is left as it is, so no state is lost."""


# --- The seen state: data/seen.json ------------------------------------------------------------------------------------


def read_seen(data_dir: Path) -> dict[str, dict]:
    """The items marked as seen: {video_id: {"video_id", "seen_at"}}. No file → nothing seen."""
    path = Path(data_dir) / SEEN_FILE
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise SeenFileError(f"no se pudo leer {SEEN_FILE}: {error}") from error
    if not isinstance(rows, list) or not all(isinstance(r, dict) and store.is_video_id(r.get("video_id"))
                                             and isinstance(r.get("seen_at"), str) for r in rows):
        raise SeenFileError(f"{SEEN_FILE} no tiene el formato esperado (una lista de filas video_id, seen_at)")
    return {r["video_id"]: r for r in rows}


def write_seen(data_dir: Path, video_id: str, seen: bool, *, now: str) -> None:
    """Marks the item as seen (adds its row) or unmarks it (removes its row). Marking it again keeps the first date."""
    rows = read_seen(data_dir)
    if seen:
        rows.setdefault(video_id, {"video_id": video_id, "seen_at": now})
    else:
        rows.pop(video_id, None)
    store.write_json(Path(data_dir) / SEEN_FILE, sorted(rows.values(), key=lambda r: r["video_id"]))


# --- The items --------------------------------------------------------------------------------------------------------


def _read_json(path: Path) -> object | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def _moment(value: str) -> datetime:
    moment = datetime.fromisoformat(value)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def list_items(data_dir: Path) -> list[dict]:
    """Every item of the store with what the page needs, last added first (VIEW-01)."""
    seen = read_seen(data_dir)
    folder = store.items_dir(data_dir)
    if not folder.is_dir():
        return []
    items = []
    for path in folder.iterdir():
        if path.name.startswith(".") or not path.is_dir() or not store.is_video_id(path.name):
            continue  # work in progress of the engine, or not an item (contract: names starting with "." are skipped)
        try:
            items.append(_item_view(data_dir, path.name, seen))
        except (OSError, ValueError, KeyError) as error:
            print(f"viewer: se saltea {path.name}: {error}", file=sys.stderr)
    items.sort(key=lambda i: _moment(i["added_at"]), reverse=True)
    return items


def _item_view(data_dir: Path, video_id: str, seen: dict[str, dict]) -> dict:
    record = store.read_item(data_dir, video_id)
    folder = store.item_dir(data_dir, video_id)
    meta = _read_json(folder / store.METADATA_FILE)
    result = _read_json(folder / store.RESULT_FILE) if record["status"] == store.READY else None
    return {
        "video_id": video_id,
        "status": record["status"],
        "added_at": record["added_at"],
        "processed_at": record["processed_at"],
        "reason": record["reason"],
        "rejected_reason": record["rejected_reason"],
        "seen": video_id in seen,
        "video": None if not isinstance(meta, dict) else
        {k: meta.get(k) for k in ("title", "channel", "upload_date", "duration")},
        "result": result,
    }


# --- HTTP -------------------------------------------------------------------------------------------------------------


class Handler(BaseHTTPRequestHandler):
    server: ViewerServer
    server_version = "ingest-viewer"
    sys_version = ""

    def log_message(self, format: str, *args) -> None:  # quiet: one line per request is noise on Joaquin's PC
        pass

    def _host_is_local(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        return host in _LOCAL_NAMES

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: object) -> None:
        self._send(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})

    def do_GET(self) -> None:
        if not self._host_is_local():
            return self._error(HTTPStatus.FORBIDDEN, "solo se abre como 127.0.0.1 o localhost")
        path = self.path.split("?", 1)[0]
        if path == "/api/items":
            try:
                return self._json(HTTPStatus.OK, {"items": list_items(self.server.data_dir)})
            except SeenFileError as error:
                return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, str(error))
        if path in _STATIC:
            name, content_type = _STATIC[path]
            return self._send(HTTPStatus.OK, (STATIC_DIR / name).read_bytes(), content_type)
        return self._error(HTTPStatus.NOT_FOUND, "no existe")

    def do_PUT(self) -> None:
        if not self._host_is_local():
            return self._error(HTTPStatus.FORBIDDEN, "solo se abre como 127.0.0.1 o localhost")
        parts = self.path.split("?", 1)[0].split("/")
        if len(parts) != 5 or parts[:3] != ["", "api", "items"] or parts[4] != "seen":
            return self._error(HTTPStatus.NOT_FOUND, "no existe")
        video_id = parts[3]
        if not store.is_video_id(video_id) or not store.has_item(self.server.data_dir, video_id):
            return self._error(HTTPStatus.NOT_FOUND, f"el video {video_id} no está en el inbox")
        # Only JSON: a browser sends it from another site only after asking (CORS), and this server never says yes.
        if self.headers.get_content_type() != "application/json":
            return self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "el cuerpo tiene que ser JSON")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
        except ValueError:
            body = None
        if not isinstance(body, dict) or set(body) != {"seen"} or not isinstance(body["seen"], bool):
            return self._error(HTTPStatus.BAD_REQUEST, 'el cuerpo tiene que ser {"seen": true} o {"seen": false}')
        try:
            with self.server.lock:
                write_seen(self.server.data_dir, video_id, body["seen"],
                           now=datetime.now(UTC).isoformat(timespec="seconds"))
        except SeenFileError as error:
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, str(error))
        return self._json(HTTPStatus.OK, {"video_id": video_id, "seen": body["seen"]})


class ViewerServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, data_dir: Path, host: str, port: int):
        self.data_dir = Path(data_dir)
        self.lock = threading.Lock()  # one change of the seen file at a time
        super().__init__((host, port), Handler)


def make_server(data_dir: Path, *, port: int = DEFAULT_PORT, host: str = HOST) -> ViewerServer:
    return ViewerServer(data_dir, host, port)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"puerto (por defecto {DEFAULT_PORT})")
    parser.add_argument("--data", type=Path, default=store.DEFAULT_DATA_DIR, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    server = make_server(args.data, port=args.port)
    print(f"Visor en http://{HOST}:{server.server_address[1]}  (Ctrl+C para cerrarlo)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
