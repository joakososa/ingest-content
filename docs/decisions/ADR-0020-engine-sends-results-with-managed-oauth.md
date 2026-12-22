# ADR-0020: The engine sends its results with Access Managed OAuth

- Status: Accepted (2026-12-22)
- Date: 2026-12-22

## Context
The engine runs on Joaquin's PC and the cloud app must show what it produced without manual steps (`SYNC-01`, what
the engine processes appears in the app and sending it twice duplicates nothing). So a script has to write to an API
that is behind Cloudflare Access (ADR-0004, Cloudflare Access as the gate, JWT re-checked in the Worker). Options:

- **A. Access service token:** a client id and secret stored on the PC. Works unattended, but it is a long-lived key,
  and Joaquin does not want fixed keys on his computer (2026-12-22).
- **B. Managed OAuth:** Joaquin logs in once in the browser and the script gets a permission that expires. ADR-0013
  (MCP connector authenticated by Access Managed OAuth) already uses it for Claude's connector in `ping`, and
  Cloudflare documents it for command-line tools and scripts.
- **C. Through an MCP connector:** Claude would have to write every sheet again, whole, as a tool's input. It costs
  tokens and can alter the text.

Joaquin chose B (2026-12-22).

## Decision
**Login**
- **Managed OAuth** is on in the app's Access application, with dynamic client registration and **loopback clients**
  (`127.0.0.1`) allowed. The `claude.ai` redirect addresses are not added (ADR-0022, No MCP connector in the first
  delivery). Access token 15 minutes; grant 30 days, like the browser session.
- The script uses the authorization code flow with PKCE: it opens the browser, Joaquin logs in through Access, and
  the answer comes back to a temporary server on `127.0.0.1`.
- Only the client id and the refresh token are kept, in the **Windows Credential Manager** (Python's `keyring`).
  Never in a file, never printed. The access token lives in memory.
- When the grant expires the script opens the browser again. If nobody logs in within a few minutes, it ends saying
  how many results were not sent; they stay on the PC and go in the next run. Not sending never undoes nor stops the
  processing.
- **The Worker does not change its trust model:** Access forwards the same signed JWT, with Joaquin's email, as for the
  browser.

**Sending**
- `/procesar` runs the sending script at the end. It can also be run by hand.
- The script asks the app which results it has (`GET /api/sync/items`: id and when each was written) and sends only the
  missing or different ones, one per request (`PUT /api/sync/items/{id}`). Nothing about what was sent is kept on the
  PC, so an interrupted run fixes itself in the next one. The first upload (`SYNC-02`, what was processed before the
  app existed is also in it, with its seen marks) is the same command.
- It sends the video's data that the app shows and the card or sheet. **Never** the transcript, nor the video's
  description, chapters or captions data. The old `long` of a section is left out; the files on the PC are not
  touched.
- The seen mark of the local viewer is taken **only when the item is created** in the app. From then on the app owns
  that state (ADR-0021, Reading state apart from the content), and later marks in the local viewer are not sent.
- Pending and failed items are not sent: they stay in the local viewer.

**Audit:** the Worker cannot tell the script from the browser by its identity, since both are Joaquin. Writes through
`/api/sync/*` are recorded with actor `script`, the rest with `pwa` (ADR-0006, Soft delete and audit log).

## Consequences
- No fixed key on the PC. What is kept expires, but while it lasts it allows the same as Joaquin's login in this app,
  not only sending results. A service token could have been limited to sending.
- Joaquin logs in about once a month.
- To check when it is built (row 6f of `docs/PLAN.md`), because it was not tried from a script yet: login and renewal,
  that the refresh token fits in the Credential Manager, and how to revoke a grant before it expires (Cloudflare's
  page on Managed OAuth does not say how). If it does not work, A is the fallback, with a new ADR.
