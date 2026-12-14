# ADR-0016: Engine: Claude Code on Joaquin's PC with Python scripts

- Status: Accepted (2026-12-13)
- Date: 2026-12-11

## Context
The engine (`docs/specs/engine.md`) must download YouTube transcripts and turn them into news cards and talk
sheets. YouTube blocks cloud IPs, so downloading happens on Joaquin's PC. Joaquin wants to use his Claude
subscription, not the API (about US$0.20 per talk with Sonnet), and to run the engine by hand: scheduled tasks
worked badly for him. The prototype (`joakososa/ingest-ai`) already has a tested Python downloader
(`scripts/fetch_transcript.py`: yt-dlp, original-language choice, dubbed-audio detection, `[mm:ss]` marks every
~30 s) and prompts for news (news-v2) and talks (ideas v5).

## Decision
- **Who runs it:** Claude Code on Joaquin's PC, with his subscription, started by hand with a project command
  (`/procesar`, in `.claude/commands/`). The main agent loads the playlist, decides the kind of each item from its
  metadata (asking Joaquin when unclear), and gives each item to its own **Sonnet subagent** with the prompt of its
  kind, in parallel batches. It ends with the report of ENG-06.
- **What is deterministic:** everything except the kind decision and the writing of cards and sheets is done by
  Python scripts that the agent calls: loading the playlist and keeping its progress, downloading transcripts and
  metadata, validating results, recording status and failures. Title, channel, dates, duration and links come from
  the metadata, never from the model.
- **Python** (3.12+, run with `uv` as in the prototype), in `engine/`, with `yt-dlp` as its only download
  dependency. `fetch_transcript.py` is copied from the prototype and adapted (paths, the item layout below); its
  language rules are kept. Waits a few seconds between videos, as the prototype does.
- **Prompts** in `engine/prompts/`, copied from the prototype and adapted: output in Spanish with names, quotes,
  technical terms and concepts in the original language (VIEW-04); the talk prompt produces the sheet of VIEW-03
  (thesis, argument in order with short and long versions, quality) instead of isolated ideas.
- **Results** are JSON files checked against JSON Schemas (`engine/schemas/`) by a validator that also checks that
  every timestamp is within the video's duration (ENG-05). A result that fails validation is not saved as ready.
- **Local data** lives in `data/`, ignored by git (ENG-08): one folder per item (`data/items/<video_id>/` with
  metadata, transcript, result and status) and the progress of each playlist. The transcript is kept so an item can
  be processed again without downloading it (ENG-07).
- **Tests:** pytest with invented fixtures, no network, in a new CI job next to the TypeScript ones. Downloading and
  the subagents' writing are not run in CI; they are checked by Joaquin's runs on his PC.

## Consequences
- The repo has two languages: TypeScript for the Worker and PWA (from `ping`), Python for the local engine and
  viewer. Joaquin needs `uv` on his PC (the prototype already uses it).
- Processing costs no API money, and only works while Claude Code is open on the PC.
- The quality of the cards and sheets depends on the prompts, which are tuned with use; there is no automated
  check of quality, only of shape.
