# Tests: contracts (`docs/contracts/`)

Contract tests (ADR-0014): the code must comply with the contracts. They are not tied to spec requirements; the
contract says what each file, table or HTTP answer holds and the tests check that the code complies with exactly that.

## Local item store (`local-store.odcs.yaml`)

File: `engine/tests/test_contract_local_store.py`. The contract's objects are turned into JSON Schemas (type,
required, allowed values, `logicalTypeOptions`), so a change to the contract changes what the tests check.

| Contract | Test | What it proves |
| --- | --- | --- |
| `local-store.odcs.yaml` | `test_the_contract_is_valid_odcs_v3_2_0` | The file validates against the official ODCS JSON Schema (`engine/tests/schemas/`) |
| `local-store.odcs.yaml` | `test_an_item_folder_holds_exactly_the_files_of_the_contract` | A pending item's folder has the files the contract requires for it (`item.json`, `metadata.json`, `transcript.md`), with the names the contract and the code use (also `result.json`), and nothing else |
| `local-store.odcs.yaml` | `test_item_json_written_by_the_engine_matches_the_contract` | The engine's `item.json` has every field of the contract and no other, with the contract's types, values and formats; `video_id` is the folder's name; `reason` is null unless failed |
| `local-store.odcs.yaml` | `test_an_item_added_from_a_playlist_matches_the_contract` | An item added from a playlist holds the files its status requires, its record matches exactly and its metadata matches |
| `local-store.odcs.yaml` | `test_every_object_of_the_contract_says_when_its_file_is_present` | Each file has a `filePresence` rule with statuses from the item's list, and a required file is always allowed |
| `local-store.odcs.yaml` | `test_items_written_by_the_engine_hold_the_files_the_contract_allows` | Imported, added, failed-with-metadata and failed-without-metadata items each hold the files their status requires and no other, with records and metadata that match the contract |
| `local-store.odcs.yaml` | `test_the_file_presence_check_finds_a_folder_that_breaks_it` | The check refuses a failed item with a transcript and a pending item without one |
| `local-store.odcs.yaml` | `test_the_item_contract_refuses_values_outside_it[…]` (7 cases) | The check catches a status or origin outside the list, a bad video id, a date without offset or not a date, a non-text reason and an extra field |
| `local-store.odcs.yaml` | `test_the_invented_metadata_of_the_tests_matches_the_contract` | The tests' valid metadata is valid for the contract |
| `local-store.odcs.yaml` | `test_the_engine_refuses_metadata_without_a_required_field_of_the_contract[…]` (one per required field) | The engine refuses metadata without any field the contract requires |
| `local-store.odcs.yaml` | `test_the_engine_refuses_a_required_field_that_breaks_the_contract[…]` (blank or zero, and wrong type, per required field) | The engine and the contract refuse the same broken values |
| `local-store.odcs.yaml` | `test_the_engine_accepts_metadata_without_an_optional_field_of_the_contract[…]` (one per optional field) | The engine does not demand a field the contract makes optional |
| `local-store.odcs.yaml` | `test_the_engine_accepts_metadata_with_fields_the_contract_does_not_list` | Extra metadata fields are allowed and ignored |
| `local-store.odcs.yaml` | `test_the_engine_refuses_a_transcript_without_timestamps_as_the_contract_says` | A transcript must have at least one timestamp |
| `local-store.odcs.yaml` (1.2.0) | `test_a_ready_item_written_by_the_engine_matches_the_contract[news, talk]` | A ready item holds the files a ready item requires, its record (with `processed_at`, `rejected_reason`) matches exactly, and so does its `result.json` |
| `local-store.odcs.yaml` (1.2.0) | `test_the_result_schema_of_the_engine_has_the_fields_of_the_contract` | The engine's JSON Schema of results (`engine/schemas/result.schema.json`) has exactly the contract's result fields |
| `local-store.odcs.yaml` (1.2.0) | `test_a_result_the_contract_refuses_is_refused_by_the_engine` | A result without a field the contract requires is refused by both |

### The seen state (`seen` object, 1.3.0)

File: `viewer/tests/test_contract_seen.py`, with the same contract-to-JSON-Schema check as above. The item-folder
tests above now look only at the objects with a `filePresence` rule, since `seen.json` is not in an item folder.

