"""Joaquin's login for the engine's scripts that talk to the app (ADR-0020, The engine sends its results with Access Managed OAuth).

The app is behind Cloudflare Access. The first time, and when the permission expires (30 days), the script opens the
browser, he logs in as always, and Access gives the script a token through a temporary server on 127.0.0.1 (OAuth
authorization code with PKCE; the script registers itself as a client). In between it renews the token by itself.

What is kept, only in the Windows Credential Manager (`keyring`): the client id and the refresh token. The access token
lives in memory. Nothing of it is written to a file nor printed.
"""

from __future__ import annotations

import base64
import hashlib
import http.client
import json
import re
import secrets
import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Protocol
from urllib.parse import parse_qs, urlencode, urlsplit

APP_URL = "https://ingest.joakososa.dev"
HTTP_TIMEOUT = 30  # seconds
LOGIN_WAIT = 300  # seconds that the script waits for him to log in
# Python's default name is often blocked by sites as a bot.
USER_AGENT = "ingest-content-engine/1"

_DONE_PAGE = """<!doctype html><html lang="es"><meta charset="utf-8"><title>Ingest</title>
<p style="font-family: system-ui; margin: 3rem">{message}</p></html>"""


class LoginError(Exception):
    """There is no permission to talk to the app; the message is in plain Spanish."""


class Unreachable(Exception):
    """The app or Access did not answer; the message is in plain Spanish."""


# --- Where the permission is kept -------------------------------------------------------------------------------------


class Vault(Protocol):
    def read(self) -> str | None: ...
    def write(self, value: str) -> None: ...


class SystemVault:
    """The system's credential store: on Windows, the Credential Manager."""

    SERVICE, USER = "ingest-content", "engine"

    def read(self) -> str | None:
        import keyring

        return keyring.get_password(self.SERVICE, self.USER)

    def write(self, value: str) -> None:
        import keyring

        keyring.set_password(self.SERVICE, self.USER, value)


