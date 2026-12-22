# Spec: From the PC to the cloud app (`SYNC`)

- Status: Agreed with Joaquin (2026-12-21); first delivery of the cloud app
- Decisions: ADR-0015 (Local MVP before the cloud app). How the engine sends the results goes in its own ADR
- Tests: recorded in `docs/tests/sync.md` (with the code)

The engine keeps running on Joaquin's PC (`docs/specs/engine.md`); the cloud app shows what it produced.

| Id | Requirement |
| --- | --- |
| SYNC-01 | What the engine processes on Joaquin's PC appears in the app without manual steps. Sending the same result again duplicates nothing. |
| SYNC-02 | The cards and sheets processed before the app existed are also in it, and the ones already marked as seen in the local viewer arrive as seen. Transcripts stay on the PC: they are never sent. |
