# Tests: From the PC to the cloud app (`SYNC`)

Spec: `docs/specs/sync.md`. So far, the app's side: `test/sync.test.ts`. The script on the PC is tested in row 6f of
`docs/PLAN.md`.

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
