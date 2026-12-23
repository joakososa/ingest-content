// Spec: docs/specs/capture.md (CAP-*), the API's part. Given-When-Then.

import { env } from "cloudflare:workers";
import { describe, expect, it } from "vitest";
import { call } from "./helpers";
import { failCapture, givenANewsCard, givenASharedVideo, givenATalk, news, send, setCapture, setTalk, share, talk, videoId } from "./items";

type Capture = { id: string; title: string | null; sharedAt: string | null; status: string; reason: string | null };

/** The list, only the given videos: other tests share the database. */
async function listed(path: string, among: string[]): Promise<Capture[]> {
  return ((await call("GET", path)).body as Capture[]).filter((capture) => among.includes(capture.id));
}
const LIST = "/api/captures";
const FOR_THE_ENGINE = "/api/sync/captures";

const sharedAt = (id: string, date: string) =>
  env.DB.prepare("UPDATE captures SET shared_at = ? WHERE id = ?").bind(date, id).run();

describe("CAP-01 sharing saves the video as waiting", () => {
  it("CAP-01 a shared video is waiting, with the title that came", async () => {
    // Given a video that the app does not have
    const id = videoId();
    // When it is shared
    const res = await share(id, "Una charla inventada");
    // Then it is saved as waiting and is in the list
    expect(res.status).toBe(201);
    expect(res.body).toEqual({ id, title: "Una charla inventada", sharedAt: expect.any(String), status: "waiting", reason: null, item: null });
    expect(await listed(LIST, [id])).toEqual([res.body]);
  });

  it("CAP-01 the title is optional", async () => {
    // Given a video whose title YouTube did not send
    // When it is shared
    const id = await givenASharedVideo(null);
    // Then it is in the list without a title
    expect((await listed(LIST, [id]))[0]).toMatchObject({ title: null, status: "waiting" });
  });
});

describe("CAP-02 only YouTube videos are saved", () => {
  it.each([
    ["an id that is not a video's", "no-es-un-video", { title: null }],
    ["a blank title", videoId(), { title: "  " }],
    ["a title that is too long", videoId(), { title: "x".repeat(301) }],
    ["an unknown field", videoId(), { title: null, url: "https://example.com" }],
    ["no title field", videoId(), {}],
  ])("CAP-02 refuses %s and saves nothing", async (_label, id, body) => {
    // Given something that is not a shared video
    // When it is sent
    const res = await call("PUT", `/api/captures/${id}`, { body });
    // Then it is refused and nothing is saved
    expect(res.status).toBe(400);
    expect(await listed(LIST, [id])).toEqual([]);
  });
});

describe("CAP-03 sharing again does not duplicate", () => {
  it("CAP-03 a waiting video stays as it was", async () => {
    // Given a waiting video
    const id = await givenASharedVideo("Título");
    const before = await listed(LIST, [id]);
    // When it is shared again, now without a title
    const res = await share(id);
    // Then the app says that it is waiting and nothing changed
    expect(res.status).toBe(200);
    expect(res.body.status).toBe("waiting");
    expect(await listed(LIST, [id])).toEqual(before);
  });

  it("CAP-03 a failed video says so, with its reason", async () => {
    // Given a video that failed
    const id = await givenASharedVideo();
    await failCapture(id, "El video no tiene subtítulos.");
    // When it is shared again
    const res = await share(id);
    // Then the app says that it failed and why, and it is not sent again by itself
    expect(res.status).toBe(200);
    expect(res.body).toMatchObject({ status: "failed", reason: "El video no tiene subtítulos." });
    expect(await listed(FOR_THE_ENGINE, [id])).toEqual([]);
  });

  it("CAP-03 a video already in the app is ready, with what is needed to open or recover it", async () => {
    // Given a discarded talk and a news card not seen, that were never shared
    const talkId = await givenATalk();
    await setTalk(talkId, "discarded");
    const newsId = await givenANewsCard();
    // When they are shared
    const [sharedTalk, sharedNews] = [await share(talkId, "Otro título"), await share(newsId)];
    // Then the app says what they are and how they are, and nothing is waiting
    expect(sharedTalk.status).toBe(200);
    expect(sharedTalk.body).toEqual({
      id: talkId, title: `Video inventado ${talkId}`, sharedAt: null, status: "ready", reason: null, item: { kind: "talk", status: "discarded" },
    });
    expect(sharedNews.body.item).toEqual({ kind: "news", status: "open" });
    expect(await listed(LIST, [talkId, newsId])).toEqual([]);
  });
});

