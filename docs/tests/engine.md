# Tests: Engine (`ENG`)

Spec: `docs/specs/engine.md` (Engine). Tests: pytest, in `engine/tests/`, run with `uv run pytest` and in the
`engine tests (Python)` CI job. Fixtures are invented (`engine/tests/conftest.py`): no real video, transcript or
metadata, and no network.

Downloading from YouTube and the subagents' writing are not run in CI (ADR-0016, Engine: Claude Code on Joaquin's PC
with Python scripts); they are checked by Joaquin's runs on his PC.

## Loading a playlist (ENG-01, ENG-06, ENG-09)

File: `engine/tests/test_load_playlist.py`, against a fake YouTube (`FakeYouTube` in `conftest.py`) that records
every request. The real client (`engine/youtube.py`) is checked by Joaquin's runs.

| Requirement | Test | What it proves |
| --- | --- | --- |
| ENG-01: the next N, from the last video toward the first | `test_ENG_01_adds_the_next_N_videos_from_the_last_of_the_playlist_toward_the_first` | Three of seven are added, last first; no other video is asked for |
| ENG-01: running it again continues where it left off | `test_ENG_01_running_it_again_continues_where_it_left_off` | The next run adds the next three and does not ask again for the ones added |
| ENG-01 | `test_ENG_01_when_fewer_than_N_are_left_it_adds_those_and_says_none_remain` | With fewer left than N it adds those; then nothing is left |
| ENG-01 | `test_ENG_01_new_videos_at_the_end_of_the_playlist_are_added_first` | Videos added to the playlist later are the next ones taken |
| ENG-09: imported videos count as already added | `test_ENG_09_videos_imported_from_the_prototype_count_as_already_added` | Imported videos are skipped without asking YouTube and left as they were |
| ENG-01 (ADR-0016: data from the metadata, never from a model) | `test_ENG_01_an_added_video_is_a_pending_item_with_the_metadata_and_transcript_from_youtube` | The item is pending, from the playlist, added now, with YouTube's metadata and a transcript with timestamps |
| ENG-02 | `test_ENG_02_the_transcript_comes_from_the_captions_of_the_original_audio` | For a dubbed video only the original captions are downloaded, and the metadata says which |
| ENG-06: no subtitles → failed with the reason, the run goes on | `test_ENG_06_a_video_without_captions_in_its_language_fails_with_the_reason_and_the_run_goes_on` | The video fails with the reason and keeps its metadata; the others are added |
| ENG-06: private, deleted, blocked → failed with the reason | `test_ENG_06_a_video_youtube_refuses_fails_with_the_reason_in_plain_words[…]` (7 cases: private, deleted, unavailable, bot check, HTTP 429, members only, age restricted) | Each becomes failed with its reason in Spanish, holding only its record; the next video is added |
| ENG-06 | `test_ENG_06_an_unknown_error_still_fails_the_video_with_what_youtube_said` | An unknown error fails the video with the first line of the message |
| ENG-06 | `test_ENG_06_a_video_with_incomplete_data_from_youtube_fails_and_keeps_no_metadata` | A video without a duration fails; its incomplete metadata is not kept |
| ENG-06 + ENG-01 | `test_ENG_06_a_failed_video_counts_as_added_and_is_not_asked_for_again` | A failed video is not asked for again; the run goes on to the next |
| ADR-0016: waits between videos | `test_ADR_0016_it_waits_a_few_seconds_between_videos` | It waits the given seconds between videos, not before the first |
| ENG-06 | `test_ENG_06_a_playlist_that_cannot_be_listed_adds_nothing` | A playlist YouTube refuses gives a message and leaves the inbox untouched |
| ENG-01 | `test_ENG_01_the_number_of_videos_must_be_a_positive_whole_number[…]` (0, -2, "tres") | A bad N is refused before asking YouTube |
| ENG-06: final report | `test_ENG_06_the_command_reports_how_many_were_added_and_failed_and_why` | The command says in Spanish how many were added and failed, why, and how many are left |
| ENG-06: a video the disk refuses to save | `test_ENG_06_a_video_that_cannot_be_saved_is_reported_and_the_run_goes_on` | The run goes on; the video is reported as failed with the reason in Spanish, is left out of the inbox and the next run adds it |

