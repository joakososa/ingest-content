"""Starts the local viewer (viewer/serve.py) for the browser tests, on a fresh folder of invented items.

Run by Playwright (playwright.config.ts, project "viewer"): `uv run e2e/start-viewer.py`. Every item is invented
(engine/tests/conftest.py); nothing is read from the real `data/`.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.tests.conftest import invented_news_result, invented_talk_result  # noqa: E402
from viewer import serve  # noqa: E402
from viewer.tests.conftest import add_item  # noqa: E402
from engine import store  # noqa: E402

PORT = 8766


def talk_with_a_longer_version() -> dict:
    """A sheet as kept before talk-v3: its first section has a longer version, which the page must not show."""
    result = invented_talk_result(speakers=["Oradora Inventada", "Orador Inventado"], talk_type="interview")
    result["sections"][0]["long"] = "Un párrafo más largo, con más."
    return result


def invented_inbox(data_dir: Path) -> None:
    add_item(data_dir, "noticia1xxx", added_at="2026-12-05T10:00:00+00:00", title="Noticia inventada más nueva",
             result=invented_news_result(summary="Un resumen inventado de la noticia nueva. Tiene dos oraciones.",
                                         facts=[{"t": 0, "text": "Un hecho inventado con un número: 42."},
                                                {"t": 61, "text": "Otro hecho inventado."}]))
    add_item(data_dir, "noticia2xxx", added_at="2026-12-01T10:00:00+00:00", title="Noticia vieja <b>sin marcado</b>",
             result=invented_news_result())
    add_item(data_dir, "marcar00001", added_at="2026-11-30T10:00:00+00:00", title="Noticia para marcar como vista",
             result=invented_news_result())
    add_item(data_dir, "visto000001", added_at="2026-11-29T10:00:00+00:00", title="Noticia ya vista",
             result=invented_news_result())
    serve.write_seen(data_dir, "visto000001", True, now="2026-12-06T10:00:00+00:00")
    add_item(data_dir, "charla1xxxx", added_at="2026-12-02T10:00:00+00:00", title="Charla inventada",
             result=talk_with_a_longer_version())
    add_item(data_dir, "pendiente01", added_at="2026-12-04T10:00:00+00:00", title="Video pendiente inventado")
    store.update_item(data_dir, "pendiente01", rejected_reason="el resultado no se guardó: falta el resumen")
    add_item(data_dir, "fallido0001", added_at="2026-12-03T10:00:00+00:00", status=store.FAILED,
             reason="el video es privado")


def main() -> None:
    data_dir = Path(tempfile.mkdtemp(prefix="ingest-viewer-e2e-")) / "data"
    invented_inbox(data_dir)
    server = serve.make_server(data_dir, port=PORT)
    print(f"viewer for the browser tests on http://127.0.0.1:{PORT} ({data_dir})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
