# Spec: Record of changes (`LOG`)

- Status: Agreed with Joaquin (2026-12-22)
- Decisions: ADR-0006 (Soft delete and audit log), ADR-0021 (Reading state apart from the content)
- Contract: `docs/contracts/database.odcs.yaml` (`audit_log`)
- Tests: `test/log.test.ts`, recorded in `docs/tests/log.md`

A **change** is anything saved in the app: a card or sheet that arrives from the PC, reading progress, a talk finished
or discarded, a news card seen, a section kept or watched.

| Id | Requirement |
| --- | --- |
| LOG-01 | Every change leaves a record of who made it (Joaquin in the app, or the engine), when, and how it was before and after. If the record cannot be saved, the change is not saved either. |
| LOG-02 | What is refused or changes nothing leaves no record. |
