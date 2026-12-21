# ping

Stage-1 proof system of Joaquin's personal systems, and the **template** every other system (Libreta, Mesa,
Finanzas…) is created from.

It proves the whole chain with throwaway data: a Cloudflare Worker with a D1 database, an installable PWA, a
private API behind Cloudflare Access, an audit log, deploy on merge, and (next PR) an MCP connector for Claude.

```
browser / Android PWA ──▶ Cloudflare Access (only Joaquin) ──▶ Worker "ping" ──▶ D1 "ping"
                                                                 ├─ web/      static PWA (no Worker code runs)
                                                                 ├─ /api/*    JSON API, re-checks the Access JWT
                                                                 └─ /mcp      MCP connector (next PR)
```

## Layout

| Path | What |
| --- | --- |
| `src/core/` | **Template code**, copied as-is into every system: Access JWT verification, audit log |
| `src/notes.ts` | Data access for this system (shared by the API and the MCP tools) |
| `src/mcp.ts` | MCP connector: stateless `POST /mcp`, tools `ping_list_notes` and `ping_add_note` (ADR-0013) |
| `src/app.ts` | Hono app: `/api/*` and `/mcp` routes, `no-store`, Access middleware, static fallback |
| `src/index.ts` | Worker entry |
| `web/` | PWA: `index.html`, `app.js`, `styles.css`, `manifest.webmanifest`, `sw.js`, `icons/` |
| `migrations/` | D1 migrations (applied on every deploy) |
| `test/` | Vitest tests that run inside the Workers runtime with a real local D1 |

## Docs
Working rules: [AGENTS.md](AGENTS.md). Plan: [docs/PLAN.md](docs/PLAN.md). Architecture:
[docs/architecture.md](docs/architecture.md). ADRs: [docs/decisions/](docs/decisions/README.md). Specs:
[docs/specs/](docs/specs/). Contracts: [docs/contracts/](docs/contracts/) (API in OpenAPI; database and
local item store in ODCS).

## Local MVP: engine and viewer (Python)