describe("CAP-05 the list of what is waiting and what failed", () => {
  it("CAP-05 has the waiting and the failed ones with their reason, the last shared first", async () => {
    // Given a failed video and a newer waiting one
    const failed = await givenASharedVideo();
    await failCapture(failed, "Es privado.");
    const waiting = await givenASharedVideo();
    await sharedAt(failed, "2026-12-01T10:00:00.000Z");
    // When the list is read
    const list = await listed(LIST, [failed, waiting]);
    // Then both are there, in order
    expect(list.map((c) => [c.id, c.status, c.reason])).toEqual([[waiting, "waiting", null], [failed, "failed", "Es privado."]]);
  });

  it("CAP-05 a removed video leaves the list and the engine does not get it", async () => {
    // Given a waiting video
    const id = await givenASharedVideo();
    // When it is removed
    const res = await setCapture(id, "removed");
    // Then it is in no list
    expect(res.status).toBe(200);
    expect(res.body.status).toBe("removed");
    expect(await listed(LIST, [id])).toEqual([]);
    expect(await listed(FOR_THE_ENGINE, [id])).toEqual([]);
  });

  it("CAP-05 a removed video can be shared again, as new", async () => {
    // Given a video that failed and was removed
    const id = await givenASharedVideo("Título viejo");
    await failCapture(id);
    await setCapture(id, "removed");
    await sharedAt(id, "2026-12-01T10:00:00.000Z");
    // When it is shared again
    const res = await share(id, "Título nuevo");
    // Then it is waiting again, with the new title and date
    expect(res.status).toBe(201);
    expect(res.body).toMatchObject({ status: "waiting", title: "Título nuevo", reason: null });
    expect(Date.parse(res.body.sharedAt)).toBeGreaterThan(Date.parse("2026-12-01T10:00:00.000Z"));
  });

  it("CAP-05 a failed video can be sent to be processed again", async () => {
    // Given a video that failed
    const id = await givenASharedVideo();
    await failCapture(id);
    // When it is sent again
    const res = await setCapture(id, "waiting");
    // Then it is waiting, without the old reason, and the engine gets it
    expect(res.body).toMatchObject({ status: "waiting", reason: null });
    expect((await listed(FOR_THE_ENGINE, [id])).map((c) => c.id)).toEqual([id]);
  });

  it("CAP-05 refuses another status and a video that was not shared", async () => {
    // Given a waiting video and one never shared
    const id = await givenASharedVideo();
    // When something else is asked
    // Then it is refused and nothing changes
    expect((await setCapture(id, "failed")).status).toBe(400);
    expect((await setCapture(id, "ready")).status).toBe(400);
    expect((await setCapture(videoId(), "removed")).status).toBe(404);
    expect((await listed(LIST, [id]))[0]!.status).toBe("waiting");
  });
});

describe("CAP-06 the engine takes the waiting videos", () => {
  it("CAP-06 it gets only the waiting ones, the first shared first", async () => {
    // Given two waiting videos and a failed one
    const [second, first, failed] = [await givenASharedVideo(), await givenASharedVideo(), await givenASharedVideo()];
    await sharedAt(first, "2026-12-01T10:00:00.000Z");
    await failCapture(failed);
    // When the engine asks
    const list = await listed(FOR_THE_ENGINE, [first, second, failed]);
    // Then it gets them in the order they were shared
    expect(list.map((c) => c.id)).toEqual([first, second]);
  });

  it.each([["talk", talk], ["news", news]] as const)("CAP-06 a waiting video whose %s arrives is ready and leaves both lists", async (kind, build) => {
    // Given a waiting video
    const id = await givenASharedVideo();
    // When the engine sends its result
    await send(build(id));
    // Then it is no longer waiting, and sharing it says that it is ready
    expect(await listed(LIST, [id])).toEqual([]);
    expect(await listed(FOR_THE_ENGINE, [id])).toEqual([]);
    expect((await share(id)).body).toMatchObject({ status: "ready", item: { kind, status: "open" } });
  });

  it("CAP-06 a failure does not bring back a removed video nor undo a ready one", async () => {
    // Given a video removed, and one that got ready, while the engine was working
    const removed = await givenASharedVideo();
    await setCapture(removed, "removed");
    const ready = await givenASharedVideo();
    await send(talk(ready));
    // When the engine reports that they failed
    const answers = [await failCapture(removed), await failCapture(ready)];
    // Then they stay as they were
    expect(answers.map((a) => [a.status, a.body.status])).toEqual([[200, "removed"], [200, "ready"]]);
    expect(await listed(LIST, [removed, ready])).toEqual([]);
  });

  it("CAP-06 refuses a failure without a reason and one of a video that was not shared", async () => {
    // Given a waiting video and one never shared
    const id = await givenASharedVideo();
    // When a failure is reported badly
    // Then it is refused and the video is still waiting
    expect((await failCapture(id, " ")).status).toBe(400);
    expect((await failCapture(id, "x".repeat(501))).status).toBe(400);
    expect((await failCapture(videoId())).status).toBe(404);
    expect((await listed(LIST, [id]))[0]!.status).toBe("waiting");
  });
});
