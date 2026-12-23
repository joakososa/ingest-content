# ingest-content

Joaquin's personal inbox of videos: an engine on his PC turns YouTube videos into **news cards** and **talk sheets**,
which he reads instead of watching everything. The app to read them on the phone is deployed at
`ingest.joakososa.dev`, still without content; until the first upload he reads them in a local viewer (status in
[docs/PLAN.md](docs/PLAN.md)).

Created from the [`ping`](https://github.com/joakososa/ping) template: a Cloudflare Worker with a D1 database behind
Cloudflare Access, and an installable PWA. How it all fits: [docs/architecture.md](docs/architecture.md).

## Layout

| Path | What |
| --- | --- |
| `src/core/` | **Template code**, copied as-is into every system: Access JWT verification, audit log |
| `src/reading.ts` | The lists, a talk, reading progress, kept sections (ADR-0021) |
| `src/sync.ts`, `src/sync-schema.ts` | Receives the engine's results and checks them against the contract (ADR-0020) |
| `src/captures.ts` | Videos shared from the phone, until the engine processes them (ADR-0023) |
| `src/write.ts` | Saves a change and its record together, over the row that was read |
| `src/result.ts` | What a read or a write can answer |
| `src/app.ts` | Hono app: `/api/*` routes, `no-store`, Access middleware, static fallback |
| `src/index.ts` | Worker entry |
| `web/` | PWA: `index.html`, `app.js`, `api.js`, `share.js`, `styles.css`, `manifest.webmanifest`, `sw.js`, `icons/` |
| `migrations/` | D1 migrations (applied on every deploy) |
| `test/` | Vitest tests that run inside the Workers runtime with a real local D1 |

## Docs
Working rules: [AGENTS.md](AGENTS.md). Plan: [docs/PLAN.md](docs/PLAN.md). Architecture:
[docs/architecture.md](docs/architecture.md). ADRs: [docs/decisions/](docs/decisions/README.md). Specs:
[docs/specs/](docs/specs/). Contracts: [docs/contracts/](docs/contracts/) (API in OpenAPI; database and
local item store in ODCS).

## Local MVP: engine and viewer (Python)

The MVP runs on Joaquin's PC (ADR-0015, ADR-0016). It needs [uv](https://docs.astral.sh/uv/), which installs Python 3.12+ and the dependencies
on first use. Captured content goes to `data/`, which git ignores: never commit it.

```sh
uv run pytest                                          # engine tests (invented fixtures, no network)
uv run engine/import_prototype.py <prototype folder>   # once: import Ingest-AI's transcripts as pending items
uv run engine/load_playlist.py <playlist link> <N>     # add the next N videos of the playlist (last first)
uv run engine/load_shared.py                            # add the videos shared from the phone (/procesar does it)
uv run engine/pending.py [<video_id> …]                 # items to process (what /procesar starts from)
# then, in Claude Code from the repo root: /procesar  (or /procesar <video_id> … to process those again)
uv run engine/save_result.py <video_id> <result file>   # keep a card or sheet if it passes validation
uv run engine/report.py <video_id> …                    # final report of a processing run
uv run engine/send.py                                   # send the ready results to the app (/procesar does it; asks for the login about once a month)
uv run viewer/serve.py                                  # local viewer at http://127.0.0.1:8765 (--port to change it)
```

| Path | What |
| --- | --- |
| `engine/store.py` | The local item store: `data/items/<video_id>/` with `item.json`, `metadata.json`, `transcript.md` |
| `engine/import_prototype.py` | Imports the prototype's transcripts (ENG-09, ADR-0018); safe to run again |
| `engine/load_playlist.py` | Adds the next N videos of a playlist, from the last toward the first (ENG-01, ENG-06); waits 5 s between videos (`--sleep`) |
| `engine/load_shared.py` | Adds the videos shared from the phone and tells the app which ones failed (CAP-06, ADR-0023) |
| `engine/captions.py` | Original language, caption track (never an automatic translation, ENG-02) and transcript file; from the prototype's `fetch_transcript.py` |
| `engine/youtube.py` | The only code that talks to YouTube (yt-dlp), and yt-dlp's errors as reasons in plain words |
| `engine/results.py`, `engine/schemas/result.schema.json` | Validates a news card or talk sheet (shape, timestamps within the duration) and keeps it as `result.json` (ENG-04, ENG-05, ENG-07) |
| `engine/save_result.py`, `engine/report.py` | Commands to keep a result and to report a processing run (ENG-06) |
| `engine/pending.py` | Lists the pending items (or named ones, to process again) with what deciding their kind needs (ENG-03, ENG-07) |
| `engine/send.py`, `engine/access_login.py` | Sends to the app the results it does not have (SYNC-01, SYNC-02), and the login it needs (ADR-0020). |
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

Done 2026-12-22 (row 6g of [docs/PLAN.md](docs/PLAN.md)). From then on, every merge to `main` deploys. The steps stay
here to redo the setup.

1. **D1:** database `ingest-content` (done; its id is in `wrangler.jsonc`).
2. **Team domain:** `joakososa.cloudflareaccess.com` (done; in `wrangler.jsonc` as `vars.TEAM_DOMAIN`).
3. **Access application** (done; before the first deploy, so the domain is protected from the moment it exists): Zero
   Trust → Access controls → Applications → Create new application → Self-hosted and private → Add public hostname,
   `ingest.joakososa.dev`. Policy: Allow, include Emails = Joaquin's email. Session duration: 1 month. The
   **Application Audience (AUD) tag** for step 5 is in Edit → Additional settings.
4. **Deploy on merge (Workers Builds):** Workers & Pages → Create → Import a repository → `joakososa/ingest-content`.
   - Build command `npm run check`; deploy command `npm run deploy` (applies the D1 migrations, then deploys);
     production branch `main`.
   - **Enable Preview builds: off** (leave the Preview command as it is; it is not used). Previews create public URLs
     that bypass Access. GitHub CI already tests every branch; only `main` is deployed.
   - **API token** (Advanced settings): **Create new token**, one per system, so revoking it never breaks another
     one. No Cloudflare token is stored in GitHub.
   - The first build creates the Worker. Until step 5 is done, `/api` answers 500 on purpose (fails closed).
5. **Worker secrets** (Workers & Pages → ingest-content → Settings → Variables and Secrets, type *Secret*):
   `POLICY_AUD` = the AUD tag, `ALLOWED_EMAIL` = Joaquin's email. Secrets are kept across deploys.
6. **Login of the sending script** (done; ADR-0020, The engine sends its results with Access Managed OAuth): the
   Access application → Edit → Advanced settings → **Managed OAuth** on, loopback clients allowed, localhost clients
   off, no redirect URIs, access token 15 minutes, grant session 30 days.
7. **Checklist after the first deploy:**
   - [x] `https://ingest.joakososa.dev` asks for the Access login, then opens. Check it in a private window: with an
         Access session already open (another system), it opens without asking.
   - [x] Workers & Pages → ingest-content → Settings → Domains & Routes: **workers.dev and Preview URLs disabled**.
   - [x] `curl -i https://ingest.joakososa.dev/api/me` without logging in answers `401` and not the email, with a
         `WWW-Authenticate` header that points to the login for scripts (Managed OAuth).
   - [ ] Install on Android (Chrome menu → Add to home screen / Install app).
