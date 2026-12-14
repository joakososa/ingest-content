# Plan

Build order and status. Updated by Claude in every PR.

The code, specs and ADRs 0001–0014 come from the `ping` template; until the cloud stage, the Worker, PWA and notes
example are `ping`'s, untouched. First a **local MVP** (ADR-0015, Local MVP before the cloud app): see that videos
are processed and that the summaries are useful before building the cloud app.

| # | PR | Status |
| --- | --- | --- |
| 1 | SDD template (ADR-0014): `AGENTS.md` for this repo, this plan, ADR renames and index (same as `ping` #17) | Done (2026-12-13, #1) |
| 2 | MVP specs (`ENG-*` engine, `VIEW-*` local viewer), ADRs 0015–0017, `docs/architecture.md` | Done (2026-12-14, #2) |
| 2b | ENG-09 (import the prototype's transcripts) and ADR-0018 | In review |
| 3 | MVP engine: load a playlist, import from the prototype, transcripts, news cards and talk sheets, validation, report, `/procesar` | Next |
| 4 | MVP local viewer: News and Talks tabs, mark as seen, pending and failed | After 3 |
| 5 | Joaquin runs the MVP on his PC with a real playlist; prompts tuned with use | After 4 |
| 6 | Cloud app: rename `ping`, Cloudflare setup, capture, contracts (OpenAPI, ODCS), connector | After the MVP is validated |
