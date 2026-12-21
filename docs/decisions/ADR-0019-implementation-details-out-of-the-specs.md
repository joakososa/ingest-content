# ADR-0019: Implementation details out of the specs

- Status: Accepted (2026-12-21)
- Date: 2026-12-21
- Origin: `ping`'s ADR-0015 (accepted 2026-12-14), brought here with the next free number

## Context
ADR-0014 (Working method from the SDD template: `AGENTS.md`, functional specs, contracts) decided that specs hold
only functional requirements and that implementation details go in ADRs and contracts. The four specs this repo
inherited from the `ping` template were written before that and mixed both: header names, HTTP status codes, a D1
batch, the MCP transport, the web manifest. `ping` rewrote them after this repo was created from it. Joaquin asked to
bring that version here (2026-12-21), so the cloud stage starts from specs that show the rule. The specs written in
this repo (`engine`, `viewer`) are not part of this change.

## Decision
- The specs `access`, `notes`, `mcp` and `pwa` are rewritten in functional terms. **Every requirement keeps its id
  and its behavior**; only the wording changes, so the tests and `docs/tests/` still apply unchanged.
- Each detail that left a spec lives in one of these places:

| Detail removed from a spec | Where it is now |
| --- | --- |
| Status codes and JSON bodies of every answer (401, 403, 500, 404, 201, 200, 409, 400, 405), `{ error }` and `{ error, current }` | `docs/contracts/openapi.yaml` |
| `Cache-Control: no-store` on every answer | `docs/contracts/openapi.yaml`; ADR-0004 |
| The session is the `Cf-Access-Jwt-Assertion` JWT; signature against the team's keys, issuer `https://<TEAM_DOMAIN>`, audience `POLICY_AUD`, email `ALLOWED_EMAIL`; fail closed on missing or placeholder values (`CHANGE-ME`) | ADR-0004 |
| Endpoints and field names of notes (`POST /api/notes`, `PATCH /api/notes/:id`, `version`, `deletedAt`…) | `docs/contracts/openapi.yaml`; ADR-0005, ADR-0007 |
| Audit log table, actor values, whole row as JSON before and after, written in one D1 batch only if the write changed a row | `docs/contracts/database.odcs.yaml`; ADR-0006 |
| MCP at `POST /mcp`, Streamable HTTP, stateless, plain JSON, no `Mcp-Session-Id`; `GET` and `DELETE` answer 405 | ADR-0013; `docs/contracts/openapi.yaml` |
| Tool errors (invalid input, refused creation) are tool results with `isError: true`, not JSON-RPC errors; an unknown tool is a JSON-RPC error | **This ADR** (it was only in the MCP spec) and the `/mcp` description in `docs/contracts/openapi.yaml` |
| Installable PWA: a web manifest with name, icons and `display: standalone`, plus a service worker | **This ADR** (it was only in the PWA spec) |
| The service worker never stores `/api/*` answers; API calls send the `version` read and treat 409 as "changed meanwhile" | ADR-0009; ADR-0005 |

- From now on, a spec of this repo says what the system does; how is in ADRs and
  contracts, which the spec links in its header.

## Consequences
- Specs are shorter and readable without knowing the stack; reviewing a requirement no longer needs to know HTTP.
- To know the exact status or header of an answer, read the contract; the contract tests keep it true.
- `docs/tests/` keeps describing tests concretely (headers, statuses): it documents tests, not requirements.
