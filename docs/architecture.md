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

**Tests:** pytest for the engine and viewer with invented fixtures (no network); Playwright for the viewer page.
Downloads and the subagents' writing are checked by Joaquin's runs, not in CI.

## Later: cloud app
Built from the `ping` template after the MVP (ADR-0015): Worker + D1 behind Cloudflare Access, PWA with the
Android share target, MCP connector (ADR-0002 to ADR-0013). Until then that code is `ping`'s, untouched; how the
engine talks to the cloud app is decided in its own ADR.
