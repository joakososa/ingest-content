# Tests: Local viewer (`VIEW`)

Spec: `docs/specs/viewer.md` (Local viewer). Decision: ADR-0017 (Local viewer: a small local server). Items are
invented (`viewer/tests/conftest.py`, `e2e/start-viewer.py`, built from `engine/tests/conftest.py`): no real video
or result.

- The server's API: pytest, in `viewer/tests/`, run with `uv run pytest` and in the `engine tests (Python)` CI job.
- The page: Playwright (ADR-0011), `e2e/viewer.spec.ts`, project `viewer` of `playwright.config.ts`, against the
  server started on invented items by `e2e/start-viewer.py`; run with `npm run test:e2e` and in the
  `browser tests (PWA and local viewer)` CI job.

## Server (`viewer/tests/test_serve.py`)

| Requirement | Test | What it proves |
| --- | --- | --- |
| VIEW-01, ADR-0017 | `test_VIEW_01_the_server_listens_only_on_this_pc` | The server listens on 127.0.0.1 only |
| VIEW-01, VIEW-04 | `test_VIEW_01_it_serves_the_page_in_spanish` | `/` is an HTML page in Spanish with the Noticias and Charlas tabs |
| VIEW-01 | `test_VIEW_01_items_are_listed_last_added_first` | Items come last added first |
| VIEW-01 | `test_VIEW_01_the_order_compares_moments_not_texts` | The order compares moments, so different offsets do not mix it up |
| VIEW-01 | `test_VIEW_01_folders_in_progress_and_stray_files_are_skipped` | Folders the engine is still building (".…") and stray files are not items |
| VIEW-01 | `test_VIEW_01_an_empty_inbox_lists_nothing` | No `data/` yet is an empty list, not an error |
| VIEW-02 | `test_VIEW_02_a_ready_news_item_comes_with_its_video_data_and_its_card` | A ready news item has title, channel, date and duration from its metadata, and its card as kept |
| VIEW-03 | `test_VIEW_03_a_ready_talk_item_comes_with_its_sheet` | A ready talk item has its whole sheet |
| VIEW-05 | `test_VIEW_05_an_item_marked_as_seen_is_listed_as_seen` | Marking an item makes it seen |
| VIEW-05 | `test_VIEW_05_an_item_can_be_unmarked` | Unmarking makes it not seen and removes its row from `seen.json` |
| VIEW-05: another browser | `test_VIEW_05_the_seen_state_survives_restarting_the_viewer` | Another server on the same data (another browser, a restart) still sees it as seen |
| VIEW-05: processing again | `test_VIEW_05_the_seen_state_survives_processing_the_item_again` | After the engine keeps a new result, the item is still seen and shows the new card |
| VIEW-05, ADR-0017 | `test_VIEW_05_marking_does_not_touch_the_item_folder` | Marking and unmarking leave the engine's files unchanged; the state is in `data/seen.json` |
| VIEW-05 | `test_VIEW_05_an_unknown_item_cannot_be_marked` | An unknown video or a name that is not a video id is refused, and nothing is written |
| VIEW-05 | `test_VIEW_05_a_mark_without_a_yes_or_no_is_refused` | A body other than `{"seen": true\|false}` is refused |
| VIEW-05 | `test_VIEW_05_a_broken_seen_file_is_reported_and_not_overwritten` | A `seen.json` that is not JSON gives an error in Spanish and is left as it was |
| VIEW-06 | `test_VIEW_06_pending_and_failed_items_are_listed_with_their_reasons` | Pending items come with their title and why their last result was refused; failed ones with their reason, also without metadata |
| ADR-0017: only this PC | `test_ADR_0017_a_request_for_another_host_name_is_refused` | A request under another host name (DNS rebinding) can neither read nor mark |
| ADR-0017 | `test_ADR_0017_localhost_is_accepted_as_a_host_name` | `localhost` works as well as `127.0.0.1` |
| ADR-0017: only this PC | `test_ADR_0017_a_mark_that_is_not_json_is_refused` | A mark sent as plain text (what another site can send without asking) is refused |
| ADR-0017 | `test_ADR_0017_the_api_answers_are_not_cached` | API answers are `no-store`, so the page always shows the current state |
| ADR-0017 | `test_ADR_0017_unknown_paths_are_not_found` | Unknown paths, including one that tries to leave the page's folder, are not found |

## Page (`e2e/viewer.spec.ts`)

| Requirement | Test | What it proves |
| --- | --- | --- |
| VIEW-01 | `VIEW-01 shows the Noticias tab with its ready items not seen, last added first` | The page opens on Noticias with the news not seen, last added first, and the count in the tab |
| VIEW-01 | `VIEW-01 the Charlas tab lists the talks` | Charlas lists the ready talks and no news |
| VIEW-02 | `VIEW-02 a news card shows the video's data, the summary and the facts with links to their second` | Title linked to the video, channel, date, duration, summary and facts; each fact opens the video at its second, in a new tab |
| VIEW-02 | `VIEW-02 text from the store is shown as text, never as markup` | A title with HTML is shown as written; no element is made from it |
| VIEW-03 | `VIEW-03 a talk sheet shows its header, thesis, argument in order and quality` | Header with speakers and type, thesis, sections in order with links to their second, the five parts of quality with sponsor timestamps, and nothing else (no verdict, actions or "for you") |
| VIEW-03 | `VIEW-03 a sheet kept with longer versions shows only the paragraph of each section` | The longer version of an older sheet is not on the page, and there is no "Ver más" |
| VIEW-05 | `VIEW-05 an item marked as seen leaves its tab, also in another browser` | "Marcar como visto" removes it from the tab, and a fresh browser with no shared storage does not show it either |
| VIEW-05 | `VIEW-05 Ver vistos shows the seen items and lets Joaquin unmark them` | "Ver vistos" lists the seen items; "Desmarcar" brings one back to its tab |
| VIEW-06 | `VIEW-06 Pendientes y fallidos lists the pending items and the failed ones with their reason` | Pending items by title with why their result was refused; failed ones (by id when there is no title) with their reason |
| ADR-0017: light and dark | `ADR-0017 the page is readable in dark mode` | The background follows the browser's light or dark preference |

## VIEW-04 (cards and sheets in Spanish)

The viewer shows the text the engine kept; writing it in Spanish is the prompts' job (plan row 3e, ENG-04): see
`test_VIEW_04_each_prompt_asks_for_spanish_keeping_the_original_terms` in `docs/tests/engine.md`, and Joaquin's runs
(row 5). The viewer's own text is Spanish (`test_VIEW_01_it_serves_the_page_in_spanish`
and the page tests above, which find every label in Spanish).
