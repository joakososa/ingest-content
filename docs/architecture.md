# Architecture

How `ingest-content` is built. Decisions: [`decisions/README.md`](decisions/README.md). What it does:
[`specs/`](specs/).

## Now: local MVP (ADR-0015)

Everything runs on Joaquin's PC. Only YouTube is reached over the network.

```
Joaquin ──"/procesar"──▶ Claude Code (main agent, his subscription)
                           ├─ engine/*.py  load playlist, download transcripts (yt-dlp), validate, record status
                           │                └──▶ data/items/<video_id>/  metadata, transcript, result, status
                           ├─ decides news or talk (asks Joaquin when unclear)
                           └─ one Sonnet subagent per item ──▶ result JSON (engine/prompts/, engine/schemas/)

browser ──▶ viewer/serve.py (127.0.0.1) ──reads──▶ data/items/…   ──writes──▶ data/ seen state
```

| Part | Where it runs | Deterministic | Code | Decisions |
| --- | --- | --- | --- | --- |
| Load a playlist, keep its progress | PC, Python | Yes | `engine/` | ADR-0016 |
| Download transcript and metadata | PC, Python + yt-dlp (YouTube blocks cloud IPs) | Yes | `engine/` | ADR-0016 |
| Import transcripts already downloaded by the prototype | PC, Python | Yes | `engine/import_prototype.py` | ADR-0018 |
| Decide news or talk, and the talk type | PC, Claude Code main agent | No | `.claude/commands/procesar.md` | ADR-0016 |
| Write the news card or talk sheet | PC, one Sonnet subagent per item | No | `engine/prompts/` | ADR-0016 |
| Validate shape and timestamps, record status and failures | PC, Python | Yes | `engine/`, `engine/schemas/` | ADR-0016 |
| Show cards and sheets, keep the seen state | PC, Python standard-library server on `127.0.0.1` + plain HTML/JS page | Yes | `viewer/` | ADR-0017 |

`data/` is ignored by git: captured content never enters this public repo (ENG-08, `AGENTS.md`).

**Contract:** the item store in `data/items/` is the MVP's database, and the interface between the engine and the
viewer. What each file of an item holds and its rules are in
[`contracts/local-store.odcs.yaml`](contracts/local-store.odcs.yaml) (ODCS, ADR-0014); a contract test checks the
engine against it.

**Tests:** pytest for the engine and viewer with invented fixtures (no network), including the contract test;
Playwright for the viewer page.
Downloads and the subagents' writing are checked by Joaquin's runs, not in CI.

## Next: cloud app, first delivery (reading)

Being built; `docs/PLAN.md` has the status. The engine stays on Joaquin's PC and the app shows what it produced.

```
PC:  /procesar ──▶ engine (as above) ──▶ data/items/…
                                            └─ sending script ──HTTPS, OAuth──┐
                                                                               ▼
phone / PC browser ──PWA, Access login──▶ Cloudflare Access ──signed JWT──▶ Worker (ingest.joakososa.dev) ──▶ D1
                                                                               ├─ /api/sync/*   writes items
                                                                               └─ /api/*        reads; writes reading state
```

| Part | Where it runs | Decisions |
| --- | --- | --- |
| Gate: login of the browser and of the sending script | Cloudflare Access, re-checked in the Worker | ADR-0004, ADR-0020 |
| API and database | Worker (TypeScript, Hono) + D1 | ADR-0003, ADR-0006, ADR-0021 |
| Reading page: Noticias, Charlas, Para ver | PWA, plain HTML/JS | ADR-0003, ADR-0009 |
| Sending the results | PC, Python, at the end of `/procesar` | ADR-0020 |
| Deploy | Workers Builds, on merge to `main` | ADR-0008 |

There is no MCP connector (ADR-0022).

**Contracts:** [`contracts/openapi.yaml`](contracts/openapi.yaml) (HTTP API) and
[`contracts/database.odcs.yaml`](contracts/database.odcs.yaml) (D1), each checked by a contract test
(`test/contract-*.test.ts`).

## Next: cloud app, second delivery (capture)

Being built (ADR-0023, How a shared video gets in). Sharing only saves the video; the engine asks for it later.

```
phone: YouTube ──Share──▶ PWA (queue on the device) ──▶ /api/captures ──▶ D1 `captures`
PC:    /procesar ──asks──▶ /api/sync/captures ──▶ downloads and processes ──▶ /api/sync/items (ready)
                                                                         └──▶ /api/sync/captures/{id}/failure
```