The MVP of `ingest-content` runs on Joaquin's PC (ADR-0015, ADR-0016); the rest of this README is still `ping`'s
until the cloud stage. It needs [uv](https://docs.astral.sh/uv/), which installs Python 3.12+ and the dependencies
on first use. Captured content goes to `data/`, which git ignores: never commit it.

```sh
uv run pytest                                          # engine tests (invented fixtures, no network)
uv run engine/import_prototype.py <prototype folder>   # once: import Ingest-AI's transcripts as pending items
uv run engine/load_playlist.py <playlist link> <N>     # add the next N videos of the playlist (last first)
uv run engine/pending.py [<video_id> …]                 # items to process (what /procesar starts from)
# then, in Claude Code from the repo root: /procesar  (or /procesar <video_id> … to process those again)
uv run engine/save_result.py <video_id> <result file>   # keep a card or sheet if it passes validation
uv run engine/report.py <video_id> …                    # final report of a processing run
uv run viewer/serve.py                                  # local viewer at http://127.0.0.1:8765 (--port to change it)
```

| Path | What |
| --- | --- |
| `engine/store.py` | The local item store: `data/items/<video_id>/` with `item.json`, `metadata.json`, `transcript.md` |
| `engine/import_prototype.py` | Imports the prototype's transcripts (ENG-09, ADR-0018); safe to run again |
| `engine/load_playlist.py` | Adds the next N videos of a playlist, from the last toward the first (ENG-01, ENG-06); waits 5 s between videos (`--sleep`) |
| `engine/captions.py` | Original language, caption track (never an automatic translation, ENG-02) and transcript file; from the prototype's `fetch_transcript.py` |
| `engine/youtube.py` | The only code that talks to YouTube (yt-dlp), and yt-dlp's errors as reasons in plain words |
| `engine/results.py`, `engine/schemas/result.schema.json` | Validates a news card or talk sheet (shape, timestamps within the duration) and keeps it as `result.json` (ENG-04, ENG-05, ENG-07) |
| `engine/save_result.py`, `engine/report.py` | Commands to keep a result and to report a processing run (ENG-06) |
| `engine/pending.py` | Lists the pending items (or named ones, to process again) with what deciding their kind needs (ENG-03, ENG-07) |
| `engine/prompts/news.md`, `engine/prompts/talk.md` | Prompts of the Sonnet subagents: news card (VIEW-02) and talk sheet (VIEW-03), in Spanish (VIEW-04) |
| `.claude/commands/procesar.md` | `/procesar` in Claude Code: decides news or talk (asking when unclear), runs the subagents, keeps the results, reports (ENG-03 to ENG-06) |
| `engine/tests/` | pytest tests, including the contract test of the item store |
| `viewer/serve.py`, `viewer/static/` | Local viewer (VIEW-01 to VIEW-06, ADR-0017): a standard-library server on 127.0.0.1 and a plain HTML/JS page; keeps the seen state in `data/seen.json` |
| `viewer/tests/`, `e2e/viewer.spec.ts` | pytest tests of its API and contract, and Playwright tests of the page (`e2e/start-viewer.py` serves invented items) |
| `docs/contracts/local-store.odcs.yaml` | Contract of the item store (ODCS): the files of each item and their rules |

## Development

```sh
npm ci
npm run check        # typecheck + tests (required before every PR)
npm run test:e2e     # browser tests of the PWA and the local viewer (Playwright, needs uv; PW_CHROME_PATH=<chrome> to use an installed Chrome)
npm run types        # regenerate worker-configuration.d.ts after changing wrangler.jsonc
npm run dev          # local server
```

`npm run dev` serves the PWA, but every `/api` call answers `500` locally because Access is not configured there.
That is on purpose (fail closed). The tests cover the API with locally signed tokens.

## Setup (once, in Joaquin's personal Cloudflare account)

1. **D1:** database `ping` (done; its id is in `wrangler.jsonc`).
2. **Team domain:** `joakososa.cloudflareaccess.com` (done; in `wrangler.jsonc` as `vars.TEAM_DOMAIN`).
3. **Access application** (first, so the domain is protected from the moment it exists): Zero Trust → Access →
   Applications → Add → Self-hosted, domain `ping.joakososa.dev`. Policy: Allow, include Emails = Joaquin's email.
   Session duration: 1 month. Copy the **Application Audience (AUD) tag**.
4. **Deploy on merge (Workers Builds):** Workers & Pages → Create → Import a repository → `joakososa/ping`.
   - Build command `npm run check`; deploy command `npm run deploy` (applies the D1 migrations, then deploys);
     production branch `main`.
   - **Enable Preview builds: off** (leave the Preview command as it is; it is not used). A Worker connected today
     gets Cloudflare's preview model: the Preview command must run `npx wrangler preview`, which needs a `previews`
     block and creates public preview URLs that bypass Access. GitHub CI already tests every branch; only `main` is
     deployed. (`ping` and the site do build their branches: on 2026-11-29 their branch command was changed by hand
     from the default `npx wrangler preview` to `npx wrangler versions upload`, which uploads a version with no
     traffic and no URL.)
   - **API token** (Advanced settings): **Create new token**, one per system, so revoking it never breaks another
     one. Cloudflare creates it with the permissions the deploy needs, D1 Storage (edit) included, so the migrations
     apply. No Cloudflare token is stored in GitHub.
   - The first build creates the Worker. Until step 5 is done, `/api` answers 500 on purpose (fails closed).
5. **Worker secrets** (Workers & Pages → ping → Settings → Variables and Secrets, type *Secret*; the Worker exists
   after step 4): `POLICY_AUD` = the AUD tag, `ALLOWED_EMAIL` = Joaquin's email. Secrets are kept across deploys.
6. **Checklist after the first deploy:**
   - [ ] `https://ping.joakososa.dev` asks for the Access login, then opens.
   - [ ] Workers & Pages → ping → Settings → Domains & Routes: **workers.dev and Preview URLs disabled**.
   - [ ] `curl -i https://ping.joakososa.dev/api/notes` without logging in does not return notes.
   - [ ] Install on Android (Chrome menu → Add to home screen / Install app) and add a note.
   - [ ] A row appears in `audit_log` for every write (D1 console: `SELECT * FROM audit_log ORDER BY id DESC`).
7. **MCP connector for Claude** (ADR-0013, MCP connector authenticated by Access Managed OAuth):
   - Zero Trust → Access controls → Applications → `ping` → Edit → **Advanced settings** → turn on **Managed OAuth**
     (beta). Allowed redirect URIs: `https://claude.ai/api/mcp/auth_callback` and
     `https://claude.com/api/mcp/auth_callback`. Access token lifetime 15 minutes; grant session duration 30 days.
     Localhost and loopback clients off. **Save** (the button is at the bottom of the page).
   - If the zone has Bot Fight Mode, "Block AI bots" or WAF rules, make sure they do not block `ping.joakososa.dev/mcp`.
   - In Claude (web): Settings → Connectors → Add custom connector → `https://ping.joakososa.dev/mcp` → Connect →
     Access login. Then run the hand checks at the end of `docs/specs/mcp.md`.

## Creating a new system from this template
Learned building `libreta` (its PRs #8 and #11 are worked examples).

1. GitHub → *Use this template* → new repo. Public or private per the repo visibility rule in `AGENTS.md` (public
   repos: secret scanning and push protection on). Turn on *Automatically delete head branches* (stacked PRs).
2. Rename `ping` in its own PR, before the Cloudflare setup: `wrangler.jsonc` (Worker name, route/custom domain,
   D1 `database_name` and `database_id`), `package.json`, `test/helpers.ts`, `web/manifest.webmanifest`,
   `web/index.html`, the service worker cache name and the README setup steps; then `npm run types`.
3. Rewrite the top of `AGENTS.md` and its repo-specific rules for the system. Keep `src/core/` and the ADRs
   (continue the numbering; reset `docs/PLAN.md`). Replace the specs, the migrations, the routes in
   `src/app.ts`, the MCP tools and the PWA with the system's own.
4. Keep the **notes example** until the system's first real feature (API and MCP tools) replaces it, then remove it
   in its own PR: `src/notes.ts`, its routes in `src/app.ts`, the `ping_*` tools in `src/mcp.ts`,
   `test/notes.test.ts`, `docs/specs/notes.md` and `docs/tests/notes.md`, its paths in `docs/contracts/openapi.yaml`, its table in
   `docs/contracts/database.odcs.yaml`, and the
   table through a new migration (`DROP TABLE notes` is safe only while the database has no real data). **Move the
   audit rules first:** `AUD-*` live in the notes spec, so the new feature's spec must state them for its own
   entities before the notes spec goes.
5. Repeat "Setup" for the new database, Access application and Worker.
