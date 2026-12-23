# Spec: Talks in the cloud app (`TALK`)

- Status: Agreed with Joaquin (2026-12-21); first delivery of the cloud app
- Changed 2026-12-23 (Joaquin): TALK-02, the thesis is no longer on every section
- Decisions: ADR-0015 (Local MVP before the cloud app). How it is built goes in later ADRs and contracts
- Tests: recorded in `docs/tests/talks.md` (with the code)

Where Joaquin reads the talk sheets on his phone, often in places where he cannot play a video. He decides quickly
which talks are worth reading, reads those one section at a time, and keeps for later the sections he wants to watch.

A **talk sheet** has the contents of VIEW-03 (header, thesis, argument in sections, quality) and is written as VIEW-04
says (in Spanish, with the original terms). The **video's data** are its title, speaker(s), type, duration and
publication date, with a link to the video.

| Id | Requirement |
| --- | --- |
| TALK-01 | The **Charlas** tab lists the talks not finished nor discarded. Each one shows the video's data, its thesis and the titles of its sections, and Joaquin chooses **Leer** or **Descartar**. A discarded talk leaves the list and can be recovered. |
| TALK-02 | A talk is read one section per screen: its title, its paragraph and a link that opens the video at the second where it starts. The video's data stay visible on every section; the thesis is only in the list (TALK-01), so that the section has the room. After the last section comes the quality of the talk. |
| TALK-03 | **Siguiente** marks the section as read and shows the next one; **Anterior** goes back. When Joaquin opens the talk again, on any device, he continues at the first section he has not read. |
| TALK-04 | **Ver después** keeps the section to watch later, without leaving the talk, and can be undone. |
| TALK-05 | The **Para ver** tab lists the kept sections, grouped by video. Each one opens YouTube at its second and can be marked as watched, and unmarked. |
| TALK-06 | Joaquin can finish a talk without reading the rest. A finished talk leaves the list, can be recovered, and its kept sections stay in **Para ver**. |
| TALK-07 | The list shows first the talks already started and then the rest, the last added first. It shows no count of talks left to read. |
| TALK-08 | When a talk is processed again, what was read and what was kept to watch are preserved, matched by the second of the video, even if the new sheet splits the talk in other sections. |

## Not in this delivery
- Sharing a video from YouTube to the app (`CAP`), which is the second delivery.
- Reading without connection: nice to have, not needed (Joaquin, 2026-12-21).
- A longer version of each section: dropped (VIEW-03, 2026-12-21).
