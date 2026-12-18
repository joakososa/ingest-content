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
| 3a | MVP engine, base: `engine/` with `uv` and pytest in CI, the local item store, import from the prototype (ENG-09, ENG-08) | Done (2026-12-15, #4) |  |
| 3b | Contract of the local item store (`docs/contracts/local-store.odcs.yaml`, ODCS) with its contract test | Done (2026-12-18, #5) |  |
| 3c | MVP engine: load a playlist and keep its progress, download transcripts and metadata with `yt-dlp` (ENG-01, ENG-02, ENG-06 failures) | Done (2026-12-18, #7); tried on Joaquin's PC the same day |  |
| 3c-fix | Fixes from that first run on Windows: a folder held by Windows no longer stops the run (ENG-06); two tests pass on Windows paths | Done (2026-12-18, #8) |  |
| 3c-fix2 | When YouTube does not say the video's language, the subtitles uploaded by the creator are used (one track; among several, the title's language, else English, else the first) (Joaquin, 2026-12-18) | Done (2026-12-18, #9; became ENG-10 in #10) |  |
| 3d | MVP engine: result schemas and validator, statuses, processing again, final report (ENG-04 shape, ENG-05, ENG-06 report, ENG-07); the result file added to the contract (1.2.0) | In review (#12) | 3c (done); the store contract (3b, done) |
| 3e | MVP engine: prompts for news and talks, `/procesar` command (ENG-03, ENG-04) | Not started | 3d: `/procesar` runs its validator and statuses. The prompts can be drafted from ENG-04 (shape of the card or sheet) while 3d is open |
| 4 | MVP local viewer: News and Talks tabs, mark as seen, pending and failed; the seen state added to the contract | Not started | 3d: the result file in the contract. The pending and failed list (VIEW-06) needs only 3b and 3c, so it can start now |
| 5 | Joaquin runs the MVP on his PC with a real playlist; prompts tuned with use | Not started | 3e and 4; Joaquin's PC |
| 6 | Cloud app: rename `ping`, Cloudflare setup, capture, contracts (OpenAPI, ODCS), connector | Not started | 5: the MVP validated (ADR-0015) |

**Parallel work:** 3e and 4 can run at the same time once 3d is merged, and parts of them earlier: the prompts of
3e while 3d is open, and the viewer's page with the pending and failed list (VIEW-06) now. They must not share:
- the store contract (`docs/contracts/local-store.odcs.yaml`): 3d adds the result file and 4 the seen state, so
  only one open PR changes it at a time, and the second bumps the version after merging `main`;
- `engine/`: 3d and 3e both change it; 4 lives in `viewer/` and only reads the store (plus its seen state).

Row 5 runs on Joaquin's PC: nothing else runs scripts there at the same time.
