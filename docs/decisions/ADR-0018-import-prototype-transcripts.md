# ADR-0018: Import the prototype's transcripts

- Status: Accepted (2026-12-14)
- Date: 2026-12-14

## Context
The prototype (`joakososa/ingest-ai`, private) already downloaded the working playlist on 2026-12-01: 25 videos
in its `data/<video_id>/` folders, each with `metadata.json` (title, channel, upload date, duration, link, how the
captions were chosen) and `transcript.md` (`[mm:ss]` marks every ~30 s), plus one video that failed for lack of
subtitles. It used the same `fetch_transcript.py` that the engine copies (ADR-0016, Engine: Claude Code on
Joaquin's PC with Python scripts), so those transcripts already follow ENG-02 (original language, never an
automatic translation). Downloading them again would only add requests that can get the PC blocked by YouTube.
Joaquin agreed to reuse them (2026-12-14).

## Decision
- A script `engine/import_prototype.py <path to the prototype's folder>`, run by hand. The path is an argument,
  never stored in the repo.
- For each `data/<video_id>/` folder with both files, it copies `metadata.json` and `transcript.md` into
  `data/items/<video_id>/` and records the item as **pending**, marked as imported. Its "added" date is the
  prototype's `fetched_at`, so the viewer's order (VIEW-01) follows when each video was captured.
- Before importing, it checks that the metadata has what the cards need (id, link, title, channel, upload date,
  duration) and that the transcript has timestamps; a folder that fails is listed in the report and not imported.
- An item already present is left untouched (ENG-09), so running it again is safe.
- It does **not** import the prototype's results (`ideas.json`, `news.json`: another shape, in English) nor its
  `captions.json3` (not in its git). Cards and sheets are written from scratch with the new prompts. The
  prototype's classification (conference, interview, essay, news) is not used as a hint: ENG-03 decides.
- Tests with an invented folder that mimics the prototype's layout; no real content enters this repo (ENG-08).

## Consequences
- The first MVP run needs no YouTube request: import, then `/procesar`. Loading the playlist later adds only the
  videos that were not imported.
- The video without subtitles is not imported; when the playlist is loaded it is added, fails and shows in
  "Pendientes y fallidos" with its reason (ENG-06).
- The import is useful once; it stays in the repo for as long as the prototype has transcripts worth reusing.
