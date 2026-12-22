# Tests: Talks in the cloud app (`TALK`)

Spec: `docs/specs/talks.md`. So far, the API's part: `test/talks.test.ts`, run in the Workers runtime against a real
local D1. The screens are tested with the PWA (row 6e of `docs/PLAN.md`). All items are invented (`test/items.ts`).

| Requirement | Test | What it proves |
| --- | --- | --- |
| TALK-01 | `TALK-01 lists the talks with the video's data, the thesis and the titles of the sections` | The list has what is needed to choose |
| TALK-01 | `TALK-01 a discarded talk leaves the list and can be recovered with its progress` | Discarding loses nothing |
| TALK-02 | `TALK-02 a talk has its sections in the order of the video, where each one ends, and its quality` | The app can show one section at a time and the quality at the end, even if the sheet came out of order |
| TALK-03 | `TALK-03 the talk continues at the first section not read` | Reading section by section, it opens at the next one each time |
| TALK-03 | `TALK-03 progress never goes back, so a late answer from another device loses nothing` | An old progress changes nothing |
| TALK-03 | `TALK-03 refuses a progress that is …` (4 cases: beyond the end, negative, not whole, a text) | Progress is always a second of the video |
| TALK-04 | `TALK-04 a section can be kept and the mark undone` | Keep, undo and keep again, without touching the progress |
| TALK-04 | `TALK-04 undoing a mark that does not exist changes nothing` | Undoing twice is harmless |
| TALK-05 | `TALK-05 Para ver groups the kept sections by video, the last kept video first` | One group per video, its sections in order |
| TALK-05 | `TALK-05 a kept section can be marked as watched and unmarked, keeping when it was kept` | Watched is another mark: the section stays |
| TALK-05 | `TALK-05 refuses a watched section that is not kept, a second without a section and a wrong body` | Only sections that exist can be kept |
| TALK-06 | `TALK-06 a talk finished without reading the rest leaves the list and can be recovered` | Kept sections stay in Para ver; recovered, it continues where it was |
| TALK-06 | `TALK-06 refuses an unknown status, an unknown field and a talk that does not exist` | Wrong requests change nothing |
| TALK-07 | `TALK-07 lists the started talks first and then the rest, the last added first` | Order of the list |
| TALK-08 | `TALK-08 continues at the same second, even with other sections` | Progress survives another split |
| TALK-08 | `TALK-08 a new section read only in part is shown again` | Nothing is skipped |
| TALK-08 | `TALK-08 the kept sections stay, with their second and title, and can still be watched or undone` | Even when no new section starts there |
| TALK-08 | `TALK-08 a finished talk stays finished` | Processing again does not bring it back |
