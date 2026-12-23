# Plan

Build order and status. Updated by Claude in every PR.

The code, specs and ADRs 0001–0014 come from the `ping` template; its notes example is
gone (row 6e2). First a **local MVP** (ADR-0015, Local MVP before the cloud app): see that videos
are processed and that the summaries are useful before building the cloud app.

| # | PR | Status | Depends on |
| --- | --- | --- | --- |
| 1 | SDD template (ADR-0014): `AGENTS.md` for this repo, this plan, ADR renames and index (same as `ping` #17) | Done (2026-12-13, #1) |  |
| 2 | MVP specs (`ENG-*` engine, `VIEW-*` local viewer), ADRs 0015–0017, `docs/architecture.md` | Done (2026-12-14, #2) |  |
| 2b | ENG-09 (import the prototype's transcripts) and ADR-0018 | Done (2026-12-14, #3) |  |
| 2c | Contracts of the template's Worker, from `ping` #18: OpenAPI for the API and ODCS for the database, with contract tests (replace `docs/api.md` and `docs/db-schema.md`) | Done (2026-12-21, #18) |  |
| 2d | Template specs (`ACC`, `MCP`, `NOTE`/`AUD`, `PWA`) as functional requirements, from `ping` #19 (ADR-0019) | Done (2026-12-22, #20) |  |
| 3a | MVP engine, base: `engine/` with `uv` and pytest in CI, the local item store, import from the prototype (ENG-09, ENG-08) | Done (2026-12-15, #4) |  |
| 3b | Contract of the local item store (`docs/contracts/local-store.odcs.yaml`, ODCS) with its contract test | Done (2026-12-18, #5) |  |
| 3c | MVP engine: load a playlist and keep its progress, download transcripts and metadata with `yt-dlp` (ENG-01, ENG-02, ENG-06 failures) | Done (2026-12-18, #7); tried on Joaquin's PC the same day |  |
| 3c-fix | Fixes from that first run on Windows: a folder held by Windows no longer stops the run (ENG-06); two tests pass on Windows paths | Done (2026-12-18, #8) |  |
| 3c-fix2 | When YouTube does not say the video's language, the subtitles uploaded by the creator are used (one track; among several, the title's language, else English, else the first) (Joaquin, 2026-12-18) | Done (2026-12-18, #9; became ENG-10 in #10) |  |
| 3d | MVP engine: result schemas and validator, statuses, processing again, final report (ENG-04 shape, ENG-05, ENG-06 report, ENG-07); the result file added to the contract (1.2.0) | Done (2026-12-18, #12) |  |
| 3e | MVP engine: prompts for news and talks, `/procesar` command (ENG-03, ENG-04) | Done (2026-12-18, #13) |  |
| 4 | MVP local viewer: News and Talks tabs, mark as seen, pending and failed (VIEW-01 to VIEW-06); the seen state added to the contract (1.3.0, `data/seen.json`) | Done (2026-12-19, #14) | 3d (done) |
| 5 | Joaquin runs the MVP on his PC with a real playlist; prompts tuned with use | Done (2026-12-22): the whole playlist processed (47 ready, 1 without subtitles); Joaquin finds the summaries useful (2026-12-21). Fixes from use: #15, #16, prompts v2 (#17), prompts v3 and no longer version in the sheets (contract 1.4.0, #19) | 3e and 4 (done) |
| 6a | Cloud app, first delivery (reading): specs `TALK`, `NEWS`, `SYNC` | Done (2026-12-22, #21) |  |
| 6b | Design of the first delivery: ADRs 0020 (the engine sends results with OAuth), 0021 (reading state), 0022 (no MCP connector), draft contracts in `docs/contracts/app/`, architecture | Done (2026-12-22, #22) |  |
| 6c | Worker and PWA: rename `ping` to `ingest-content` (`ingest.joakososa.dev`), remove the MCP connector | Done (2026-12-22, #23) |  |
| 6d | API and database: items, reading state, kept sections, record of changes (`TALK`, `NEWS`, `SYNC`, `LOG`) | Done (2026-12-22, #24) |  |
| 6e | PWA: Noticias, Charlas one section at a time, Para ver (`TALK`, `NEWS`, `PWA`) | Done (2026-12-22, #26) |  |
| 6e2 | The notes example goes: its API, table, spec and contracts | Done (2026-12-22, #29) | — |
| 6f | Engine: script that sends the results (`engine/send.py`, `SYNC`) | Done (2026-12-22, #25) |  |
| 6g | Cloudflare setup: database, Worker, address, Access application with Managed OAuth, secrets | In progress: database and Access first | Connecting the deploy waits for 6e2 merged (so the notes table is never created); steps only Joaquin can do |
| 6h | First upload from Joaquin's PC: check the real login (docs/tests/sync.md), then add the sending step at the end of `/procesar` (SYNC-01) | Not started | 6f, 6g; Joaquin's PC |
| 7a | Second delivery (capture): spec `CAP` and ADR-0023 (how a shared video gets in) | Done (2026-12-22, #28) |  |
| 7b | API and database: shared videos that wait, fail, or are removed (`CAP`, `LOG`) | Done (2026-12-22, #30) | 6e2 (same API files and contracts) |
| 7c | Engine: `/procesar` takes the videos waiting in the app and reports the ones that fail (CAP-06) | Done (2026-12-22, #31) | 7b (its contract) |
| 7d | PWA: Android's share menu, queue on the device, list of waiting and failed videos (CAP-01 to CAP-05) | In review | 7b (its contract) |
| 7e | Try it with Joaquin's phone and PC: what YouTube sends when sharing, sharing with the session expired | Not started | 7c, 7d, 6h; his phone and PC |

**Parallel work:** 6e2 goes first, because 7b uses the same API files and contracts; the first steps of 6g go beside
them. After 7b, 7c (Python) and 7d (the page) can run at the same time: they share only the contract of the API. 6g, 6h
and 7e need Joaquin and his PC: nothing else runs scripts there at the same time.
