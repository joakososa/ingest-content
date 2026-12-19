"""The final report of a processing run (ENG-06): how many items became ready, how many results were refused
(ENG-05) and how many failed, with the reasons, and how many items are still pending in the inbox.

Usage, from the repo root:
    uv run engine/report.py <video_id> [<video_id> …]      # the items processed in this run
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):  # run as a script: make `engine` importable from the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import store
from engine.console import utf8_console


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def format_report(data_dir: Path, video_ids: list[str]) -> str:
    ready, refused, failed, missing = [], [], [], []
    for video_id in video_ids:
        if not store.is_video_id(video_id) or not store.has_item(data_dir, video_id):
            missing.append(video_id)
            continue
        item = store.read_item(data_dir, video_id)
        if item["status"] == store.FAILED:
            failed.append((video_id, item.get("reason")))
        elif item.get("rejected_reason"):
            refused.append((video_id, item["rejected_reason"]))
        elif item["status"] == store.READY:
            ready.append(video_id)
    pending = sum(1 for folder in store.items_dir(data_dir).glob("*")
                  if folder.is_dir() and not folder.name.startswith(".")
                  and store.read_item(data_dir, folder.name)["status"] == store.PENDING)

    summary = (f"Corrida: {_count(len(ready), 'listo', 'listos')}, "
               f"{_count(len(refused), 'rechazado', 'rechazados')}, {_count(len(failed), 'fallido', 'fallidos')}. "
               f"Quedan {_count(pending, 'pendiente', 'pendientes')} en el inbox.")
    lines = [summary]
    if refused:
        lines.append("Rechazados (el resultado no se guardó):")
        lines += [f"  - {video_id}: {reason}" for video_id, reason in refused]
    if failed:
        lines.append("Fallidos:")
        lines += [f"  - {video_id}: {reason}" for video_id, reason in failed]
    if missing:
        lines.append("No están en el inbox: " + ", ".join(missing))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video_ids", nargs="+")
    parser.add_argument("--data", type=Path, default=store.DEFAULT_DATA_DIR, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    print(format_report(args.data, args.video_ids))
    return 0


if __name__ == "__main__":
    sys.exit(main())
