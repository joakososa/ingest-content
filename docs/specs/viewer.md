# Spec: Local viewer (`VIEW`)

- Status: Agreed with Joaquin (2026-12-13)
- Decisions: ADR-0015 (Local MVP before the cloud app), ADR-0017 (Local viewer: a small local server)
- Tests: recorded in `docs/tests/viewer.md` (with the code)

Where Joaquin reads what the engine produced (`docs/specs/engine.md`) and clears it from his feed.

| Id | Requirement |
| --- | --- |
| VIEW-01 | A page that Joaquin opens in the browser on his PC, with two tabs, **Noticias** and **Charlas**. Each tab shows its ready items not marked as seen, the last added first. |
| VIEW-02 | A **news card** shows title, channel, publication date, duration and a link to the video; a summary of two or three sentences; and the concrete facts, with their numbers when the video gives them, each with a link that opens the video at the exact second where it is said. |
| VIEW-03 | A **talk sheet** shows: a **header** with title, channel, speaker(s), type (conference, interview or essay), publication date, duration and a link to the video; the **thesis**, what the talk argues overall in two or three sentences; the **argument in order**, the talk split into sections that follow its own order, each with a link that opens the video at the second where it starts, a short title and about one paragraph, expandable to a longer version (about twice as long, with more of the reasoning, examples and numbers), all collapsed at first; and the **quality**: how much is real content and how much is hook or filler, ads or sponsors (with their timestamps), parts that lose meaning without the image (demos, slides, code), whether the title promises more than the talk gives, and visible transcript problems (e.g. misheard names). A sheet has no verdict ("watch / skip"), no list of actions and no "for you" section. |
| VIEW-04 | Cards and sheets are written in Spanish, whatever the language of the video. Names, quotes, technical terms and concepts stay in the original language. |
| VIEW-05 | **Marcar como visto** removes an item from its tab; **Ver vistos** shows the seen items and lets Joaquin unmark them. The seen state is kept on his PC: it survives closing the browser, using another browser and processing the items again. |
| VIEW-06 | A **Pendientes y fallidos** section lists the items not processed yet and the failed ones, each failed item with its reason. |
