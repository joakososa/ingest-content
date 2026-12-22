# Tests: News in the cloud app (`NEWS`)

Spec: `docs/specs/news.md`. The API's part is `test/news.test.ts`; the screen is `e2e/pwa.spec.ts` (Playwright,
how it runs is in `docs/tests/pwa.md`).

| Requirement | Test | What it proves |
| --- | --- | --- |
| NEWS-01 | `NEWS-01 lists the cards not seen, the last added first, with their contents` | Order and contents of the cards |
| NEWS-01 | `NEWS-01 a card marked as seen moves to the seen ones, and can be unmarked` | Marcar como visto and Ver vistos; the state is in the app, so it is the same on every device |
| NEWS-01 | `NEWS-01 refuses a status that a card cannot have, and a card that does not exist` | Wrong requests change nothing |
| NEWS-01, on the screen | `NEWS-01 a card has its summary and facts, and can be marked as seen and unmarked` | Contents of the card with links to the second; Marcar como visto, Ver vistos and Desmarcar |
| NEWS-01, on the screen | `NEWS-01 text from the videos is shown as text, never as markup` | A title with markup is read as text and does nothing |
