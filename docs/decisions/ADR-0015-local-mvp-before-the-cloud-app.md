# ADR-0015: Local MVP before the cloud app

- Status: Accepted (2026-12-13)
- Date: 2026-12-11

## Context
The handoff (`joakososa/ingest-ai`, PDR-014 and `handoff/ingest-ai-cloud/`) planned the cloud app first: capture
from Android's share sheet into a PWA, items in D1, an engine on Joaquin's PC that uploads its results through the
connector. The `ping` template makes that chain cheap to build. But the doubt is not the chain: it is whether the
processing works on real videos and whether the summaries are useful to Joaquin. Sharing from Android is nice to
have, not a need (Joaquin, 2026-12-11).

## Decision
- First a **local MVP** on Joaquin's PC: the engine (`docs/specs/engine.md`, ADR-0016) and a local viewer
  (`docs/specs/viewer.md`, ADR-0017). Its only source is a YouTube playlist, loaded a few videos per run from the
  last to the first, so YouTube does not block the PC.
- The cloud app (capture, Android share, D1, connector, PWA) is built only after Joaquin has used the MVP and the
  summaries are good. Until then the Worker, PWA, notes example and their specs stay as they came from `ping`,
  untouched; the repo is not renamed and nothing is set up in Cloudflare.
- No automatic expiry of items, in the MVP or later (Joaquin, 2026-12-11).

## Consequences
- The prompts can be tuned on real videos before anything depends on their output shape.
- The engine is written so the cloud app can reuse it: only where items come from and where results go change.
  How the engine talks to the cloud app (MCP connector or an HTTP token) is decided then, in its own ADR.
- Until the cloud app exists, Ingest is only usable on Joaquin's PC.
