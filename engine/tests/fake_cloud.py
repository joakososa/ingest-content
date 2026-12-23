"""A fake cloud app behind a fake Cloudflare Access, on 127.0.0.1, for the tests of the scripts that talk to the app
(SYNC-01, CAP-06, ADR-0020). It plays what the script talks to: Access's OAuth (discovery, client registration, browser login with
PKCE, tokens and their renewal) and the `/api/sync` operations. It is strict: a request that Access would refuse
is refused here, so the tests notice. Everything is invented.
"""

from __future__ import annotations

import base64
import hashlib
import json
import threading
import urllib.error
import urllib.request
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit


class MemoryVault:
    """Stands in for the Windows Credential Manager."""

    def __init__(self, value: str | None = None, *, broken: bool = False):
        self.value = value
        self.broken = broken

    def read(self) -> str | None:
        return self.value

    def write(self, value: str) -> None:
        if self.broken:
            raise OSError("the vault does not accept it")
        self.value = value


class FakeCloud:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}  # what the app has: id → the last body received
        self.captures: dict[str, str] = {}  # videos shared from the phone: id → waiting, failed or removed
        self.reasons: dict[str, str] = {}  # id → why it failed, as the script said
        self.requests: list[tuple[str, str]] = []
        self.refuse: dict[str, str] = {}  # id → why the app refuses it
        self.broken: set[str] = set()  # ids that make the app fail with 500
        self.expire_after: int | None = None  # the access token stops working after this many API calls
        self.logins = 0
        self.login_answer = "accept"  # or "deny", "wrong-state", "ignore"
        self._clients: dict[str, str] = {}
        self._codes: dict[str, dict] = {}
        self._access: set[str] = set()
        self._refresh: dict[str, str] = {}
        self._count = 0
        cloud = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                cloud._handle(self, "GET")

            def do_POST(self) -> None:
                cloud._handle(self, "POST")

            def do_PUT(self) -> None:
                cloud._handle(self, "PUT")

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    # --- Joaquin's side: the browser ---

    def browser(self, url: str) -> None:
        """Opens the login page and logs in at once, as `webbrowser.open` followed by Joaquin's login."""
        if self.login_answer != "ignore":
            try:
                urllib.request.urlopen(url, timeout=5).read()
            except urllib.error.HTTPError:
                pass  # a browser shows the error page and that is all

    def expire_logins(self) -> None:
        """What happens after 30 days: no permission works any more."""
        self._access.clear()
        self._refresh.clear()

    def sent(self) -> list[str]:
        return [path.rsplit("/", 1)[1] for method, path in self.requests if method == "PUT"]

    # --- the server ---

    def _new(self, prefix: str) -> str:
        self._count += 1
        return f"{prefix}-{self._count}"

    def _handle(self, http: BaseHTTPRequestHandler, method: str) -> None:
        path = urlsplit(http.path).path
        body = http.rfile.read(int(http.headers.get("Content-Length") or 0))
        self.requests.append((method, path))
        status, answer, headers = self._answer(method, path, parse_qs(urlsplit(http.path).query), body, http.headers)
        data = json.dumps(answer).encode()
        http.send_response(status)
        for name, value in {"Content-Type": "application/json", "Content-Length": str(len(data)), **headers}.items():
            http.send_header(name, value)
        http.end_headers()
        http.wfile.write(data)

    def _answer(self, method: str, path: str, query: dict, body: bytes, headers) -> tuple[int, object, dict]:
        if path.startswith("/api/"):
            return self._api(method, path, body, headers)
        if path == "/.well-known/cloudflare-access-protected-resource/":
            return 200, {"resource": self.url, "authorization_servers": [self.url]}, {}
        if path == "/.well-known/oauth-authorization-server":
            return 200, {"issuer": self.url, "authorization_endpoint": f"{self.url}/authorize",
                         "token_endpoint": f"{self.url}/token", "registration_endpoint": f"{self.url}/register",
                         "code_challenge_methods_supported": ["S256"]}, {}
        if (method, path) == ("POST", "/register"):
            asked = json.loads(body)
            [redirect] = asked["redirect_uris"]
            if not redirect.startswith("http://127.0.0.1:") or asked["token_endpoint_auth_method"] != "none":
                return 400, {"error": "invalid_client_metadata"}, {}
            client = self._new("client")
            self._clients[client] = redirect
            return 201, {"client_id": client}, {}
        if (method, path) == ("GET", "/authorize"):
            return self._authorize({name: values[0] for name, values in query.items()})
        if (method, path) == ("POST", "/token"):
            return self._token({name: values[0] for name, values in parse_qs(body.decode()).items()})
        return 404, {"error": "not found"}, {}

    def _authorize(self, asked: dict) -> tuple[int, object, dict]:
        assert asked["response_type"] == "code" and asked["code_challenge_method"] == "S256"
        assert asked["resource"] == self.url and self._clients[asked["client_id"]] == asked["redirect_uri"]
        self.logins += 1
        if self.login_answer == "deny":
            answer = {"error": "access_denied", "state": asked["state"]}
        else:
            code = self._new("code")
            self._codes[code] = asked
            answer = {"code": code, "state": "otro" if self.login_answer == "wrong-state" else asked["state"]}
        return 302, {}, {"Location": f"{asked['redirect_uri']}?{urlencode(answer)}"}

    def _token(self, asked: dict) -> tuple[int, object, dict]:
        if asked["grant_type"] == "authorization_code":
            login = self._codes.pop(asked["code"], None)
            challenge = base64.urlsafe_b64encode(hashlib.sha256(asked["code_verifier"].encode()).digest())
            if (login is None or login["client_id"] != asked["client_id"]
                    or login["redirect_uri"] != asked["redirect_uri"]
                    or login["code_challenge"] != challenge.rstrip(b"=").decode()):
                return 400, {"error": "invalid_grant"}, {}
        elif self._refresh.pop(asked["refresh_token"], None) != asked["client_id"]:
            return 400, {"error": "invalid_grant"}, {}
        access, refresh = self._new("access"), self._new("refresh")
        self._access.add(access)
        self._refresh[refresh] = asked["client_id"]  # each renewal gives a new one and the old one stops working
        return 200, {"access_token": access, "refresh_token": refresh, "token_type": "Bearer", "expires_in": 900}, {}

    def _api(self, method: str, path: str, body: bytes, headers) -> tuple[int, object, dict]:
        token = (headers.get("Authorization") or "").removeprefix("Bearer ")
        if token not in self._access:
            metadata = f"{self.url}/.well-known/cloudflare-access-protected-resource/"
            return 401, {}, {"WWW-Authenticate": f'Bearer realm="OAuth", error="invalid_token", '
                                                 f'resource_metadata="{metadata}"'}
        if self.expire_after is not None:
            self.expire_after -= 1
            if self.expire_after < 0:
                self.expire_after = None
                self._access.clear()
                return self._api(method, path, body, headers)
        if (method, path) == ("GET", "/api/sync/items"):
            return 200, [{"id": key, "writtenAt": _utc(item["writtenAt"])} for key, item in self.items.items()], {}
        if (method, path) == ("GET", "/api/sync/captures"):
            return 200, [self._capture(key) for key, status in self.captures.items() if status == "waiting"], {}
        if path.startswith("/api/sync/captures/"):
            return self._fail(path.split("/")[4], json.loads(body))
        video_id = path.removeprefix("/api/sync/items/")
        if video_id in self.broken:
            return 500, {"error": "Internal error"}, {}
        if video_id in self.refuse:
            return 400, {"error": self.refuse[video_id]}, {}
        created = video_id not in self.items
        self.items[video_id] = json.loads(body)
        return 201 if created else 200, {"id": video_id, "writtenAt": _utc(self.items[video_id]["writtenAt"])}, {}

    def _capture(self, video_id: str) -> dict:
        return {"id": video_id, "title": None, "sharedAt": "2026-12-22T10:00:00.000Z",
                "status": self.captures[video_id], "reason": self.reasons.get(video_id), "item": None}

    def _fail(self, video_id: str, body: dict) -> tuple[int, object, dict]:
        if video_id in self.broken:
            return 500, {"error": "Internal error"}, {}
        if set(body) != {"reason"} or not body["reason"].strip() or len(body["reason"]) > 500:
            return 400, {"error": "reason"}, {}
        if video_id not in self.captures:
            return 404, {"error": "Not found"}, {}
        if self.captures[video_id] == "waiting":
            self.captures[video_id], self.reasons[video_id] = "failed", body["reason"]
        return 200, self._capture(video_id), {}


def _utc(moment: str) -> str:
    """The date as the Worker answers it (JavaScript's toISOString)."""
    utc = datetime.fromisoformat(moment).astimezone(UTC)
    return utc.isoformat(timespec="milliseconds").replace("+00:00", "Z")
