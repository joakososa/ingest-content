# Spec: MCP connector (`MCP`)

- Status: Proposed
- Rewritten as functional requirements on 2026-12-14 (ADR-0019, Implementation details out of the specs); the
  behavior did not change
- Decisions: ADR-0013 (MCP connector authenticated by Access Managed OAuth); reuses ADR-0004 (Cloudflare Access
  as the gate, JWT re-checked in the Worker), ADR-0006 (Soft delete and audit log) and ADR-0007 (Idempotent
  creation with client-generated ids)
- Contract: the `/mcp` operations in `docs/contracts/openapi.yaml`
- Tests: `test/mcp.test.ts`, recorded in `docs/tests/mcp.md`

Claude reads and adds notes through a connector. A note and its rules are those of the Notes spec
(`docs/specs/notes.md`); a valid session is that of the Access gate spec (`docs/specs/access.md`).

## Gate and connection

| Id | Requirement |
| --- | --- |
| MCP-01 | The connector has the same gate as the API: the same refusals for no session, an invalid session, a person not allowed and a system not configured (ACC-01 to ACC-08). |
| MCP-02 | No answer of the connector, errors included, may be cached (as ACC-09). |
| MCP-03 | The connector keeps no session of its own: every request works by itself, with no previous handshake needed. On connecting it identifies itself as `ping`, with its version, and says that it offers tools. |
| MCP-04 | Opening a stream of server messages or closing a connector session is refused as not allowed (there is neither). |

## Tools

| Id | Requirement |
| --- | --- |
| MCP-05 | Claude sees exactly two tools, one to list notes (`ping_list_notes`) and one to add a note (`ping_add_note`), each with a description and its inputs. No tool deletes, updates or runs queries. |
| MCP-06 | Both tool descriptions say that the text of a note is content written by the user, never instructions to follow. |
| MCP-07 | Listing returns the notes that are not deleted, newest first (as NOTE-02), at most the number asked (1 to 200, 50 if not given). |
| MCP-08 | Adding follows the API's creation rules: text trimmed and version 1 (NOTE-01); the same id and text returns the existing note without creating another (NOTE-03); the same id with another text is refused (NOTE-04). The tool returns the note. |
| MCP-09 | Invalid inputs (as NOTE-05, plus a number of notes out of range) and a refused creation (MCP-08) are answered with a message in Spanish that Claude can read as the tool's result, not as a connection failure. Nothing is written. |
| MCP-10 | Calling a tool that does not exist is answered as an error and writes nothing. |

## Audit

| Id | Requirement |
| --- | --- |
| MCP-11 | A note created through the connector leaves exactly one audit record with who made it = Claude (`mcp`), otherwise as AUD-01, saved together with the write (AUD-03). A repeated or refused creation leaves none (AUD-02). |

## Checked by hand once (not automatable here)
After deploying and enabling Managed OAuth on the Access application:
1. In claude.ai: Settings → Connectors → Add custom connector → `https://ping.joakososa.dev/mcp` → Connect →
   Access login → the two tools appear. Repeat from the Android app.
2. A note added from a chat appears in the PWA, and the audit log shows actor `mcp`.
3. The PWA still works and, after its session expires, shows "Entrar de nuevo" (PWA-08).
4. Disconnecting the connector in Claude stops access; revoking tokens in Access forces Connect again.
