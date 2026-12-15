"""Imports the transcripts the prototype (Ingest-AI) already downloaded, as pending items (ENG-09, ADR-0018).

Usage, from the repo root (run it by hand, once; running it again is safe):
    uv run engine/import_prototype.py <path to the prototype's folder>

For each `<prototype>/data/<video_id>/` with `metadata.json` and `transcript.md`, it copies both files into
`data/items/<video_id>/` and records the item as pending, imported from the prototype, added on the date the
prototype downloaded it. It asks YouTube nothing. A video already in the inbox is left untouched. A folder that
lacks what the cards need is not imported and is listed in the report with the reason. The prototype's results
(`ideas.json`, `news.json`) and raw captions are not imported. The prototype's folder is only read.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):  # run as a script: make `engine` importable from the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import store  # noqa: E402

# A transcript line that starts with a timestamp: "[01:02] …", "[1:02:03] …" or a chapter "## [00:00] …".
_TIMESTAMP_LINE = re.compile(r"^(?:## )?\[(?:\d+:)?\d{1,2}:\d{2}\]", re.MULTILINE)
_UPLOAD_DATE = re.compile(r"\d{8}")


@dataclass
class ImportReport:
    imported: list[str] = field(default_factory=list)
    already_present: list[str] = field(default_factory=list)
    rejected: list[tuple[str, str]] = field(default_factory=list)  # (folder name, reason in plain Spanish)


class NotAPrototypeFolder(Exception):
    pass


def import_prototype(prototype_dir: Path, data_dir: Path = store.DEFAULT_DATA_DIR) -> ImportReport:
    source_root = Path(prototype_dir) / "data"
    if not source_root.is_dir():
        raise NotAPrototypeFolder(
            f"No encontré la carpeta data/ del prototipo en {Path(prototype_dir)}: pasá la carpeta raíz de Ingest-AI.")

    report = ImportReport()
    items = store.items_dir(data_dir)
    items.mkdir(parents=True, exist_ok=True)

    for folder in sorted(p for p in source_root.iterdir() if p.is_dir()):
        if folder.name.startswith(("_", ".")):  # the prototype's run logs (`_runs/`) and hidden folders
            continue
        video_id = folder.name
        if not store.is_video_id(video_id):
            report.rejected.append((video_id, "el nombre de la carpeta no es un id de video de YouTube"))
            continue
        if store.has_item(data_dir, video_id):
            report.already_present.append(video_id)
            continue
        problem = check_folder(folder)
        if problem:
            report.rejected.append((video_id, problem))
            continue
        try:
            _copy_as_pending_item(folder, data_dir)
        except OSError as error:
            report.rejected.append((video_id, f"no se pudo copiar ({error})"))
            continue
        report.imported.append(video_id)
    return report


def check_folder(folder: Path) -> str | None:
    """Returns why the folder cannot be imported, or None when it has what the cards need (ADR-0018)."""
    metadata_path = folder / store.METADATA_FILE
    transcript_path = folder / store.TRANSCRIPT_FILE
    if not transcript_path.is_file():
        return f"falta {store.TRANSCRIPT_FILE} (el prototipo no pudo bajar sus subtítulos)"
    if not metadata_path.is_file():
        return f"falta {store.METADATA_FILE}"
    try:
        meta = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return f"{store.METADATA_FILE} no es JSON válido"
    if not isinstance(meta, dict):
        return f"{store.METADATA_FILE} no tiene el formato esperado"

    if meta.get("id") != folder.name:
        return f"el id de {store.METADATA_FILE} ({meta.get('id')!r}) no es el de la carpeta"
    for key, name in (("url", "link"), ("title", "título"), ("channel", "canal")):
        if not isinstance(meta.get(key), str) or not meta[key].strip():
            return f"a {store.METADATA_FILE} le falta el {name} ({key})"
    if not isinstance(meta.get("upload_date"), str) or not _UPLOAD_DATE.fullmatch(meta["upload_date"]):
        return f"a {store.METADATA_FILE} le falta la fecha de publicación (upload_date, AAAAMMDD)"
    duration = meta.get("duration")
    if isinstance(duration, bool) or not isinstance(duration, int) or duration <= 0:
        return f"a {store.METADATA_FILE} le falta la duración en segundos (duration)"

    try:
        transcript = transcript_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return f"{store.TRANSCRIPT_FILE} no es texto UTF-8"
    if not _TIMESTAMP_LINE.search(transcript):
        return f"{store.TRANSCRIPT_FILE} no tiene marcas de tiempo [mm:ss]"
    return None


def _copy_as_pending_item(folder: Path, data_dir: Path) -> None:
    """Builds the item in a temporary folder and moves it into place at the end, so a failure leaves nothing."""
    meta = json.loads((folder / store.METADATA_FILE).read_text(encoding="utf-8"))
    items = store.items_dir(data_dir)
    work = Path(tempfile.mkdtemp(prefix=".import-", dir=items))
    try:
        for name in (store.METADATA_FILE, store.TRANSCRIPT_FILE):
            shutil.copyfile(folder / name, work / name)
        store.write_json(work / store.ITEM_FILE, {
            "video_id": folder.name,
            "status": store.PENDING,
            "added_at": _added_at(meta),
            "origin": "prototype",
            "reason": None,
        })
        work.rename(store.item_dir(data_dir, folder.name))
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise


def _added_at(meta: dict) -> str:
    """The prototype's download date (`fetched_at`), so the viewer orders items by when they were captured."""
    fetched_at = meta.get("fetched_at")
    if isinstance(fetched_at, str):
        try:
            datetime.fromisoformat(fetched_at)
            return fetched_at
        except ValueError:
            pass
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def format_report(report: ImportReport) -> str:
    def count(n: int, one: str, many: str) -> str:
        return f"{n} {one if n == 1 else many}"

    lines = [
        "Importación desde el prototipo: "
        + ", ".join([
            count(len(report.imported), "importado", "importados"),
            count(len(report.already_present), "ya estaba", "ya estaban"),
            count(len(report.rejected), "no importado", "no importados"),
        ])
        + "."
    ]
    if report.imported:
        lines.append("Quedaron pendientes para /procesar: " + ", ".join(report.imported))
    if report.rejected:
        lines.append("No importados:")
        lines += [f"  - {name}: {reason}" for name, reason in report.rejected]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Importa las transcripciones que ya bajó el prototipo (Ingest-AI) como ítems pendientes.")
    parser.add_argument("prototype", type=Path, help="carpeta raíz del prototipo (la que tiene data/<video_id>/)")
    parser.add_argument("--data", type=Path, default=store.DEFAULT_DATA_DIR,
                        help="carpeta de datos local (por defecto data/ de este repo)")
    args = parser.parse_args(argv)
    try:
        report = import_prototype(args.prototype, args.data)
    except NotAPrototypeFolder as error:
        print(error, file=sys.stderr)
        return 2
    print(format_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
