# Tests: Sharing a video to the app (`CAP`)

Spec: `docs/specs/capture.md`. So far, the API's part: `test/capture.test.ts`, run in the Workers runtime against a real
local D1. The engine's part and the phone's come with rows 7c and 7d of `docs/PLAN.md`. All videos are invented.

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
