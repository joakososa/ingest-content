"""Results of processed items: validating a news card or talk sheet and keeping it (ENG-04, ENG-05, ENG-07; ADR-0016).

A subagent writes the result as JSON; `save_result` keeps it as the item's `result.json` only when it matches
`engine/schemas/result.schema.json` and every timestamp is within the video's duration. Otherwise nothing is kept,
the reason is recorded in the item (`rejected_reason`) and the item stays as it was: pending, or ready with its
previous result. Saving a result never touches the transcript or the metadata, so processing again does not
download anything (ENG-07). Contract: `docs/contracts/local-store.odcs.yaml`.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import cache
from pathlib import Path

from engine import store

SCHEMA_FILE = Path(__file__).resolve().parent / "schemas" / "result.schema.json"

# Results are dated in Argentina time (Joaquin, 2026-12-19). Argentina has no daylight saving time, so a fixed
# offset avoids needing the time-zone database (not bundled with Python on Windows).
ARGENTINA = timezone(timedelta(hours=-3), "ART")


def argentina_now() -> str:
    return datetime.now(ARGENTINA).isoformat(timespec="seconds")


@dataclass
class Outcome:
    accepted: bool
    reason: str | None = None  # in plain Spanish when not accepted


@cache
def result_schema() -> dict:
    return json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))


def _date_time_with_offset(value: object) -> bool:
    if not isinstance(value, str):
        return True
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


def _validator():
    import jsonschema

    formats = jsonschema.FormatChecker(formats=())
    formats.checks("date-time")(_date_time_with_offset)
    return jsonschema.Draft202012Validator(result_schema(), format_checker=formats)


def _where(path) -> str:
    return "/".join(str(p) for p in path) or "(raíz)"


def _timestamps(result: dict):
    """(where, second) of every timestamp of the result."""
    for i, fact in enumerate(result.get("facts") or []):
        yield f"facts/{i}", fact.get("t")
    for i, section in enumerate(result.get("sections") or []):
        yield f"sections/{i}", section.get("t")
    quality = result.get("quality") or {}
    for key in ("ads", "needs_image"):
        for i, moment in enumerate(quality.get(key) or []):
            yield f"quality/{key}/{i}", moment.get("t")


def check_result(result: object, *, duration: int) -> list[str]:
    """Why the result cannot be kept (in plain Spanish), or an empty list (ENG-05)."""
    problems = [f"{_where(e.absolute_path)}: {e.message}"
                for e in sorted(_validator().iter_errors(result), key=lambda e: list(map(str, e.absolute_path)))]
    if problems:
        return problems
    return [f"{where}: el segundo {t} está más allá de la duración del video ({duration} s)"
            for where, t in _timestamps(result) if isinstance(t, int) and t > duration]


def as_kept(result: object, written_at: str) -> object:
    """The result as the engine keeps it: dated by the engine, whatever date the subagent wrote (if any)."""
    if isinstance(result, dict):
        return {**result, "written_at": written_at}
    return result


def save_result(data_dir: Path, video_id: str, result: object, *, now: Callable[[], str] = argentina_now) -> Outcome:
    """Keeps `result` as the item's card or sheet, dated now, and makes it ready; or records why it was refused."""
    if not store.has_item(data_dir, video_id):
        return Outcome(False, f"el video {video_id} no está en el inbox")
    item = store.read_item(data_dir, video_id)
    if item["status"] == store.FAILED:
        return Outcome(False, f"el ítem falló ({item.get('reason')}); no se le guarda un resultado")

    folder = store.item_dir(data_dir, video_id)
    meta = json.loads((folder / store.METADATA_FILE).read_text(encoding="utf-8"))
    moment = now()
    result = as_kept(result, moment)
    problems = check_result(result, duration=meta["duration"])
    if problems:
        reason = "el resultado no se guardó: " + "; ".join(problems[:3]) + ("; …" if len(problems) > 3 else "")
        store.update_item(data_dir, video_id, rejected_reason=reason)
        return Outcome(False, reason)

    store.write_json(folder / store.RESULT_FILE, result)
    store.update_item(data_dir, video_id, status=store.READY, processed_at=moment, rejected_reason=None)
    return Outcome(True)
