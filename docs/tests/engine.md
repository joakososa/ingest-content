# Tests: Engine (`ENG`)

Spec: `docs/specs/engine.md` (Engine). Tests: pytest, in `engine/tests/`, run with `uv run pytest` and in the
`engine tests (Python)` CI job. Fixtures are invented (`engine/tests/conftest.py`): no real video, transcript or
metadata, and no network.

Downloading from YouTube and the subagents' writing are not run in CI (ADR-0016, Engine: Claude Code on Joaquin's PC
with Python scripts); they are checked by Joaquin's runs on his PC.

## Import from the prototype (ENG-09)

File: `engine/tests/test_import_prototype.py`. Decisions: ADR-0018 (Import the prototype's transcripts).

| Requirement | Test | What it proves |
| --- | --- | --- |
| ENG-09: a prototype video becomes a pending item with its transcript and metadata | `test_ENG_09_imports_a_prototype_video_as_a_pending_item_with_its_transcript_and_metadata` | The item is pending, marked as imported, and its metadata and transcript are byte-for-byte the prototype's |
| ENG-09 (ADR-0018: added date) | `test_ENG_09_an_imported_item_is_added_on_the_date_the_prototype_captured_it` | The "added" date is the prototype's download date, so the viewer orders by capture date |
| ENG-09: without asking YouTube | `test_ENG_09_import_asks_youtube_nothing` | Several videos import with every network connection and name lookup blocked |
| ENG-09 (ADR-0018: results not imported) | `test_ENG_09_does_not_import_the_prototype_results_nor_its_raw_captions` | Only `metadata.json` and `transcript.md` are copied; `ideas.json`, `news.json`, `captions.json3` are not |
| ENG-09 (ADR-0018) | `test_ENG_09_ignores_the_prototype_run_logs` | The prototype's `_runs/` folder is neither imported nor reported as a failed video |
| ENG-09: importing a video already in the inbox changes nothing | `test_ENG_09_importing_a_video_already_in_the_inbox_changes_nothing` | A ready item with its own files is left byte-for-byte as it was, and reported as already there |
| ENG-09 (ADR-0018: running it again is safe) | `test_ENG_09_running_the_import_twice_is_safe` | A second run changes no file and reports every video as already there |
| ENG-09 (ADR-0018: the prototype is only read) | `test_ENG_09_import_leaves_the_prototype_folder_untouched` | The prototype's files are the same after the import |
| ENG-09 (ADR-0018: checked before importing) | `test_ENG_09_does_not_import_a_folder_that_lacks_what_the_cards_need[…]` (17 cases: no transcript, no metadata, invalid JSON, metadata not an object, missing or blank id, link, title, channel, upload date or duration, bad date or duration, id of another video, transcript without timestamps, folder name not a video id) | A broken folder is not imported and is listed with a reason; the valid videos next to it are imported |
| ENG-09 (ADR-0018) | `test_ENG_09_a_broken_folder_does_not_leave_a_half_imported_item` | A copy that fails halfway leaves no item, complete or partial, and the video is reported as not imported |
| ENG-09 (ADR-0018: report) | `test_ENG_09_the_command_prints_a_report_in_plain_words` | The command says in Spanish how many were imported, already there and not imported, and why |
| ENG-09 | `test_ENG_09_the_command_refuses_a_folder_that_is_not_the_prototype` | A folder without the prototype's `data/` is refused with a message, and nothing is created |

## Captured content stays on the PC (ENG-08)

| Requirement | Test | What it proves |
| --- | --- | --- |
| ENG-08: captured content never goes into the repository | `test_ENG_08_the_engine_keeps_items_in_the_git_ignored_data_folder` | The engine's default data folder is the repo's `data/`, and git ignores every file of an item there |

## Not covered yet
ENG-01 to ENG-07: plan rows 3c to 3e (`docs/PLAN.md`).
