"""The only part of the engine that talks to YouTube, through yt-dlp (ADR-0016). Not run in CI: the tests use a fake
with the same methods (`engine/tests/conftest.py`), and the downloads are checked by Joaquin's runs on his PC.
"""

from __future__ import annotations


class YouTubeError(Exception):
    """YouTube (or yt-dlp) refused or failed a request; the message is yt-dlp's."""


# yt-dlp's message → the reason Joaquin reads (ENG-06). Checked in order: the first match wins.
_REASONS = [
    (("confirm your age", "age-restricted", "inappropriate for some users"),
     "YouTube pide iniciar sesión para verlo (restricción de edad)"),
    (("members-only", "join this channel"), "es un video solo para miembros del canal"),
    (("private video",), "el video es privado"),
    (("not a bot", "http error 429", "too many requests", "rate-limit", "rate limit"),
     "YouTube bloqueó el pedido (probá de nuevo más tarde)"),
    (("video unavailable", "has been removed", "no longer available", "does not exist", "account associated",
      "terminated"),
     "el video no está disponible (borrado o bloqueado por su autor)"),
]


def reason_for(message: str) -> str:
    """The reason, in plain Spanish, for yt-dlp's error message. Unknown errors keep their first line."""
    lowered = message.lower()
    for needles, reason in _REASONS:
        if any(n in lowered for n in needles):
            return reason
    first_line = (message.strip().splitlines() or [""])[0].removeprefix("ERROR:").strip()
    return f"no se pudo bajar: {first_line[:200]}"


class YtDlpYouTube:
    """YouTube through yt-dlp: lists a playlist, reads a video's info, downloads a caption file. Never the video."""

    def __init__(self):
        try:
            import yt_dlp
        except ImportError:  # pragma: no cover - only without `uv sync`
            raise SystemExit("Falta yt-dlp. Corré el comando con uv:  uv run engine/load_playlist.py …")
        self._yt_dlp = yt_dlp
        self.version = yt_dlp.version.__version__
        quiet = {"skip_download": True, "quiet": True, "no_warnings": True, "noprogress": True,
                 "logger": _SilentLogger()}
        # noplaylist: a `watch?v=X&list=Y` link lists the playlist only through `list_playlist`.
        self._lister = yt_dlp.YoutubeDL({**quiet, "extract_flat": "in_playlist"})
        self._reader = yt_dlp.YoutubeDL({**quiet, "noplaylist": True})

    def list_playlist(self, url: str) -> tuple[str, list[str]]:
        info = self._call(self._lister.extract_info, url, download=False)
        if info.get("_type") not in ("playlist", "multi_video"):
            raise YouTubeError("el link no es de una playlist")
        ids = [e["id"] for e in info.get("entries") or [] if e and e.get("id")]
        return info.get("title") or "", list(dict.fromkeys(ids))

    def video_info(self, video_id: str) -> dict:
        return self._call(self._reader.extract_info, f"https://www.youtube.com/watch?v={video_id}", download=False)

    def fetch_text(self, url: str) -> str:
        return self._call(lambda: self._reader.urlopen(url).read().decode("utf-8"))

    def _call(self, fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except self._yt_dlp.utils.DownloadError as error:
            raise YouTubeError(str(error)) from error
        except OSError as error:  # network errors from urlopen
            raise YouTubeError(str(error)) from error


class _SilentLogger:
    """yt-dlp prints its errors by itself; the engine reports them in its own words instead."""

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        pass
