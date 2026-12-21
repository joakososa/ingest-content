# Spec: Notes and audit log (`NOTE`, `AUD`)

- Status: Proposed
- Rewritten as functional requirements on 2026-12-14 (ADR-0019, Implementation details out of the specs); the
  behavior did not change
- Decisions: ADR-0005 (Optimistic concurrency with an integer `version`), ADR-0006 (Soft delete and audit log),
  ADR-0007 (Idempotent creation with client-generated ids)
- Contracts: `docs/contracts/openapi.yaml` (operations, statuses, bodies) · `docs/contracts/database.odcs.yaml`
- Tests: `test/notes.test.ts`, recorded in `docs/tests/notes.md`

Every request needs a valid session (`docs/specs/access.md`). A **note** is a text with its id, when it was created
and last changed, its version (how many times it was written) and, if deleted, when.

## Create and list

| Id | Requirement |
| --- | --- |
| NOTE-01 | Creating a note saves its text without surrounding spaces, at version 1 and not deleted, and returns it as created. If the client sends no id, the system assigns one. |
| NOTE-02 | The listing returns the notes that are not deleted, newest first. |
| NOTE-03 | Repeating a creation with the **same id and the same text** returns the existing note and creates nothing new, so a retry is safe. |
| NOTE-04 | Creating with an id that already exists and a **different text** is refused as a conflict. |
| NOTE-05 | Invalid input is refused: a body that is not an object; a text that is missing, not text, empty once trimmed, or longer than 2000 characters; an id that is not a UUID. |

## Update and delete

| Id | Requirement |
| --- | --- |
| NOTE-06 | An update based on the note's current version saves the new text (trimmed), adds one to the version, records when it changed, and returns the note. |
| NOTE-07 | An update based on an old version is refused as a conflict, changes nothing, and returns the note as it is now. |
| NOTE-08 | Deleting (based on the current version) hides the note from the listing but keeps it stored, with the time it was deleted. |
| NOTE-09 | Updating or deleting a note that does not exist or is deleted answers "not found". |
| NOTE-10 | An update without the version read, or with nothing to change, is refused as invalid. |

## Audit

| Id | Requirement |
| --- | --- |
| AUD-01 | Every successful write (create, update, delete) leaves exactly one audit record with who made it (the app: `pwa`), the operation, which note, and the whole note before (nothing on create) and after. |
| AUD-02 | A write that is refused or changes nothing (invalid input, old version, repeated creation) leaves no audit record. |
| AUD-03 | A write and its audit record are saved together or not at all: if the record cannot be saved, the write is undone. |
