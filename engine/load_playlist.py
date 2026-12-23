"""Adds the next N videos of a YouTube playlist to the inbox, downloading their metadata and transcript (ENG-01,
ENG-02, ENG-06; ADR-0016).

Usage, from the repo root (run it by hand, a few videos at a time, so YouTube does not block the PC):
    uv run engine/load_playlist.py <playlist link> <N> [--sleep 5]

It takes the playlist's videos from the last toward the first, skips the ones already in the inbox (added before,
failed before or imported from the prototype, ENG-09), and adds the next N: each becomes a pending item with its
metadata and its transcript in the original language, or a failed item with the reason. The progress of a playlist
is the set of its videos already in the inbox, so running it again continues where it left off. It waits a few
seconds between videos. Nothing but the metadata and the captions is downloaded: never the video.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

if __package__ in (None, ""):  # run as a script: make `engine` importable from the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import captions, store
from engine.console import utf8_console
from engine.youtube import YouTubeError, reason_for

DEFAULT_WAIT_SECONDS = 5.0


class YouTube(Protocol):
    version: str

    def list_playlist(self, url: str) -> tuple[str, list[str]]: ...

    def video_info(self, video_id: str) -> dict: ...

    def fetch_text(self, url: str) -> str: ...


@dataclass
class LoadReport:
    playlist_title: str = ""
    added: list[str] = field(default_factory=list)  # became pending, in the order they were added
    failed: list[tuple[str, str]] = field(default_factory=list)  # (video id, reason in plain Spanish)
    remaining: int = 0  # videos of the playlist still not in the inbox
    not_saved: int = 0  # videos that could not be saved: reported as failed, left out so the next run tries again


class VideoFailed(Exception):
    """The video cannot be added; `reason` is in plain Spanish, `metadata` is kept when it is valid."""

    def __init__(self, reason: str, metadata: dict | None = None):
        super().__init__(reason)
        self.reason = reason
        self.metadata = metadata


def load_playlist(url: str, n: int, data_dir: Path, youtube: YouTube, *,
                  sleep: Callable[[float], None] = time.sleep, wait_seconds: float = DEFAULT_WAIT_SECONDS,
                  now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> LoadReport:
    if n < 1:
        raise ValueError("n must be at least 1")
    title, video_ids = youtube.list_playlist(url)
    report = LoadReport(playlist_title=title)

    not_added = [v for v in reversed(video_ids) if store.is_video_id(v) and not store.has_item(data_dir, v)]
    for position, video_id in enumerate(not_added[:n]):
        if position:
            sleep(wait_seconds)
        added_at = now().isoformat(timespec="seconds")
        try:
            meta, transcript = download(youtube, video_id, added_at)
        except VideoFailed as failure:
            files = {store.METADATA_FILE: metadata_text(failure.metadata)} if failure.metadata else {}
            if _save(report, data_dir, video_id, status=store.FAILED, added_at=added_at, reason=failure.reason,
                     files=files):
                report.failed.append((video_id, failure.reason))
            continue
        if _save(report, data_dir, video_id, status=store.PENDING, added_at=added_at,
                 files={store.METADATA_FILE: metadata_text(meta), store.TRANSCRIPT_FILE: transcript}):
            report.added.append(video_id)
    report.remaining = max(len(not_added) - n, 0) + report.not_saved
    return report


def _save(report: LoadReport, data_dir: Path, video_id: str, **item) -> bool:
    """Saves the item; if the disk refuses (ENG-06), reports the video as failed and leaves it out of the inbox, so
    the run goes on and the next run tries it again. A disk problem is not the video's fault, so it is not kept as
    failed for good."""
    try:
        store.create_item(data_dir, video_id, origin="playlist", **item)
    except OSError as error:
        reason = (f"no se pudo guardar en la carpeta del inbox ({error.strerror or error}); "
                  "se vuelve a intentar en la próxima corrida")
        report.failed.append((video_id, reason))
        report.not_saved += 1
        return False
    return True


def download(youtube: YouTube, video_id: str, fetched_at: str) -> tuple[dict, str]:
    """The video's metadata and transcript in its original language, or VideoFailed with the reason."""
    try:
        info = youtube.video_info(video_id)
    except YouTubeError as error:
        raise VideoFailed(reason_for(str(error))) from error

    language, how = captions.detect_original_language(info)
    meta = {
        "id": video_id,
        "url": info.get("webpage_url") or f"https://www.youtube.com/watch?v={video_id}",
        "title": info.get("title"),
        "channel": info.get("channel") or info.get("uploader"),
        "channel_url": info.get("channel_url"),
        "upload_date": info.get("upload_date"),
        "duration": info.get("duration"),
        "chapters": info.get("chapters") or [],
        "description": info.get("description"),
        "captions": {"kind": None, "key": None, "original_language": language, "detected_by": how,
                     "diagnostics": captions.caption_diagnostics(info)},
        "fetched_at": fetched_at,
        "yt_dlp_version": youtube.version,
    }
    problem = store.check_metadata(meta, video_id)
    if problem:
        raise VideoFailed(f"YouTube no dio los datos que hacen falta: {problem}")

    track = captions.pick_caption_track(info, language)
    if track is None:
        raise VideoFailed(f"no tiene subtítulos en su idioma original ({language or 'desconocido'}); "
                          "no se usa una traducción automática", metadata=meta)
    kind, key, track_url = track
    meta["captions"].update({"kind": kind, "key": key})
    try:
        raw = youtube.fetch_text(track_url)
        segments = captions.parse_json3(json.loads(raw))
    except YouTubeError as error:
        raise VideoFailed(reason_for(str(error)), metadata=meta) from error
    except ValueError as error:
        raise VideoFailed("los subtítulos que dio YouTube no se pudieron leer", metadata=meta) from error

    transcript = captions.render_markdown(meta, captions.build_transcript(segments, meta["chapters"]))
    if store.check_transcript(transcript):
        raise VideoFailed("los subtítulos están vacíos", metadata=meta)
    return meta, transcript


