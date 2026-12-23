"""The engine's local item store (ADR-0016): one folder per item under `data/items/<video_id>/`.

Its contract is `docs/contracts/local-store.odcs.yaml` (fields, types and rules of each file); the contract test
`engine/tests/test_contract_local_store.py` checks that the engine complies with it.

`data/` is ignored by git, so captured content never enters this public repo (ENG-08).

An item folder holds:
- `item.json`      the item's record: video id, status (pending, ready or failed), when it was added, where it came
                   from and, when failed, the reason
- `metadata.json`  the video's metadata (title, channel, upload date, duration, link, captions chosen)
- `transcript.md`  the transcript with `[mm:ss]` marks, kept so the item can be processed again without
                   downloading it (ENG-07)
- `result.json`    once ready, its news card or talk sheet (`engine/results.py`, ENG-04)
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = REPO_ROOT / "data"

ITEM_FILE = "item.json"
METADATA_FILE = "metadata.json"
TRANSCRIPT_FILE = "transcript.md"
RESULT_FILE = "result.json"

PENDING, READY, FAILED = "pending", "ready", "failed"

# YouTube video ids: 11 characters of letters, digits, "-" and "_". Checking it also keeps any other name
# (e.g. "../x") from becoming a path inside data/.
_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")


def is_video_id(value: object) -> bool:
    return isinstance(value, str) and _VIDEO_ID.fullmatch(value) is not None


def items_dir(data_dir: Path) -> Path:
    return Path(data_dir) / "items"


def item_dir(data_dir: Path, video_id: str) -> Path:
    if not is_video_id(video_id):
        raise ValueError(f"not a YouTube video id: {video_id!r}")
    return items_dir(data_dir) / video_id


def has_item(data_dir: Path, video_id: str) -> bool:
    return item_dir(data_dir, video_id).exists()


# Fields added by contract 1.2.0: items written before it lack them, and read as null.
_ADDED_IN_1_2_0 = {"processed_at": None, "rejected_reason": None}


def read_item(data_dir: Path, video_id: str) -> dict:
    item = json.loads((item_dir(data_dir, video_id) / ITEM_FILE).read_text(encoding="utf-8"))
    return {**item, **{k: v for k, v in _ADDED_IN_1_2_0.items() if k not in item}}


def update_item(data_dir: Path, video_id: str, **changes) -> dict:
    """Changes fields of the item's record (only fields it already has) and writes it whole."""
    item = read_item(data_dir, video_id)
    unknown = set(changes) - set(item)
    if unknown:
        raise KeyError(f"not fields of {ITEM_FILE}: {sorted(unknown)}")
    item.update(changes)
    write_json(item_dir(data_dir, video_id) / ITEM_FILE, item)
    return item


def write_json(path: Path, value: object) -> None:
    """Writes JSON through a temporary file, so a reader never sees half a file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


# --- Checks of what an item needs (the contract's required fields and rules) -----------------------------------------

# A transcript line that starts with a timestamp: "[01:02] …", "[1:02:03] …" or a chapter "## [00:00] …".
_TIMESTAMP_LINE = re.compile(r"^(?:## )?\[(?:\d+:)?\d{1,2}:\d{2}\]", re.MULTILINE)
_UPLOAD_DATE = re.compile(r"\d{8}")


def check_metadata(meta: object, video_id: str) -> str | None:
    """Why the metadata cannot make an item (in plain Spanish), or None when it has what the cards need."""
    if not isinstance(meta, dict):
        return f"{METADATA_FILE} no tiene el formato esperado"
    if meta.get("id") != video_id:
        return f"el id de {METADATA_FILE} ({meta.get('id')!r}) no es el del video ({video_id})"
    for key, name in (("url", "link"), ("title", "título"), ("channel", "canal")):
        if not isinstance(meta.get(key), str) or not meta[key].strip():
            return f"a {METADATA_FILE} le falta el {name} ({key})"
    if not isinstance(meta.get("upload_date"), str) or not _UPLOAD_DATE.fullmatch(meta["upload_date"]):
        return f"a {METADATA_FILE} le falta la fecha de publicación (upload_date, AAAAMMDD)"
    duration = meta.get("duration")
    if isinstance(duration, bool) or not isinstance(duration, int) or duration <= 0:
        return f"a {METADATA_FILE} le falta la duración en segundos (duration)"
    return None


def check_transcript(text: str) -> str | None:
    """Why the text cannot be an item's transcript, or None."""
    if not _TIMESTAMP_LINE.search(text):
        return f"{TRANSCRIPT_FILE} no tiene marcas de tiempo [mm:ss]"
    return None


# --- Creating an item ------------------------------------------------------------------------------------------------


def create_item(data_dir: Path, video_id: str, *, status: str, origin: str, added_at: str,
                reason: str | None = None, files: dict[str, str | Path], replace_failed: bool = False) -> None:
    """Creates the item's folder with its record and `files` (name → text, or a file to copy).

    The folder is built aside (a name starting with ".") and moved into place at the end, so a failure leaves
    nothing and a reader never sees half an item. Refuses to replace an item that exists, except a failed one with
    `replace_failed` (its video is tried again, CAP-06); if that does not work, the failed one stays.
    """
    import shutil
    import tempfile

    target = item_dir(data_dir, video_id)
    replaces = replace_failed and target.exists() and read_item(data_dir, video_id)["status"] == FAILED
    if target.exists() and not replaces:
        raise FileExistsError(f"the item {video_id} already exists")
    items = items_dir(data_dir)
    items.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".new-", dir=items))
    try:
        for name, content in files.items():
            if isinstance(content, Path):
                shutil.copyfile(content, work / name)
            else:
                (work / name).write_text(content, encoding="utf-8", newline="\n")
        write_json(work / ITEM_FILE, {
            "video_id": video_id, "status": status, "added_at": added_at, "origin": origin, "reason": reason,
            "processed_at": None, "rejected_reason": None,
        })
        if replaces:
            _replace(work, target)
        else:
            _move_into_place(work, target)
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise


# On Windows a folder that was just written can be held for a moment (antivirus, search indexer), and moving it
# fails with "Access denied" (WinError 5). Moving it is tried a few times, with a short pause, before giving up.
_MOVE_TRIES = 5
_MOVE_PAUSE_SECONDS = 0.5


def _rename(src: Path, dst: Path) -> None:
    src.rename(dst)


def _pause(seconds: float) -> None:
    time.sleep(seconds)


def _replace(work: Path, target: Path) -> None:
    import shutil

    old = work.with_name(work.name.replace(".new-", ".old-", 1))
    _move_into_place(target, old)
    try:
        _move_into_place(work, target)
    except BaseException:
        _move_into_place(old, target)
        raise
    shutil.rmtree(old, ignore_errors=True)


def _move_into_place(work: Path, target: Path) -> None:
    for attempt in range(1, _MOVE_TRIES + 1):
        try:
            _rename(work, target)
            return
        except PermissionError:
            if attempt == _MOVE_TRIES:
                raise
            _pause(_MOVE_PAUSE_SECONDS)