| Contract | Test | What it proves |
| --- | --- | --- |
| `local-store.odcs.yaml` (1.3.0) | `test_the_seen_object_of_the_contract_is_the_viewers_file` | The contract's `seen` object is the file the viewer writes, at `data/seen.json` |
| `local-store.odcs.yaml` (1.3.0) | `test_the_seen_file_written_by_the_viewer_matches_the_contract` | The viewer writes a list with one row per seen item, each matching the contract exactly |
| `local-store.odcs.yaml` (1.3.0) | `test_unmarking_removes_the_items_row` | Unmarking removes only that item's row |
| `local-store.odcs.yaml` (1.3.0) | `test_marking_an_item_again_keeps_one_row_with_the_first_date` | Marking again keeps one row with the first `seen_at` |
| `local-store.odcs.yaml` (1.3.0) | `test_a_row_of_an_item_not_in_the_inbox_is_ignored` | A row whose item is not in `data/items/` is ignored |
| `local-store.odcs.yaml` (1.3.0) | `test_a_seen_file_outside_the_contract_is_reported_and_left_as_it_is[…]` (4 cases) | Not a list, a bad id, no `seen_at` or a non-text `seen_at`: reported and never overwritten |

## HTTP API and D1 database (`openapi.yaml`, `database.odcs.yaml`)

Both also describe the notes example of the `ping` template, until the PWA stops using it (row 6e of `docs/PLAN.md`).

| Contract | File | Test | What it proves |
| --- | --- | --- | --- |
| `openapi.yaml` | `test/contract-api.test.ts` | GET /api/me: 200, 401, 403 and 500 match the contract | Each answer of `/api/me` has a documented status, the `no-store` header and a body that matches its schema |
| `openapi.yaml` | `test/contract-api.test.ts` | GET /api/notes: 200, 401, 403 and 500 match the contract | Same for the notes listing |
| `openapi.yaml` | `test/contract-api.test.ts` | POST /api/notes: 201, 200, 400, 409, 401, 403 and 500 match the contract | Same for creating: new, repeated, conflicting, invalid and refused |
| `openapi.yaml` | `test/contract-api.test.ts` | PATCH /api/notes/{id}: 200, 400, 404, 409, 401, 403 and 500 match the contract | Same for updating: current, stale and missing version, unknown note, refused |
| `openapi.yaml` | `test/contract-api.test.ts` | news: every answer matches the contract | Every documented answer of `/api/news…` |
| `openapi.yaml` | `test/contract-api.test.ts` | talks and kept sections: every answer matches the contract | Same for `/api/talks…` and `/api/kept` |
| `openapi.yaml` | `test/contract-api.test.ts` | sync: every answer matches the contract | Same for `/api/sync/…` |
| `openapi.yaml` | `test/contract-api.test.ts` | the Worker checks what it receives with the contract's SyncItem schema | The schema in the code (`src/sync-schema.ts`) is the contract's |
| `openapi.yaml` | `test/contract-api.test.ts` | an unknown /api route: 404 and 401 match the contract | Unknown routes answer as documented |
| `openapi.yaml` | `test/contract-api.test.ts` | every documented answer is exercised by a scenario above | The contract documents nothing that the tests do not check |
| `database.odcs.yaml` | `test/contract-db.test.ts` | the contract is valid ODCS v3.2.0 | The file validates against the official ODCS JSON Schema (`test/schemas/`) |
| `database.odcs.yaml` | `test/contract-db.test.ts` | the migrations create exactly the tables of the contract | No table is missing from either side |
| `database.odcs.yaml` | `test/contract-db.test.ts` | `<table>`: columns, types, required, primary key and defaults match the contract | For each table, the real columns equal the contract's, in order, with the same type, nullability, key and default |
| `database.odcs.yaml` | `test/contract-db.test.ts` | `<table>`: indexes match the contract | The created indexes and their columns equal the contract's |
| `database.odcs.yaml` | `test/contract-db.test.ts` | items.kind and reading.status accept only the contract's values (one test each) | Same as below, for these columns |
| `database.odcs.yaml` | `test/contract-db.test.ts` | audit_log.actor accepts only the contract's values | The CHECK constraint allows exactly the contract's `enum` |

Checked by hand once in `ping` (2026-12-13), to see that the tests fail for the right reason: adding a required field to
`Note`, documenting a status nobody returns, changing the default of `notes.version` and swapping the columns of
an index each made the matching test fail.

## Deploy configuration (`wrangler.jsonc`)

Not a contract, but the same idea: what a merge to `main` deploys is checked before it does.

| Decision | File | Test | What it proves |
| --- | --- | --- | --- |
| ADR-0002 | `test/deploy-config.test.ts` | ADR-0002 the Worker, its address and its database are ingest-content's, never ping's | A deploy of this repo cannot touch `ping` |
| ADR-0008 | `test/deploy-config.test.ts` | ADR-0008 workers.dev and preview URLs, which would bypass Access, are off | Only the custom domain, behind Access, serves the app |
| ADR-0022 | `test/deploy-config.test.ts` | ADR-0022 only the API runs the Worker: there is no MCP endpoint | `/mcp` is not routed to the Worker |