def metadata_text(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def format_report(report: LoadReport) -> str:
    def count(n: int, one: str, many: str) -> str:
        return f"{n} {one if n == 1 else many}"

    left = ("no queda ningún video sin agregar" if report.remaining == 0
            else f"{'queda' if report.remaining == 1 else 'quedan'} {report.remaining} sin agregar")
    lines = [f"Playlist «{report.playlist_title}»: "
             + f"{count(len(report.added), 'agregado', 'agregados')}, "
             + f"{count(len(report.failed), 'fallido', 'fallidos')}; {left}."]
    if report.added:
        lines.append("Quedaron pendientes para /procesar: " + ", ".join(report.added))
    if report.failed:
        lines.append("Fallidos:")
        lines += [f"  - {video_id}: {reason}" for video_id, reason in report.failed]
    return "\n".join(lines)


def _positive_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("tiene que ser un número entero") from None
    if value < 1:
        raise argparse.ArgumentTypeError("tiene que ser 1 o más")
    return value


def main(argv: list[str] | None = None, youtube: YouTube | None = None) -> int:
    utf8_console()
    parser = argparse.ArgumentParser(
        description="Agrega a la bandeja los próximos N videos de una playlist de YouTube, del último al primero.")
    parser.add_argument("playlist", help="link de la playlist")
    parser.add_argument("n", type=_positive_int, help="cuántos videos agregar")
    parser.add_argument("--sleep", type=float, default=DEFAULT_WAIT_SECONDS,
                        help=f"segundos de espera entre videos (por defecto {DEFAULT_WAIT_SECONDS:g})")
    parser.add_argument("--data", type=Path, default=store.DEFAULT_DATA_DIR,
                        help="carpeta de datos local (por defecto data/ de este repo)")
    args = parser.parse_args(argv)

    if youtube is None:
        from engine.youtube import YtDlpYouTube
        youtube = YtDlpYouTube()
    try:
        report = load_playlist(args.playlist, args.n, args.data, youtube, wait_seconds=args.sleep)
    except YouTubeError as error:
        print(f"No se pudo leer la playlist: {reason_for(str(error))}", file=sys.stderr)
        return 2
    print(format_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
