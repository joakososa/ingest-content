# Tests: Sharing a video to the app (`CAP`)

Spec: `docs/specs/capture.md`. The API's part is `test/capture.test.ts`, run in the Workers runtime against a real local D1;
the engine's is in `engine/tests/`, and the phone's is `e2e/capture.spec.ts`. All videos are invented.

## API

| Requirement | Test | What it proves |
| --- | --- | --- |
| CAP-01 | `CAP-01 a shared video is waiting, with the title that came` | Sharing saves it and it is in the list |
| CAP-01 | `CAP-01 the title is optional` | A video without a title is saved too |
| CAP-02 | `CAP-02 refuses … and saves nothing` (5 cases: not a video's id, blank title, title too long, unknown field, no title field) | Only the id and the title of a video get in. Reading the id from a link is the phone's part |
| CAP-03 | `CAP-03 a waiting video stays as it was` | Sharing twice changes nothing |
| CAP-03 | `CAP-03 a failed video says so, with its reason` | It is not sent again by itself |
| CAP-03 | `CAP-03 a video already in the app is ready, with what is needed to open or recover it` | Also if it was never shared (e.g. it came from the playlist) |
| CAP-05 | `CAP-05 has the waiting and the failed ones with their reason, the last shared first` | Contents and order of the list |
| CAP-05 | `CAP-05 a removed video leaves the list and the engine does not get it` | Removing |
| CAP-05 | `CAP-05 a removed video can be shared again, as new` | With the new title and date |
| CAP-05 | `CAP-05 a failed video can be sent to be processed again` | The engine gets it again |
| CAP-05 | `CAP-05 refuses another status and a video that was not shared` | Wrong requests change nothing |
| CAP-06 | `CAP-06 it gets only the waiting ones, the first shared first` | What the engine asks for |
| CAP-06 | `CAP-06 a waiting video whose … arrives is ready and leaves both lists` (talk, news) | No second state to keep in step |
| CAP-06 | `CAP-06 a failure does not bring back a removed video nor undo a ready one` | What Joaquin did meanwhile wins |
| CAP-06 | `CAP-06 refuses a failure without a reason and one of a video that was not shared` | Every failed video has its reason |

## Engine

File: `engine/tests/test_load_shared.py` (and `test_store.py` where it says so), against a fake app, a fake Cloudflare
Access and a fake YouTube. All names start with `test_CAP_06_`.

| Requirement | Test | What it proves |
| --- | --- | --- |
| CAP-06 | `the_waiting_videos_become_pending_items` | They are ready for `/procesar`, with a wait between downloads; the item matches the local store's contract |
| CAP-06 | `a_video_that_fails_is_told_to_the_app_and_the_rest_go_on` | Same reason on the PC and in the app |
| CAP-06 | `a_video_already_on_the_pc_is_not_downloaded_again[…]` (pending, ready) | YouTube is asked nothing |
| CAP-06 | `a_video_that_had_failed_is_tried_again` | Sending a failed one again works |
| CAP-06 | `a_failure_the_app_did_not_hear_is_tried_again_the_next_time[…]` (app error, connection lost) | Nothing stays waiting forever by a lost message |
| CAP-06 | `a_video_that_the_disk_refuses_stays_waiting` | A problem of the PC is not told as the video's |
| CAP-06 | `an_id_that_is_not_a_videos_is_ignored` | Nothing is written outside `data/items/` |
| CAP-06 | `the_command_says_what_it_took_and_what_failed`, `with_nothing_waiting_the_command_says_so` | What Joaquin reads |
| CAP-06 | `without_the_app_the_command_says_that_it_goes_on_with_what_is_on_the_pc[…]` (no connection, no login) | `/procesar` still works without the app |
| CAP-06 | `procesar_starts_by_taking_the_shared_videos` | No manual step |
| CAP-06 | `a_failed_item_is_replaced_by_its_new_attempt`, `a_failed_item_stays_if_its_new_attempt_cannot_be_saved`, `an_item_that_did_not_fail_is_never_replaced[…]` (`test_store.py`) | Only a failed item is replaced, and it is never lost halfway |

## Phone

File: `e2e/capture.spec.ts` (Playwright; how it runs is in `docs/tests/pwa.md`). Android's share menu cannot be opened in
CI: the tests open the address that Android opens, as the manifest says.

| Requirement | Test | What it proves |
| --- | --- | --- |
| CAP-01 | `CAP-01 the app offers itself to receive links, with the parameters that the page reads` | The manifest's share target |
| CAP-01 | `CAP-01 sharing saves the video at once and confirms it` | No other step; reloading does not share it again |
| CAP-02 | `CAP-02 every form of a video's link is the same video, and the rest is not` | 10 forms of the same link give one id; 9 texts that are not a video give none |
| CAP-02 | `CAP-02 the link is found in any of the parameters, and its text is not taken as a title` | It does not depend on where YouTube puts the link |
| CAP-02 | `CAP-02 something that is not a YouTube video is not saved, and the app says so` | Nothing is left to send |
| CAP-03 | `CAP-03 sharing again says that it is waiting, or that it failed and why` | It is in the list once |
| CAP-03 | `CAP-03 sharing a talk already in the app lets him open it, and recover it if it was discarded` | Recuperar and Abrir |
| CAP-03 | `CAP-03 sharing a news card already seen lets him open it among the seen ones` | Abrir shows its card |
| CAP-04 | `CAP-04 without connection the video is kept on the phone and sent when it returns` | Also if the app was closed meanwhile |
| CAP-04 | `CAP-04 a video shared without connection can be removed before it is sent` | It never reaches the app |
| CAP-04 | `CAP-04 the shared address is answered by the phone, before any login` | An expired session cannot lose the link |
| CAP-04 | `CAP-04 with the session expired the video is kept and sent after logging in` | Entrar de nuevo sends it |
| CAP-05 | `CAP-05 the list shows what failed and why, and lets him send it again or remove it` | Volver a intentar and Quitar |
| CAP-05 | `CAP-05 the list fits 360 px, also with a long title` | Nothing is wider than the phone |

## Checked by hand

On Joaquin's phone and PC (row 7e of `docs/PLAN.md`), because only Android and the real login have it:

| Step | Expected | Result |
| --- | --- | --- |
| Share a video from YouTube's app | The app is in Android's share menu, and the video appears in "En espera" | OK, 2026-12-23 |
| What YouTube sends | The link, and the title if there is one | OK, 2026-12-23: the title is shown |
| Run `/procesar` on the PC | It takes the video, and its sheet is in Charlas and no longer in "En espera" | OK, 2026-12-23 |
| Share with the session expired | The video is kept and is sent after logging in | Pending |
