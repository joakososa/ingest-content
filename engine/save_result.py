"""Keeps a subagent's news card or talk sheet as the item's result, if it passes validation (ENG-04, ENG-05, ENG-07).

Usage, from the repo root:
    uv run engine/save_result.py <video_id> <result file>

Prints whether the item became ready or why the result was refused; exits 1 when it was refused, so `/procesar` can
note it and go on with the other items.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):  # run as a script: make `engine` importable from the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import results, store
from engine.console import utf8_console


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video_id")
    parser.add_argument("result_file", type=Path)
    parser.add_argument("--data", type=Path, default=store.DEFAULT_DATA_DIR, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    try:
        result = json.loads(args.result_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        reason = f"el resultado no se guardó: el archivo no es JSON válido ({error})"
        if store.has_item(args.data, args.video_id) and store.read_item(args.data, args.video_id)["status"] != store.FAILED:
            store.update_item(args.data, args.video_id, rejected_reason=reason)
        print(f"{args.video_id}: {reason}")
        return 1

    outcome = results.save_result(args.data, args.video_id, result)
    print(f"{args.video_id}: listo" if outcome.accepted else f"{args.video_id}: {outcome.reason}")
    return 0 if outcome.accepted else 1


if __name__ == "__main__":
    sys.exit(main())