# --- HTTP ---------------------------------------------------------------------------------------------------------------


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer, never followed: it could carry the token to another site."""

    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirects)


def request(method: str, url: str, *, body: bytes | None = None, headers: dict[str, str] | None = None):
    """(status, headers, body) of the answer, whatever the status."""
    asked = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": USER_AGENT, **(headers or {})})
    try:
        with _opener.open(asked, timeout=HTTP_TIMEOUT) as answer:
            return answer.status, answer.headers, answer.read()
    except urllib.error.HTTPError as error:
        with error:
            return error.code, error.headers, error.read()
    except (OSError, http.client.HTTPException) as error:
        raise Unreachable(f"{urlsplit(url).hostname} no responde ({getattr(error, 'reason', error)})") from error


def _json(body: bytes) -> dict:
    try:
        value = json.loads(body)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _is_local(url: str) -> bool:
    return urlsplit(url).hostname == "127.0.0.1"


# --- The login -----------------------------------------------------------------------------------------------------------


class AccessLogin:
    """Gives the access token of the app at `url`, renewing it or asking Joaquin to log in when needed."""

    def __init__(self, url: str, *, vault: Vault, open_browser: Callable[[str], object], wait: float = LOGIN_WAIT):
        self.url = url
        self._vault = vault
        self._open_browser = open_browser
        self._wait = wait
        self._access: str | None = None
        self._server: dict | None = None
        self._check(url)

    def token(self) -> str:
        if self._access is None:
            kept = self._kept()
            if kept is None or not self._renew(kept):
                self._log_in()
        assert self._access is not None
        return self._access

    def expired(self) -> None:
        """The app no longer accepts the token: the next one is new."""
        self._access = None

    def call(self, method: str, path: str, body: object = None) -> tuple[int, object]:
        """(status, JSON) of the app's answer; a token that expired is renewed once."""
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        for _ in range(2):
            headers = {"Authorization": f"Bearer {self.token()}", "Content-Type": "application/json"}
            status, _, answer = request(method, self.url + path, body=data, headers=headers)
            if status != 401:
                break
            self.expired()
        try:
            return status, json.loads(answer)
        except ValueError:
            return status, None

    # --- steps ---

    def _check(self, url: object) -> str:
        """Tokens only travel by https, or inside this PC when the app is here too (tests)."""
        if isinstance(url, str) and (urlsplit(url).scheme == "https" or (_is_local(url) and _is_local(self.url))):
            return url
        raise LoginError("la dirección de la app o de su login no es https")

    def _discover(self) -> dict:
        """Access's OAuth addresses, starting from the app's refusal (RFC 9728, RFC 8414)."""
        if self._server is None:
            _, headers, _ = request("GET", f"{self.url}/api/sync/items")
            found = re.search(r'resource_metadata="([^"]+)"', headers.get("WWW-Authenticate") or "")
            if not found:
                raise LoginError("la app no ofrece el login para scripts (¿está activado Managed OAuth en Access?)")
            resource = _json(request("GET", self._check(found[1]))[2])
            issuer = self._check((resource.get("authorization_servers") or [None])[0]).rstrip("/")
            server = _json(request("GET", f"{issuer}/.well-known/oauth-authorization-server")[2])
            for name in ("authorization_endpoint", "token_endpoint", "registration_endpoint"):
                self._check(server.get(name))
            self._server = server
        return self._server

    def _kept(self) -> dict | None:
        try:
            kept = json.loads(self._vault.read() or "null")
        except Exception:  # no vault on this system, or not what the script wrote: log in again
            return None
        names = ("client_id", "refresh_token")
        return kept if isinstance(kept, dict) and all(isinstance(kept.get(name), str) for name in names) else None

    def _renew(self, kept: dict) -> bool:
        return self._ask_token(kept["client_id"], grant_type="refresh_token", refresh_token=kept["refresh_token"])

    def _ask_token(self, client_id: str, **fields: str) -> bool:
        """Asks for a token and keeps it; False if Access refuses."""
        body = urlencode({"client_id": client_id, **fields}).encode()
        status, _, answer = request("POST", self._discover()["token_endpoint"], body=body,
                                    headers={"Content-Type": "application/x-www-form-urlencoded"})
        if status >= 500 or status == 429:
            raise Unreachable(f"el login de Cloudflare no responde bien (error {status})")
        tokens = _json(answer)
        if status != 200 or not isinstance(tokens.get("access_token"), str):
            return False
        self._access = tokens["access_token"]
        refresh = tokens.get("refresh_token", fields.get("refresh_token"))
        if refresh is not None:
            try:
                self._vault.write(json.dumps({"client_id": client_id, "refresh_token": refresh}))
            except Exception as error:  # each system's vault has its own errors
                print(f"No se pudo guardar el permiso en esta PC ({type(error).__name__}): "
                      "vas a tener que volver a entrar la próxima vez.")
        return True

    def _log_in(self) -> None:
        server = self._discover()
        with _Callback() as callback:
            status, _, answer = request(
                "POST", server["registration_endpoint"], headers={"Content-Type": "application/json"},
                body=json.dumps({"client_name": "ingest-content (motor en la PC)", "redirect_uris": [callback.url],
                                 "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
                                 "token_endpoint_auth_method": "none"}).encode())
            client_id = _json(answer).get("client_id")
            if status not in (200, 201) or not isinstance(client_id, str):
                raise LoginError(f"el login de Cloudflare no aceptó el script (respuesta {status})")

            verifier, state = secrets.token_urlsafe(48), secrets.token_urlsafe(24)
            challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
            separator = "&" if urlsplit(server["authorization_endpoint"]).query else "?"
            page = server["authorization_endpoint"] + separator + urlencode({
                "response_type": "code", "client_id": client_id, "redirect_uri": callback.url, "state": state,
                "code_challenge": challenge, "code_challenge_method": "S256", "resource": self.url})
            print("Se abre el navegador para que entres con tu login de siempre. Si no se abre, entrá acá:\n"
                  f"  {page}", flush=True)
            callback.expected_state = state
            callback.start()
            self._open_browser(page)
            code = callback.wait(self._wait)
        if code is None:
            raise LoginError("no se completó el login en el navegador")
        if not self._ask_token(client_id, grant_type="authorization_code", code=code, redirect_uri=callback.url,
                               code_verifier=verifier):
            raise LoginError("el login de Cloudflare no dio el permiso")


class _Callback:
    """The temporary server on 127.0.0.1 that receives the end of the login."""

    def __init__(self) -> None:
        self.expected_state = ""
        self.code: str | None = None
        self._finished = threading.Event()
        self._thread: threading.Thread | None = None
        callback = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass  # the address has the login's code: never printed

            def do_GET(self) -> None:
                asked = urlsplit(self.path)
                answer = {name: values[0] for name, values in parse_qs(asked.query).items()}
                # Only the answer to this login counts: another page could call this address.
                expected = secrets.compare_digest(answer.get("state", "").encode(), callback.expected_state.encode())
                if asked.path != "/callback" or not expected:
                    self.send_error(404)
                    return
                callback.code = answer.get("code")
                message = ("Listo, ya podés cerrar esta pestaña." if callback.code
                           else "No se completó el login. Podés cerrar esta pestaña.")
                page = _DONE_PAGE.format(message=message).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                callback._finished.set()

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}/callback"

    def start(self) -> None:
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self._thread.start()

    def wait(self, seconds: float) -> str | None:
        self._finished.wait(seconds)
        return self.code

    def __enter__(self) -> _Callback:
        return self

    def __exit__(self, *args) -> None:
        if self._thread is not None:
            self._server.shutdown()
        self._server.server_close()
