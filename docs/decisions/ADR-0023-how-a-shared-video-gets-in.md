# ADR-0023: How a shared video gets in

- Status: Accepted (2026-12-22)
- Date: 2026-12-22

## Context
Joaquin shares a video from YouTube on Android and it has to reach the engine on his PC (`CAP`,
`docs/specs/capture.md`). YouTube blocks cloud addresses, so the Worker cannot download anything: it can only keep the
link until the PC asks for it. The app's tables hold finished results: an item always has its card or sheet and only
the engine writes it (ADR-0021, Reading state apart from the content). Libreta already receives links from Android's
share menu, with the manifest's `share_target` and a GET.

The page is behind Access (ADR-0004, Cloudflare Access as the gate, JWT re-checked in the Worker). With the session
expired, a navigation goes to the login before the page can run, so a shared link could be lost there (`CAP-04`, a
shared video is kept on the device without connection or session).

## Decision
**On the phone**
- The manifest declares a `share_target` with GET to `/` and the parameters `title`, `text` and `url`. The link is
  looked for in `url` and then in `text`, because Android apps usually send it as text.
- The service worker answers that navigation **from the cached page first**, unlike the other navigations (ADR-0009,
  PWA freshness), which go to the network first. The page saves the video in a queue on the device before asking the
  network anything, and removes the parameters from the address so that reloading does not share it again.
- The page extracts the video id and sends only the id and the title, if one came. The queue is sent on open, on
  reconnection and after logging in. An entry leaves the queue only when the app answers.

**In the app**
- **A table of its own, `captures`,** with one row per video: its id as key, the title if it came, when it was shared,
  its status (`waiting`, `failed` or `removed`) and the reason of the failure. `items` does not change.
- **Ready is not stored:** a video is ready when its item exists. The result that arrives through `/api/sync/items`
  takes it out of the list, so there is no second state to keep in step.
- The video id makes sharing idempotent, as the client ids of ADR-0007 (Idempotent creation with client-generated
  ids). Sharing a waiting or failed video again changes nothing; sharing a removed one makes it waiting again.
- Removing is a status, never a delete, and every change is in the audit log (ADR-0006, Soft delete and audit log).
  These writes carry no `version`, for the reasons in ADR-0021: each one says the final value.

**On the PC**
- `/procesar` starts by asking the app for the waiting videos, with the login of ADR-0020 (The engine sends its results
  with Access Managed OAuth). There is no new key, and the app never connects to the PC.
- Each one is downloaded like a playlist video (same rules, same wait between videos) and becomes a local item with a
  new `origin`, `share`. If it was already on the PC, pending or ready, it is not downloaded again; if it had failed,
  it is tried again.
- A video that fails is reported to the app with its reason. If Joaquin removed it meanwhile, it stays removed.
- If there is no connection or nobody logs in, the engine says so and goes on with what is already on the PC.

## Consequences
- The card appears after the next `/procesar`, not when sharing. Running the engine unattended is a separate decision.
- The waiting list shows the title only if YouTube sends it; otherwise, the link.
- The list covers what was shared from the phone. Pending and failed videos of the playlist stay in the local viewer.
- The key is a YouTube id. Reddit and LinkedIn would need another key and, for LinkedIn, the pasted text: they get their
  own ADR.
- The API, database and local store contracts change with the code, not here.
- To check on Joaquin's phone when it is built: what YouTube sends in each parameter, and sharing with the session
  expired.
