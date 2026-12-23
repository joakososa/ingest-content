"""Takes the videos that Joaquin shared from his phone and adds them to the inbox (CAP-06; ADR-0023, How a shared video
gets in). `/procesar` starts with it.

Usage, from the repo root:
    uv run engine/load_shared.py [--sleep 5]

It asks the app which videos are waiting and downloads each one like a playlist's video: it becomes a pending item, or a
failed one, and then the app is told the reason. A video already on the PC is not downloaded again, unless it had
failed. The app only stops showing a video as waiting when its card or sheet arrives (`engine/send.py`) or when it is
told that it failed, so whatever is interrupted here is done again in the next run.
"""

from __future__ import annotations

import argparse
import sys
import time
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

if __package__ in (None, ""):  # run as a script: make `engine` importable from the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import access_login, store
from engine.console import utf8_console
from engine.load_playlist import DEFAULT_WAIT_SECONDS, VideoFailed, YouTube, download, metadata_text

MAX_REASON = 500  # the app's limit


class CannotAsk(Exception):
    """The app did not say which videos are waiting; the message says why, in plain Spanish."""


@dataclass
class Report:
    added: list[str] = field(default_factory=list)  # became pending
    already: list[str] = field(default_factory=list)  # already on the PC, pending or ready
    failed: list[tuple[str, str]] = field(default_factory=list)  # (video id, reason in plain Spanish)
    not_told: list[str] = field(default_factory=list)  # failed, but the app does not know: tried again next time
    not_saved: list[tuple[str, str]] = field(default_factory=list)  # (video id, the disk's error): still waiting


def _waiting(login: access_login.AccessLogin) -> list[str]:
    try:
        status, answer = login.call("GET", "/api/sync/captures")
    except access_login.LoginError as error:
        raise CannotAsk(f"falta el login: {error}") from error
    except access_login.Unreachable as error:
        raise CannotAsk(str(error)) from error
    if status != 200 or not isinstance(answer, list):
        raise CannotAsk(f"la app respondió con un error ({status})")
    return [capture["id"] for capture in answer if store.is_video_id(capture.get("id"))]


def _tell(login: access_login.AccessLogin, video_id: str, reason: str) -> bool:
    try:
        status, _ = login.call("PUT", f"/api/sync/captures/{video_id}/failure", {"reason": reason[:MAX_REASON]})
    except (access_login.LoginError, access_login.Unreachable):
        return False
    return status == 200


def load_shared(data_dir: Path, login: access_login.AccessLogin, youtube: YouTube, *,
                sleep: Callable[[float], None] = time.sleep, wait_seconds: float = DEFAULT_WAIT_SECONDS,
                now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> Report:
    report = Report()
    asked = False
    for video_id in _waiting(login):
        if store.has_item(data_dir, video_id) and store.read_item(data_dir, video_id)["status"] != store.FAILED:
            report.already.append(video_id)
            continue
        if asked:
            sleep(wait_seconds)
        asked = True

        added_at = now().isoformat(timespec="seconds")
        reason = None
        try:
            meta, transcript = download(youtube, video_id, added_at)
            files = {store.METADATA_FILE: metadata_text(meta), store.TRANSCRIPT_FILE: transcript}
        except VideoFailed as failure:
            reason = failure.reason
            files = {store.METADATA_FILE: metadata_text(failure.metadata)} if failure.metadata else {}
        try:
            store.create_item(data_dir, video_id, status=store.PENDING if reason is None else store.FAILED,
                              origin="share", added_at=added_at, reason=reason, files=files, replace_failed=True)
        except OSError as error:  # not the video's fault: it stays waiting
            report.not_saved.append((video_id, str(error.strerror or error)))
            continue

        if reason is None:
            report.added.append(video_id)
            continue
        report.failed.append((video_id, reason))
        if not _tell(login, video_id, reason):
            report.not_told.append(video_id)
    return report


def format_report(report: Report) -> str:
    lines = []
    if report.added:
        lines.append(f"Compartidos desde el celular, listos para procesar ({len(report.added)}): "
                     + ", ".join(report.added))
    if report.already:
        lines.append(f"Compartidos que ya estaban en la PC ({len(report.already)}): " + ", ".join(report.already))
    if report.failed:
        lines.append(f"Compartidos que fallaron ({len(report.failed)}):")
        lines += [f"  - {video_id}: {reason}"
                  + (" (la app todavía no lo sabe; se vuelve a intentar en la próxima corrida)"
                     if video_id in report.not_told else "")
                  for video_id, reason in report.failed]
    if report.not_saved:
        lines.append("Compartidos que no se pudieron guardar en la PC (siguen esperando en la app):")
        lines += [f"  - {video_id}: {reason}" for video_id, reason in report.not_saved]
    return "\n".join(lines) or "No hay ningún video compartido esperando."


def main(argv: list[str] | None = None, youtube: YouTube | None = None) -> int:
    utf8_console()
    parser = argparse.ArgumentParser(description="Trae a la bandeja los videos compartidos desde el celular.")
    parser.add_argument("--sleep", type=float, default=DEFAULT_WAIT_SECONDS,
                        help=f"segundos de espera entre videos (por defecto {DEFAULT_WAIT_SECONDS:g})")
    parser.add_argument("--data", type=Path, default=store.DEFAULT_DATA_DIR, help=argparse.SUPPRESS)
    parser.add_argument("--url", default=access_login.APP_URL, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if youtube is None:
        from engine.youtube import YtDlpYouTube
        youtube = YtDlpYouTube()
    try:
        login = access_login.AccessLogin(args.url, vault=access_login.SystemVault(), open_browser=webbrowser.open)
        report = load_shared(args.data, login, youtube, wait_seconds=args.sleep)
    except (CannotAsk, access_login.LoginError) as error:
        print(f"No se pudo ver qué videos compartiste: {error}. Se puede procesar lo que ya está en la PC.")
        return 1
    print(format_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
