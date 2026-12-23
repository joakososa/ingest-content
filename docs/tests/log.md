# Tests: Record of changes (`LOG`)

Spec: `docs/specs/log.md`. File: `test/log.test.ts`.

| Requirement | Test | What it proves |
| --- | --- | --- |
| LOG-01 | `LOG-01 an item sent by the engine and sent again with another result` | The engine's changes, with the content before and after |
| LOG-01 | `LOG-01 what Joaquin does with a talk` | One record per change, by the app: reading, keeping, watching, undoing, finishing |
| LOG-01 | `LOG-01 what happens to a shared video` | Sharing, failing, sending again and removing: one record each, by the app or the engine |
| LOG-01 | `LOG-01 the record's 'after' is the row as it was saved` | The record tells the truth, in every table |
| LOG-01 | `LOG-01 a change whose record cannot be saved is not saved either` | Both are saved, or none |
| LOG-02 | `LOG-02 repeated and refused requests leave no record` | The record only has real changes |
| LOG-02 | `LOG-02 sharing, removing or failing again leaves no record` | Same, for shared videos |
| LOG-02 | `LOG-02 the same video shared twice at once leaves one record` | Two shares at once save it once |
| LOG-02 | `LOG-02 two identical requests at the same time leave one record` | Also when they arrive at once |
