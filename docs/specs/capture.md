# Spec: Sharing a video to the app (`CAP`)

- Status: Agreed with Joaquin (2026-12-22), except CAP-06, still proposed; second delivery of the cloud app
- Decisions: ADR-0023 (How a shared video gets in)
- Tests: recorded in `docs/tests/capture.md` (with the code)

Joaquin finds a video on YouTube on his phone, shares it to the app and leaves YouTube. Sharing only saves the video:
its card or sheet exists after the engine processes it on his PC (`docs/specs/engine.md`).

A **shared video** is **waiting** (not processed yet), **failed** (it could not be processed; the reason is kept) or
**ready** (its card or sheet is in the app).

| Id | Requirement |
| --- | --- |
| CAP-01 | The installed app appears in Android's share menu. Choosing it from YouTube saves the video as waiting and shows a confirmation, with no other step and nothing to decide: the engine decides whether it is news or a talk (ENG-03). |
| CAP-02 | A link to a YouTube video is recognized as the same video whatever its form, with or without a start time or tracking data. Anything else is not saved, and the app says so. |
| CAP-03 | Sharing a video that is already in the app does not duplicate it. The app says whether it is waiting, failed or ready, and lets Joaquin open it if it is ready. A talk he finished or discarded, or a news card he marked as seen, can be recovered from there. |
| CAP-04 | Without connection, or with the session expired, the shared video is kept on the device and the app says so. It is sent when the connection returns or when Joaquin logs in again. |
| CAP-05 | A list shows the shared videos that are waiting and the ones that failed, each failed one with its reason. Joaquin can remove a video from the list, and send a failed one to be processed again. A removed video can be shared again. |
| CAP-06 | When Joaquin runs the engine on his PC, it first takes the videos waiting in the app, without manual steps, and processes them with the rest. The ones it cannot process become failed in the app, with the reason in plain words (ENG-06). |

Shorts and live streams have no rule of their own: Joaquin does not plan to share them, and a control is not worth its
cost (2026-12-22). They are treated as any other video, so one without subtitles fails with that reason.

## Not in this delivery
- Summaries of LinkedIn posts and of whole Reddit discussions: Joaquin would like them later (2026-12-22).
- Pasting a link by hand.
