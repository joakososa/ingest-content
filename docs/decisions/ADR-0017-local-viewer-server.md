# ADR-0017: Local viewer: a small local server

- Status: Accepted (2026-12-13)
- Date: 2026-12-11

## Context
The viewer (`docs/specs/viewer.md`) shows the cards and sheets and keeps which items Joaquin marked as seen. A
static HTML file could keep that state only in one browser's storage. Joaquin chose a local server that keeps it
in a file (2026-12-11), so it survives other browsers and reprocessing (VIEW-05).

## Decision
- A small HTTP server in Python using **only the standard library** (`http.server`), in `viewer/`, started with one
  command (`uv run viewer/serve.py`). It listens **only on `127.0.0.1`** (port 8765 by default, configurable), so
  nothing on the network can reach it.
- It serves one page in plain HTML/CSS/JS (no framework, no build step, as ADR-0003 for the PWA) and a small JSON
  API on the same origin: list the items with their cards, sheets and status; mark or unmark an item as seen.
- It reads what the engine wrote in `data/` and writes the seen state to its own file in `data/`, separate from
  the results, so processing an item again keeps it (ENG-07). Writes replace the file atomically.
- UI text in Spanish (ADR-0010), readable in light and dark mode.
- **Tests:** pytest for the server's API with invented data; the page with Playwright (ADR-0011) against the
  server started on invented data, in CI.

## Consequences
- Nothing to install beyond Python and `uv`; the page works offline.
- The viewer is only usable on the PC where the data is. Reading on the phone comes with the cloud app.
- No authentication: the server trusts whoever can reach `127.0.0.1` on that PC.
