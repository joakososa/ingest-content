# Tests: From the PC to the cloud app (`SYNC`)

Spec: `docs/specs/sync.md`. The app's side is in `test/sync.test.ts` and the PC's side in `engine/tests/test_send.py`.

## The app

| Requirement | Test | What it proves |
| --- | --- | --- |
| SYNC-01 | `SYNC-01 a sent talk and a sent news card appear in their lists` | What is sent can be read |
| SYNC-01 | `SYNC-01 sending the same result again duplicates and changes nothing` | Retrying is safe |
| SYNC-01 | `SYNC-01 a result written again replaces the previous one` | A video processed again shows its new sheet |
| SYNC-01 | `SYNC-01 the script can ask which results the app has, whatever the offset of their date` | The same moment in Argentina time and in UTC is the same result |
| SYNC-01 | `SYNC-01 refuses an item with … and saves nothing` (12 cases) | Nothing out of the contract is saved, seconds beyond the video included |
| SYNC-02 | `SYNC-02 an item marked as seen on the PC arrives as seen` | A seen card arrives seen, a seen talk arrives finished |
| SYNC-02 | `SYNC-02 after the first time the app's own mark wins` | The PC never overwrites what he did in the app |
| SYNC-02 | `SYNC-02 a transcript, or any unknown field, in … is refused` (4 cases) | A transcript cannot get in, not even by mistake |

## The PC: the sending script

Against a fake app and a fake Cloudflare Access on `127.0.0.1` (`engine/tests/fake_cloud.py`), which refuse what the real
ones would. All names start with `test_`.

| Requirement | Test | What it proves |
| --- | --- | --- |
| SYNC-01 | `SYNC_01_sends_the_ready_items_and_only_them` | Pending and failed items stay on the PC |
| SYNC-01 | `SYNC_01_sending_again_sends_nothing` | It compares moments, whatever their offset |
| SYNC-01 | `SYNC_01_sends_an_item_processed_again` | Only what changed is sent |
| SYNC-01 | `SYNC_01_one_item_that_cannot_be_sent_does_not_stop_the_rest[…]` (refused, app error) | The report names it and says why |
| SYNC-01 | `SYNC_01_if_the_app_does_not_answer_the_command_says_so_without_failing_badly` | A plain message; the results wait for the next run |
| SYNC-01 | `SYNC_01_procesar_ends_by_sending_the_results` | No manual step, also when an earlier run left something unsent |
| SYNC-02 | `SYNC_02_seen_marks_of_the_local_viewer_are_sent` | Each item says whether it was seen |
| SYNC-02 | `SYNC_02_nothing_is_sent_if_the_seen_marks_cannot_be_read` | No item enters the app with a wrong mark |
| SYNC-02 | `SYNC_02_neither_the_transcript_nor_other_data_of_the_video_is_sent` | Transcript, description, chapters and channel link never leave the PC |
| SYNC-02 | `SYNC_02_the_old_longer_version_stays_on_the_pc` | It is not sent, and the files on the PC do not change |
| Contract | `what_is_sent_matches_the_api_contract[talk, news]` | What the script sends is a valid `SyncItem` of `docs/contracts/openapi.yaml` |
| ADR-0020 | `ADR_0020_the_first_time_he_logs_in_and_then_no_more` | One login for many runs |
| ADR-0020 | `ADR_0020_when_the_permission_expires_he_logs_in_again` | After 30 days it asks again and goes on |
| ADR-0020 | `ADR_0020_a_token_that_expires_halfway_is_renewed_without_asking` | A long upload does not stop |
| ADR-0020 | `ADR_0020_without_a_login_nothing_is_sent_and_nothing_is_lost[…]` (denied, forged answer, nobody) | The next run sends it |
| ADR-0020 | `ADR_0020_only_the_permission_that_expires_is_kept_and_never_in_a_file` | No token in a file nor on the screen |
| ADR-0020 | `ADR_0020_if_the_vault_does_not_accept_it_the_results_are_sent_anyway` | It says that he will have to log in again |
| ADR-0020 | `ADR_0020_a_kept_permission_that_cannot_be_read_means_logging_in[…]` (3 cases) | A broken vault entry does not stop it |
| ADR-0020 | `ADR_0020_an_address_without_https_is_refused_outside_this_pc` | Tokens never travel in the clear |

## Checked by hand

The real Cloudflare login and the Windows Credential Manager cannot run in CI. On Joaquin's PC
(row 6h of `docs/PLAN.md`):

| Step | Expected | Result |
| --- | --- | --- |
| The first run, without a kept permission | Opens the browser and sends after the login | OK, 2026-12-22: the 47 ready items were sent, none refused |
| Nobody logs in | It stops after 5 minutes and nothing is lost | OK, 2026-12-22 |
| A second run right after | Does not ask for the login and sends nothing | OK, 2026-12-22 |
| A run more than 15 minutes later | Sends without asking for the login | OK, 2026-12-23: about 12 hours later |
| Revoke the permission in Cloudflare and run again | Asks for the login again | Pending |
