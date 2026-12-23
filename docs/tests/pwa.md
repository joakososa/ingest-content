# Tests: PWA (`PWA`)

Spec: `docs/specs/pwa.md` (PWA). File: `e2e/pwa.spec.ts` (Playwright, Chromium emulating a Pixel 7), run in CI on
every push against the test-only server `e2e/worker.ts`, which runs the real app and plays Cloudflare Access
(ADR-0011, Browser tests with Playwright in CI). Run locally with `npm run test:e2e`.

| Requirement | Test | What it proves |
| --- | --- | --- |
| PWA-01: installable on Android | `PWA-01 has what Chrome needs to offer installing it` | The page and the manifest have the app's name, and the manifest has `standalone`, 192/512 and maskable icons that load, and the service worker registers |
| PWA-01: like a native app | `PWA-01 the phone's back button goes from a talk to the list` | Going back inside a talk does not leave the app |
| PWA-03: refresh when coming back | `PWA-03 coming back refreshes the list` | A talk that arrived meanwhile appears when the app becomes visible again (the return of the connection is in the PWA-11 tests) |
| PWA-03: without moving him | `PWA-03 coming back does not move him from the section he is reading` | With another sheet and more progress from another device, he sees the section of the same second |
| PWA-03: without moving him | `PWA-03 a refresh during a tap does not lose the tap` | A refresh that arrives with the finger down waits for it, so Siguiente still works |
| PWA-08: expired session offers to log in again | `PWA-08 an expired session offers to log in again, and keeps what was marked` | When API calls get the Access login redirect, the app shows "Tu sesión venció" and "Entrar de nuevo", and the mark is sent after logging in |
| PWA-09: what the phone keeps | `PWA-09 the phone keeps the app and the marks to be sent, never the cards or sheets` | After reading, everything the browser stores is searched: the app's files and the mark are there, no `/api/` response nor any text of the contents |
| PWA-09: the app itself, up to date | `PWA-09 a new version of the app replaces the one kept on the phone at once, on the same screen` | After a deploy the page is loaded again on the same screen, so the new page never stays with the old code (found by Joaquin, 2026-12-23: "En espera" opened Noticias) |
| PWA-10: Spanish, 360 px, dark mode | `PWA-10 is in Spanish, fits 360 px in every screen and has a dark mode` | `lang="es"`, nothing wider than 360 px in the four screens even with a title without spaces, different background in dark mode |
| PWA-11: losing the connection while reading | `PWA-11 without connection he goes on reading the open talk, and the marks are sent when it returns` | He reads on and keeps a section, the app says it is not saved yet, another talk asks for connection, and everything arrives when it returns |
| PWA-11: also if the app was closed | `PWA-11 marks made without connection are sent even if the app was closed` | The mark survives closing the app and is sent when the connection returns |
| PWA-11: nothing stuck | `PWA-11 a mark that the server refuses is not tried forever` | The app says it was not saved and forgets it |

## Still checked by hand, once, on the phone after the first deploy

| Requirement | How | Result |
| --- | --- | --- |
| PWA-01 (real prompt) | Chrome menu → "Instalar app"; open from the home screen: no address bar | Pending |
| PWA-08 (real login) | Zero Trust → revoke the session, touch the app, "Entrar de nuevo" → Access login → back in the app | Pending |