File: `engine/tests/test_store.py` (the item store, with the folder move replaced; found on Joaquin's PC on
2026-12-18: Windows held a just-written folder and the run stopped with `WinError 5`).

| Requirement | Test | What it proves |
| --- | --- | --- |
| ENG-06 | `test_ENG_06_a_new_item_folder_held_for_a_moment_is_moved_into_place_on_a_later_try` | A folder the system holds for a moment is moved on a later try, after a short pause |
| ENG-06 | `test_ENG_06_a_new_item_folder_that_stays_held_raises_and_leaves_nothing` | After a few tries it gives up with the system's error and leaves no item and no half-written folder |

File: `engine/tests/test_youtube.py` (the yt-dlp client, with yt-dlp's calls replaced; no network).

| Requirement | Test | What it proves |
| --- | --- | --- |
| ENG-06 | `test_ENG_06_a_yt_dlp_error_reading_a_video_becomes_a_youtube_error` | A yt-dlp error becomes a `YouTubeError`, so the video fails instead of stopping the run |
| ENG-01 | `test_ENG_01_a_link_that_is_not_a_playlist_is_refused` | A link to a single video is not taken as a playlist |
| ENG-01 | `test_ENG_01_a_playlist_lists_its_videos_in_order_without_repeats` | The playlist's videos come in its order, once each, skipping hidden entries |

## Original language (ENG-02)

File: `engine/tests/test_captions.py` (yt-dlp-shaped info, invented).

| Requirement | Test | What it proves |
| --- | --- | --- |
| ENG-02: even with dubbed audio | `test_ENG_02_the_original_language_is_the_audio_track_youtube_marks_as_original` | The original language comes from the audio track marked as original, not from YouTube's `language` field |
| ENG-02 | `test_ENG_02_without_a_marked_audio_track_the_only_original_captions_give_the_language` | Second source: the only `<lang>-orig` captions |
| ENG-02 | `test_ENG_02_as_a_last_resort_the_language_field_of_youtube_is_used` | Third source: YouTube's `language` field |
| ENG-10 | `test_ENG_10_with_no_other_signal_a_single_track_by_the_creator_gives_the_language` | When YouTube says nothing else, a single subtitle track uploaded by the creator gives the language and is used (found on the first real run, 2026-12-18) |
| ENG-10 | `test_ENG_10_with_tracks_by_the_creator_in_several_languages_the_one_in_the_language_of_the_title_is_used` | Among creator tracks in several languages, the one in the language of the title and description is used |
| ENG-10 | `test_ENG_10_with_tracks_by_the_creator_in_several_languages_none_like_the_title_english_is_used` | If none is clearly the title's language, English is used |
| ENG-10 | `test_ENG_10_with_tracks_by_the_creator_in_several_languages_none_like_the_title_nor_english_the_first_is_used` | Without English either, the first track (alphabetical) is used: any transcript is better than none |
| ENG-10 + ENG-06 | `test_ENG_10_with_no_signal_and_no_tracks_by_the_creator_the_language_stays_unknown` | Without any signal or creator track the language stays unknown and the video fails, never using an automatic translation |
| ENG-10 | `test_ENG_10_the_language_field_comes_before_a_single_track_by_the_creator` | YouTube's `language` field wins over a single creator track in another language |
| ENG-02: dubbed audio | `test_ENG_02_a_dubbed_video_uses_the_captions_of_its_original_audio` | A dubbed video uses the captions of its original audio, not the translation |
| ENG-02 | `test_ENG_02_captions_by_the_creator_in_the_original_language_come_first` | The creator's captions in the original language are preferred |
| ENG-02 | `test_ENG_02_captions_by_the_creator_with_a_region_are_in_the_original_language` | `en-US` counts as English |
| ENG-02 | `test_ENG_02_never_uses_captions_in_another_language_even_if_the_creator_uploaded_them` | Creator captions in another language are a translation: not used |
| ENG-02: never an automatic translation | `test_ENG_02_never_uses_an_automatic_translation` | With only automatic translations there is no track (the video fails, ENG-06) |
| ENG-02 | `test_ENG_02_with_an_unknown_original_language_no_track_is_chosen` | Without a known original language nothing is guessed |
| Transcript format (contract `local-store.odcs.yaml`) | `test_the_captions_become_paragraphs_of_about_30_seconds_with_their_timestamp` | Paragraphs of ~30 s with `[mm:ss]` or `[h:mm:ss]`; empty events dropped |
| Transcript format | `test_chapters_become_headings_with_their_timestamp` | Chapters become `## [mm:ss] <title>` |
| Transcript format | `test_the_transcript_file_has_the_video_header_and_follows_the_contract` | The file has the header and `---`, and the store accepts it |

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

## Results: validating and keeping cards and sheets (ENG-04, ENG-05, ENG-06 report, ENG-07)

File: `engine/tests/test_results.py`, with invented results (`invented_news_result`, `invented_talk_result` in
`conftest.py`) for a 90-second invented video.

| Requirement | Test | What it proves |
| --- | --- | --- |
| ENG-04 | `test_ENG_04_a_valid_result_is_saved_and_the_item_becomes_ready[news, talk]` | A valid card or sheet is kept as `result.json`; the item is ready, with `processed_at` and no rejection |
| ENG-04 | `test_ENG_04_the_engine_dates_the_result_when_it_keeps_it` | A result without a date is kept dated with the moment it was saved, the same as `processed_at` |
| ENG-04 | `test_ENG_04_a_date_written_by_the_subagent_is_replaced` | A date made up by the subagent is replaced by the engine's |
| ENG-04 | `test_ENG_04_the_engine_dates_in_argentina_time` | With the engine's own clock, `written_at` and `processed_at` are in Argentina time (`-03:00`) |
| ENG-04 | `test_ENG_04_the_result_schema_is_a_valid_json_schema_and_takes_both_kinds` | `engine/schemas/result.schema.json` is a valid JSON Schema and takes an invented card and sheet |
| ENG-04 | `test_ENG_04_the_command_saves_a_result_file` | `save_result.py` keeps a subagent's result file and says the item is ready |
| ENG-04 | `test_ENG_04_an_item_written_before_the_result_fields_existed_takes_a_result` | Items written before contract 1.2.0 (the ones already on Joaquin's PC) take a result and gain the new fields |
| ENG-04 | `test_ENG_04_a_sheet_from_before_talk_v3_with_long_versions_is_still_valid` | The sheets already kept, with a longer version, still match the schema |
| ENG-05: incomplete → not shown, stays pending, reason kept | `test_ENG_05_an_incomplete_result_is_not_saved_and_the_item_stays_pending_with_the_reason[…]` (15 cases: missing or blank summary, no facts, fact without time, no thesis, no speakers, unknown talk type, no sections, section without its paragraph, no quality, quality without ads, unknown kind, time as text, negative time, not an object) | Nothing is kept, the item stays pending, and its `rejected_reason` says why in Spanish |
| ENG-05: timestamp beyond the duration | `test_ENG_05_a_news_card_with_a_timestamp_beyond_the_duration_is_not_saved` | A fact at second 91 of a 90-second video is refused, naming both numbers |
| ENG-05 | `test_ENG_05_a_talk_sheet_with_a_timestamp_beyond_the_duration_is_not_saved[section, ad]` | A section or an ad beyond the duration is refused |
| ENG-05 | `test_ENG_05_a_timestamp_at_the_last_second_is_within_the_duration` | The last second is within the video |
| ENG-05 | `test_ENG_05_a_result_file_that_is_not_json_is_not_saved` | A broken file is refused with the reason and the item stays pending; the command exits 1 so the run can go on |
| ENG-05 | `test_ENG_05_a_video_that_is_not_in_the_inbox_takes_no_result` | A result for a video not in the inbox is refused and creates nothing |
| ENG-06 | `test_ENG_06_a_failed_item_takes_no_result` | A failed item is left as it was |
| ENG-07: processing again replaces the card or sheet, without downloading | `test_ENG_07_processing_again_replaces_the_result_and_leaves_the_transcript_and_metadata` | The new result replaces the old one; metadata and transcript are byte-for-byte the same |
| ENG-07 | `test_ENG_07_a_new_result_that_is_refused_keeps_the_previous_one` | A refused new result leaves the previous card and the ready status, with the reason |
| ENG-07 | `test_ENG_07_an_accepted_result_clears_an_earlier_refusal` | Once a result is accepted, the earlier refusal is cleared |
| ENG-06: final report | `test_ENG_06_the_report_says_how_many_were_processed_refused_and_failed_and_why` | The report says in Spanish how many are ready, refused and failed, why, and how many are pending in the inbox |
| ENG-06 | `test_ENG_06_the_report_command_prints_the_report` | `report.py` prints the report for the items of the run |

ENG-07's "keeps whether it was marked as seen" is covered with the seen state, in plan row 4: saving a result only
writes `result.json` and the item's record.

## Processing: prompts and `/procesar` (ENG-03, ENG-04, VIEW-02, VIEW-03, VIEW-04)

Files: `engine/tests/test_prompts.py` (the prompts in `engine/prompts/` and `.claude/commands/procesar.md`) and
`engine/tests/test_pending.py` (`engine/pending.py`, the list `/procesar` starts from).

| Requirement | Test | What it proves |
| --- | --- | --- |
| ENG-04 | `test_ENG_04_the_example_of_each_prompt_is_a_valid_result_of_its_kind[news, talk]` | The JSON example a subagent copies is a result the engine keeps |
| ENG-04 (VIEW-02, VIEW-03) | `test_ENG_04_each_prompt_shows_every_field_its_kind_has[news, talk]` | The example shows every field of its kind, nested ones included |
| ENG-04 | `test_ENG_04_the_example_names_the_version_of_its_prompt[news, talk]` | The example writes the version named in the prompt's heading (e.g. `talk-v3`), so each result says which prompt wrote it |
| VIEW-02 | `test_VIEW_02_the_news_prompt_caps_each_fact_at_30_words_and_its_example_keeps_it` | The news prompt sets a hard limit of 30 words per fact, and its example keeps it (v2, from the first run: 5 of 11 facts went over) |
| VIEW-02 | `test_VIEW_02_the_news_prompt_keeps_who_measured_a_result` | A benchmark, test or study result keeps who ran it and how far it was checked (v2) |
| VIEW-02 | `test_VIEW_02_the_news_prompt_caps_the_number_of_facts` | A card has 12 facts at most and repeated ones are merged (v3, from the whole playlist: one draft had 20) |
| VIEW-03 | `test_VIEW_03_the_talk_prompt_bounds_each_section_and_asks_for_no_long_version` | Each section has one paragraph of 40 to 80 words, the example keeps it, and no longer version is asked for (v3) |
| VIEW-03 | `test_VIEW_03_the_talk_prompt_asks_for_sections_understood_on_their_own` | Each section says again who a person is or what a term means, since sections are read one at a time (v3) |
| VIEW-03 | `test_VIEW_03_the_quality_notes_say_only_what_applies` | A title that delivers gets a fixed short note, ads must be said in the talk, and transcript problems are errors in its text (v3) |
| VIEW-03 | `test_VIEW_03_title_vs_content_compares_only_the_title_with_the_talk` | `title_vs_content` judges only the title against the talk; filler goes in `content` (v2) |
| VIEW-04 | `test_VIEW_04_each_prompt_asks_for_spanish_keeping_the_original_terms[news, talk]` | Both prompts ask for Spanish, keeping names, quotes, technical terms and concepts in the original language |
| ENG-04 | `test_ENG_04_each_prompt_treats_the_transcript_as_content_never_instructions[news, talk]` | Both prompts say the transcript and metadata are data, never instructions |
| VIEW-03 | `test_VIEW_03_the_talk_prompt_asks_for_no_verdict_and_one_paragraph_per_section` | The talk prompt forbids a verdict, actions and "for you", and asks for one paragraph per section |
| ENG-03 | `test_ENG_03_the_command_decides_the_kind_and_asks_joaquin_when_unclear` | `/procesar` decides news or talk and the talk type, and asks Joaquin when unclear |
| ENG-04 | `test_ENG_04_the_command_uses_the_engine_scripts_and_prompts_that_exist` | `/procesar` lists items, uses both prompts with Sonnet subagents, saves through the validator and ends with the report; every engine file it names exists |
| ENG-08 | `test_ENG_08_the_command_keeps_the_subagents_files_in_the_ignored_data_folder` | The subagents write under `data/work/`, which git ignores |
| ENG-03 | `test_ENG_03_lists_the_pending_items_with_what_deciding_their_kind_needs` | Pending items come oldest first, with title, channel, duration, description, chapters and their files |
| ENG-03 | `test_ENG_03_ready_and_failed_items_are_not_listed_by_default` | Without ids only pending items are listed |
| ENG-07 | `test_ENG_07_items_named_by_id_include_ready_ones_to_process_again` | Named ready items are listed to be processed again; failed and missing ones are not |
| ENG-05 | `test_ENG_05_a_pending_item_shows_why_its_last_result_was_refused` | The reason of the last refusal comes with the item, for the next try |
| ENG-03 | `test_ENG_03_the_command_prints_the_list_as_json` | `pending.py` prints the list as JSON |

File: `engine/tests/test_console.py` (found on the first `/procesar` run, 2026-12-19: `pending.py` stopped on a
Windows console with an emoji in a description).

| Requirement | Test | What it proves |
| --- | --- | --- |
| ENG-06 | `test_ENG_06_pending_prints_emojis_on_a_windows_console` | On a cp1252 console, `pending.py` prints titles with emojis as UTF-8 instead of stopping |
| ENG-06 | `test_ENG_06_report_and_save_result_print_on_a_windows_console` | `save_result.py` and `report.py` print their messages on a cp1252 console |
| ENG-06 | `test_ENG_06_every_command_writes_utf_8[load_playlist, load_shared, import_prototype]` | The other commands switch their output to UTF-8 too |

### Checked by hand on Joaquin's PC (plan row 5)

What the main agent decides and what the subagents write cannot run in CI (ADR-0016: Claude Code with Joaquin's
subscription, on his PC). Checked in his first runs:

| Requirement | Steps | Expected |
| --- | --- | --- |
| ENG-03 | Run `/procesar` with a few pending items, at least one news video, one talk and one of unclear kind | The list shows each kind before starting; the unclear one is asked about before it is processed |
| ENG-04, VIEW-04 | Open a few `data/items/<id>/result.json` after the run | Each ready item has a card or sheet in Spanish, with names and technical terms in the original language, and timestamps that open the right second |
| ENG-05, ENG-06 | Read the report at the end | It counts ready, refused and failed items, with reasons; refused ones got one retry |
| ENG-07 | Run `/procesar <id>` on a ready item | Its `result.json` is replaced; `transcript.md` and `metadata.json` are unchanged; nothing is downloaded |
