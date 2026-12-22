# Tests: News in the cloud app (`NEWS`)

Spec: `docs/specs/news.md`. So far, the API's part: `test/news.test.ts`. The screen is tested with the PWA (row 6e of
`docs/PLAN.md`).

| Requirement | Test | What it proves |
| --- | --- | --- |
| NEWS-01 | `NEWS-01 lists the cards not seen, the last added first, with their contents` | Order and contents of the cards |
| NEWS-01 | `NEWS-01 a card marked as seen moves to the seen ones, and can be unmarked` | Marcar como visto and Ver vistos; the state is in the app, so it is the same on every device |
| NEWS-01 | `NEWS-01 refuses a status that a card cannot have, and a card that does not exist` | Wrong requests change nothing |
