# Decisions (ADRs)

One file per decision: `ADR-NNNN-<title>.md`. Status starts as **Proposed**; Joaquin approves it → **Accepted
(date)**. An accepted ADR is never deleted or edited; only a line under its status is added (`Superseded by …` or
`Amended by …`). Rules: ADR-0001, as amended by ADR-0014.

| ADR | Status | Decides |
| --- | --- | --- |
| [0001](ADR-0001-record-decisions-as-adrs.md) | Accepted (2026-11-26); amended by 0014 | Decisions are recorded as ADRs; accepted ADRs are immutable except for supersede notes |
| [0002](ADR-0002-one-repo-per-system-ping-as-template.md) | Accepted (2026-11-26) | One repo per system; `ping` is the template; `src/core/` is copied, not shared as a package |
| [0003](ADR-0003-stack.md) | Accepted (2026-11-26) | Cloudflare Workers + D1, TypeScript, Hono, Vitest in the Workers runtime; plain HTML/JS PWA |
| [0004](ADR-0004-access-gate-and-jwt-recheck.md) | Accepted (2026-11-26) | Cloudflare Access gates every system; the Worker re-verifies the JWT, checks one allowed email and fails closed |
| [0005](ADR-0005-optimistic-concurrency-with-version.md) | Accepted (2026-11-26); amended by 0021 | Writes carry the integer `version` they read; stale writes get 409, never overwrite |
| [0006](ADR-0006-soft-delete-and-audit-log.md) | Accepted (2026-11-26) | No hard deletes; every write is audited in `audit_log` in the same transaction |
| [0007](ADR-0007-idempotent-create-with-client-ids.md) | Accepted (2026-11-26) | Clients generate UUIDs, so offline retries never duplicate |
| [0008](ADR-0008-deploy-with-workers-builds.md) | Accepted (2026-11-26) | Deploy on merge with Workers Builds; no Cloudflare token in GitHub; workers.dev and previews off |
| [0009](ADR-0009-pwa-refresh-on-focus.md) | Accepted (2026-11-26) | PWA refreshes on open/focus (not live); cached shell; offline queue for creations |
| [0010](ADR-0010-english-names.md) | Accepted (2026-11-26) | Code, API, database and docs in English; only the UI text is in Spanish |
| [0011](ADR-0011-browser-tests-with-playwright.md) | Accepted (2026-11-29) | PWA requirements tested with Playwright in CI against a test-only Worker that plays Access |
| [0012](ADR-0012-secret-scan-with-gitleaks.md) | Accepted (2026-11-29) | Every repo from the template scans its whole git history with a pinned gitleaks on every push |
| [0013](ADR-0013-mcp-connector-with-access-managed-oauth.md) | Accepted (2026-11-29); amended by 0022 | MCP connector at stateless `POST /mcp`, authenticated by Access Managed OAuth on the same Access app; the Worker re-checks the same JWT |
| [0014](ADR-0014-sdd-working-template.md) | Accepted (2026-12-13) | `AGENTS.md` from Joaquin's SDD template; specs are functional only, implementation goes in ADRs; OpenAPI and ODCS contracts with contract tests; plan and architecture in their own files |
| [0015](ADR-0015-local-mvp-before-the-cloud-app.md) | Accepted (2026-12-13) | Local MVP (engine + viewer on Joaquin's PC, one YouTube playlist) before the cloud app; no automatic expiry |
| [0016](ADR-0016-engine-claude-code-and-python.md) | Accepted (2026-12-13) | Engine: Claude Code with Joaquin's subscription, a Sonnet subagent per item; deterministic steps in Python scripts (`uv`, `yt-dlp`); JSON results validated by schema; data in ignored `data/` |
| [0017](ADR-0017-local-viewer-server.md) | Accepted (2026-12-13) | Local viewer: Python standard-library server on `127.0.0.1`, plain HTML/JS page, seen state in a file in `data/` |
| [0018](ADR-0018-import-prototype-transcripts.md) | Accepted (2026-12-14) | Import the prototype's transcripts and metadata (one script, path as argument) as pending items, so the first run asks YouTube nothing; its results are not imported |
| [0019](ADR-0019-implementation-details-out-of-the-specs.md) | Accepted (2026-12-21) | The template's specs (`access`, `notes`, `mcp`, `pwa`) rewritten as functional requirements, from `ping`'s ADR-0015 (same ids and behavior); where each removed implementation detail lives now (contracts, ADRs) |
| [0020](ADR-0020-engine-sends-results-with-managed-oauth.md) | Accepted (2026-12-22) | The engine sends its results to the app with Access Managed OAuth (browser login every 30 days, permission in the Windows Credential Manager, no fixed key); only what the app is missing, never transcripts |
| [0021](ADR-0021-reading-state-apart-from-the-content.md) | Accepted (2026-12-22) | Joaquin's reading state lives apart from the content; progress is the second of the video read up to; kept sections are stored by second; these writes carry no `version` |
| [0022](ADR-0022-no-mcp-connector-in-the-first-delivery.md) | Accepted (2026-12-22) | No MCP connector nor notes example in this app for now |
| [0023](ADR-0023-how-a-shared-video-gets-in.md) | Accepted (2026-12-22) | A video shared from Android is queued on the device first, kept in its own `captures` table, and fetched by the engine at the start of `/procesar` with the login of 0020 |
