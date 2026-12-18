# Spec: Engine (`ENG`)

- Status: Agreed with Joaquin (2026-12-13)
- Decisions: ADR-0015 (Local MVP before the cloud app), ADR-0016 (Engine: Claude Code on Joaquin's PC with Python
  scripts), ADR-0018 (Import the prototype's transcripts)
- ENG-09 added 2026-12-14; ENG-10 added 2026-12-18 (after the first real run)
- Tests: recorded in `docs/tests/engine.md` (with the code)

The engine turns the videos Joaquin adds into news cards and talk sheets, which he reads in the viewer
(`docs/specs/viewer.md`). It runs on his PC, only when he asks. In the MVP the only source is a YouTube playlist.

An **item** is one video added to the inbox. Its status is **pending** (added, not processed yet), **ready** (it has
its news card or talk sheet) or **failed** (it could not be processed; the reason is kept).

| Id | Requirement |
| --- | --- |
| ENG-01 | Given a playlist and a number N, the engine adds the next N videos of the playlist that were not added yet, from the last video of the playlist toward the first. Running it again continues where it left off. |
| ENG-02 | Each video is processed from what is said in its original language, never from an automatic translation, even when the video has dubbed audio. |
| ENG-03 | The engine decides whether each video is a **news** item or a **talk**, and for a talk whether it is a conference, an interview or an essay (one creator presenting their own analysis). When it is not clear, it asks Joaquin before processing that video. |
| ENG-04 | Each processed video ends with a news card or a talk sheet with the contents of VIEW-02 or VIEW-03, and becomes ready. |
| ENG-05 | A result that is incomplete, or that has a timestamp beyond the duration of the video, is not shown: the item stays pending and the final report says why. |
| ENG-06 | A video that cannot be processed (no subtitles, private or deleted, request blocked) becomes failed with the reason in plain words, and the rest of the run goes on. At the end the engine reports how many videos it processed, how many failed and why. |
| ENG-07 | Processing an item again replaces its card or sheet, keeps whether it was marked as seen, and does not download the video's transcript again. |
| ENG-08 | The captured content (transcripts, metadata, cards and sheets, seen state) stays only on Joaquin's PC: none of it goes into the repository. |
| ENG-09 | Videos whose transcript Joaquin already has from the prototype (Ingest-AI) can be imported: they become pending items with that transcript and metadata, without asking YouTube. Importing a video that is already in the inbox changes nothing. When a playlist is loaded (ENG-01), imported videos count as already added. |
| ENG-10 | When YouTube does not say a video's original language, the subtitles uploaded by its creator are used: if they are in a single language, that one; if in several, the one the title is written in, else English, else the first. Only when the creator uploaded no subtitles does the video fail (ENG-06). An automatic translation is never used. |

## Not in the MVP
- Other sources: single links, Reddit (post and comments), LinkedIn (pasted text), YouTube channel or subreddit
  feeds, podcasts.
- Videos without subtitles (audio transcription).
- Running unattended (scheduled).
