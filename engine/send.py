"""Sends the engine's results to the cloud app (SYNC-01, SYNC-02; ADR-0020, The engine sends its results with Access
Managed OAuth).

Usage, from the repo root:
    uv run engine/send.py

It asks the app which results it has and sends the ready items that are missing or that were processed again. Nothing
about what was sent is kept here, so an interrupted run fixes itself in the next one, and the first upload is the same
command. It only reads `data/`: nothing changes on the PC.

It sends the video's data that the app shows, the card or sheet, and whether the item was marked as seen in the local
viewer (the app uses it only the first time). Never the transcript, nor the video's description, chapters or captions.
Contract: `SyncItem` in `docs/contracts/openapi.yaml`.
"""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):  # run as a script: make `engine` and `viewer` importable from the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import access_login, store
from engine.console import utf8_console
from viewer.serve import SeenFileError, read_seen

APP_URL = "https://ingest.joakososa.dev"


class CannotSend(Exception):
    """Nothing else can be sent in this run; the message says why, in plain Spanish."""


@dataclass
class Report:
    created: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: int = 0
    not_sent: list[tuple[str, str]] = field(default_factory=list)  # (video id, why)

    @property
    def complete(self) -> bool:
        return not self.not_sent


# --- What is sent -------------------------------------------------------------------------------------------------------


def _read(data_dir: Path, video_id: str, name: str) -> dict:
    return json.loads((store.item_dir(data_dir, video_id) / name).read_text(encoding="utf-8"))


def ready_items(data_dir: Path) -> list[str]:
    folders = sorted(store.items_dir(data_dir).glob("*"))
    return [folder.name for folder in folders
            if store.is_video_id(folder.name) and store.read_item(data_dir, folder.name)["status"] == store.READY]


def _result(kept: dict) -> dict:
    """The card or sheet with the names of the API. Each field is named here, so nothing else can go."""
    if kept["kind"] == "news":
        return {name: kept[name] for name in ("kind", "prompt", "summary", "facts")}
    quality = kept["quality"]
    return {
        "kind": kept["kind"], "prompt": kept["prompt"], "talkType": kept["talk_type"],
        "speakers": kept["speakers"], "thesis": kept["thesis"],
        # Sheets from before talk-v3 also have `long`: it stays on the PC.
        "sections": [{name: section[name] for name in ("t", "title", "short")} for section in kept["sections"]],
        "quality": {"content": quality["content"], "ads": quality["ads"], "needsImage": quality["needs_image"],
                    "titleVsContent": quality["title_vs_content"],
                    "transcriptProblems": quality["transcript_problems"]},
    }


def sync_item(data_dir: Path, video_id: str, *, seen: bool) -> dict:
    """The item as the app receives it (`SyncItem`)."""
    meta = _read(data_dir, video_id, store.METADATA_FILE)
    result = _read(data_dir, video_id, store.RESULT_FILE)
    return {
        "video": {"id": video_id, "url": meta["url"], "title": meta["title"], "channel": meta["channel"],
                  "publishedOn": datetime.strptime(meta["upload_date"], "%Y%m%d").date().isoformat(),
                  "duration": meta["duration"]},
        "addedAt": store.read_item(data_dir, video_id)["added_at"],
        "writtenAt": result["written_at"],
        "seen": seen,
        "result": _result(result),
    }


# --- Sending ------------------------------------------------------------------------------------------------------------


def _call(login: access_login.AccessLogin, method: str, path: str, body: object = None) -> tuple[int, object]:
    """(status, JSON) of the app's answer; a token that expired is renewed once."""
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
    for _ in range(2):
        headers = {"Authorization": f"Bearer {login.token()}", "Content-Type": "application/json"}
        status, _, answer = access_login.request(method, login.url + path, body=data, headers=headers)
        if status != 401:
            break
        login.expired()
    try:
        return status, json.loads(answer)
    except ValueError:
        return status, None


def _moment(date: str) -> datetime:
    return datetime.fromisoformat(date)


def send_results(data_dir: Path, login: access_login.AccessLogin) -> Report:
    try:
        seen = read_seen(data_dir)
    except SeenFileError as error:
        raise CannotSend(str(error)) from error

    report = Report()
    try:
        status, answer = _call(login, "GET", "/api/sync/items")
        if status != 200 or not isinstance(answer, list):
            raise CannotSend(f"la app respondió con un error ({status})")
        in_app = {item["id"]: _moment(item["writtenAt"]) for item in answer}

        for video_id in ready_items(data_dir):
            item = sync_item(data_dir, video_id, seen=video_id in seen)
            if in_app.get(video_id) == _moment(item["writtenAt"]):
                report.unchanged += 1
                continue
            status, answer = _call(login, "PUT", f"/api/sync/items/{video_id}", item)
            if status == 201:
                report.created.append(video_id)
            elif status == 200:
                report.updated.append(video_id)
            else:
                reason = answer.get("error") if isinstance(answer, dict) else None
                report.not_sent.append((video_id, f"la app respondió {status}" + (f": {reason}" if reason else "")))
    except access_login.LoginError as error:
        raise CannotSend(f"falta el login: {error}") from error
    except access_login.Unreachable as error:
        raise CannotSend(str(error)) from error
    return report


def format_report(report: Report) -> str:
    lines = [f"Envío a la app: {len(report.created)} nuevas, {len(report.updated)} actualizadas, "
             f"{report.unchanged} ya estaban."]
    if report.not_sent:
        lines.append("No se enviaron (siguen en la PC):")
        lines += [f"  - {video_id}: {reason}" for video_id, reason in report.not_sent]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=store.DEFAULT_DATA_DIR, help=argparse.SUPPRESS)
    parser.add_argument("--url", default=APP_URL, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        login = access_login.AccessLogin(args.url, vault=access_login.SystemVault(), open_browser=webbrowser.open)
        report = send_results(args.data, login)
    except (CannotSend, access_login.LoginError) as error:
        print(f"Las fichas que faltaban no se enviaron: {error}. Quedan en la PC y van en la próxima corrida.")
        return 1
    print(format_report(report))
    return 0 if report.complete else 1


if __name__ == "__main__":
    sys.exit(main())
