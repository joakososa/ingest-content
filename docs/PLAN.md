# Plan

Build order and status. Updated by Claude in every PR.

The code, specs and ADRs 0001–0014 come from the `ping` template; until the cloud stage, the Worker, PWA and notes
example are `ping`'s, untouched. First a **local MVP** (ADR-0015, Local MVP before the cloud app): see that videos
are processed and that the summaries are useful before building the cloud app.

| # | PR | Status | Depends on |
| --- | --- | --- | --- |
| 1 | SDD template (ADR-0014): `AGENTS.md` for this repo, this plan, ADR renames and index (same as `ping` #17) | Done (2026-12-13, #1) |  |
| 2 | MVP specs (`ENG-*` engine, `VIEW-*` local viewer), ADRs 0015–0017, `docs/architecture.md` | Done (2026-12-14, #2) |  |
| 2b | ENG-09 (import the prototype's transcripts) and ADR-0018 | Done (2026-12-14, #3) |  |
| 2c | Contracts of the template's Worker, from `ping` #18: OpenAPI for the API and ODCS for the database, with contract tests (replace `docs/api.md` and `docs/db-schema.md`) | In review | — |
| 2d | Template specs (`ACC`, `MCP`, `NOTE`/`AUD`, `PWA`) as functional requirements, from `ping` #19, with their ADR | Not started | 2c (same docs, same branch) |
| 3a | MVP engine, base: `engine/` with `uv` and pytest in CI, the local item store, import from the prototype (ENG-09, ENG-08) | Done (2026-12-15, #4) |  |
| 3b | Contract of the local item store (`docs/contracts/local-store.odcs.yaml`, ODCS) with its contract test | Done (2026-12-18, #5) |  |
| 3c | MVP engine: load a playlist and keep its progress, download transcripts and metadata with `yt-dlp` (ENG-01, ENG-02, ENG-06 failures) | Done (2026-12-18, #7); tried on Joaquin's PC the same day |  |
| 3c-fix | Fixes from that first run on Windows: a folder held by Windows no longer stops the run (ENG-06); two tests pass on Windows paths | Done (2026-12-18, #8) |  |
| 3c-fix2 | When YouTube does not say the video's language, the subtitles uploaded by the creator are used (one track; among several, the title's language, else English, else the first) (Joaquin, 2026-12-18) | Done (2026-12-18, #9; became ENG-10 in #10) |  |
| 3d | MVP engine: result schemas and validator, statuses, processing again, final report (ENG-04 shape, ENG-05, ENG-06 report, ENG-07); the result file added to the contract (1.2.0) | Done (2026-12-18, #12) |  |
| 3e | MVP engine: prompts for news and talks, `/procesar` command (ENG-03, ENG-04) | Done (2026-12-18, #13) |  |
| 4 | MVP local viewer: News and Talks tabs, mark as seen, pending and failed (VIEW-01 to VIEW-06); the seen state added to the contract (1.3.0, `data/seen.json`) | Done (2026-12-19, #14) | 3d (done) |
| 5 | Joaquin runs the MVP on his PC with a real playlist; prompts tuned with use | In progress: the whole playlist processed 2026-12-19 (47 ready, 1 without subtitles); Joaquin finds the summaries useful (2026-12-21). Fixes from use: #15, #16, prompts v2 (#17), prompts v3 (`news-v3`, `talk-v3`) in review. Left: the validator checking the length of the versions (to agree) | 3e and 4 (done); Joaquin's PC |
| 6 | Cloud app: rename `ping`, Cloudflare setup, capture, contracts (OpenAPI, ODCS), connector | Requirements proposed in the chat (2026-12-21), waiting for Joaquin | Joaquin's OK on the requirements; the MVP validated (ADR-0015), done 2026-12-21 |

**Parallel work:** rows 5 and 6 can run at the same time: 5 touches `engine/` and `/procesar`, 6 the Worker and the
PWA. They share the result's shape (`docs/contracts/local-store.odcs.yaml`), so a change to it is agreed first.

Row 5 runs on Joaquin's PC: nothing else runs scripts there at the same time.
