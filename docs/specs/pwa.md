# Spec: PWA (`PWA`)

- Status: Agreed with Joaquin (2026-12-22)
- Changed 2026-12-22 (Joaquin): from the template's notes to reading. PWA-02 and PWA-04 to PWA-07 (saving, editing and
  deleting notes, also offline) are gone; PWA-03 and PWA-09 changed; PWA-11 is new. Numbers are not reused
- Implements: ADR-0009 (PWA freshness: refresh on open and focus, cached shell), ADR-0021 (Reading state apart from
  the content)
- Verification: browser tests in `e2e/pwa.spec.ts` (ADR-0011, Browser tests with Playwright in CI), recorded in
  `docs/tests/pwa.md`; two items also checked once on the phone (below).

What each screen shows is in `docs/specs/news.md` and `docs/specs/talks.md`. Here, how the app behaves as an app.

## Requirements

| Id | Requirement |
| --- | --- |
| PWA-01 | **Installable on Android.** Chrome offers "Install app" for the site; once installed, the app has its own icon on the home screen and opens full screen, like a native app, without Chrome's address bar. |
| PWA-03 | The app refreshes every time it comes back to the front, and when the connection returns, without moving Joaquin from the section he is reading. |
| PWA-08 | When the Access session expires, the app says so and offers "Entrar de nuevo", which goes through the Access login. |
| PWA-09 | The phone keeps the app itself (screens, styles, icons) and the marks still to be sent, never the cards or sheets. |
| PWA-10 | The UI is in Spanish, readable in light and dark mode, and usable at 360 px width. |
| PWA-11 | If the connection is lost with a talk open, Joaquin can go on reading it. What he marks is sent when the connection returns, even if he closed the app, and meanwhile the app says so. Opening another talk needs connection. |

## Who checks what

- **CI, on every push:** all requirements, with Playwright against a test-only server that plays Cloudflare
  Access (ADR-0011).
- **Joaquin, once after the first deploy, on the phone (about 5 minutes):** what a headless browser cannot prove:
  the real "Install app" prompt and opening from the home screen (PWA-01), and the real Access login after a
  session expires (PWA-08).
