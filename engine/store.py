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
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = REPO_ROOT / "data"

ITEM_FILE = "item.json"
METADATA_FILE = "metadata.json"
TRANSCRIPT_FILE = "transcript.md"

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


def read_item(data_dir: Path, video_id: str) -> dict:
    return json.loads((item_dir(data_dir, video_id) / ITEM_FILE).read_text(encoding="utf-8"))


def write_json(path: Path, value: object) -> None:
    """Writes JSON through a temporary file, so a reader never sees half a file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)
