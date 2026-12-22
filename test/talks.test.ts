// Spec: docs/specs/talks.md (TALK-*), the part of the API. Given-When-Then.

import { describe, expect, it } from "vitest";
import { call } from "./helpers";
import { DURATION, SECTIONS, getTalk, givenANewsCard, givenATalk, idsIn, keep, readUntil, section, send, setTalk, talk, talkResult } from "./items";

type Section = { t: number; until: number; title: string };
type Talk = { sections: Section[]; readUntil: number; kept: { t: number; title: string; watchedAt: string | null }[]; status: string };

/** Where the app opens the talk: the first section not read (ADR-0021). */
const firstUnread = (t: Talk) => t.sections.find((s) => s.until > t.readUntil)?.title ?? null;
const keptGroup = async (id: string) =>
  ((await call("GET", "/api/kept")).body as { video: { id: string }; sections: Talk["kept"] }[]).find((g) => g.video.id === id);

/** The same talk processed again, split in other sections. */
const processedAgain = (id: string, sections: ReturnType<typeof section>[]) =>
  send(talk(id, { writtenAt: "2026-12-05T10:00:00Z", result: talkResult({ sections }) }));

describe("choosing a talk", () => {
  it("TALK-01 lists the talks with the video's data, the thesis and the titles of the sections", async () => {
    // Given a talk
    const id = await givenATalk();
    // When the list is read
    const list = (await call("GET", "/api/talks")).body as { video: { id: string } }[];
    // Then it has what Joaquin needs to choose
    expect(list.find((t) => t.video.id === id)).toEqual({
      video: talk(id).video,
      addedAt: "2026-12-01T10:00:00.000Z",
      status: "open",
      talkType: "conference",
      speakers: ["Oradora Inventada"],
      thesis: "Una tesis inventada.",
      sectionTitles: ["Introducción", "Desarrollo", "Cierre"],
      readUntil: 0,
    });
  });

  it("TALK-01 a discarded talk leaves the list and can be recovered with its progress", async () => {
    // Given a talk read in part
    const id = await givenATalk();
    await readUntil(id, 100);
    // When it is discarded
    await setTalk(id, "discarded");
    // Then it is only among the discarded ones
    expect(await idsIn("/api/talks", [id])).toEqual([]);
    expect(await idsIn("/api/talks?status=discarded", [id])).toEqual([id]);
    // And when it is recovered it is back where he left it
    expect((await setTalk(id, "open")).body).toMatchObject({ status: "open", readUntil: 100 });
    expect(await idsIn("/api/talks", [id])).toEqual([id]);
  });

  it("TALK-07 lists the started talks first and then the rest, the last added first", async () => {
    // Given four talks, the two oldest already started
    const [a, b, c, d] = [
      await givenATalk({ addedAt: "2026-12-01T10:00:00Z" }),
      await givenATalk({ addedAt: "2026-12-02T10:00:00Z" }),
      await givenATalk({ addedAt: "2026-12-03T10:00:00Z" }),
      await givenATalk({ addedAt: "2026-12-04T10:00:00Z" }),
    ];
    await readUntil(a, 100);
    await readUntil(b, 100);
    // When the list is read
    // Then the started ones come first
    expect(await idsIn("/api/talks", [a, b, c, d])).toEqual([b, a, d, c]);
  });
});

describe("reading a talk", () => {
  it("TALK-02 a talk has its sections in the order of the video, where each one ends, and its quality", async () => {
    // Given a sheet whose sections came out of order
    const id = await givenATalk({ result: talkResult({ sections: [SECTIONS[2], SECTIONS[0], SECTIONS[1]] }) });
    // When the talk is read
    const body = await getTalk(id);
    // Then they are in order, each until the next one, and the last until the end of the video
    expect(body.sections.map((s: Section) => [s.title, s.t, s.until])).toEqual([
      ["Introducción", 0, 100],
      ["Desarrollo", 100, 300],
      ["Cierre", 300, DURATION],
    ]);
    expect(body.quality).toEqual(talkResult().quality);
  });

  it("TALK-03 the talk continues at the first section not read", async () => {
    // Given a talk not started
    const id = await givenATalk();
    expect(firstUnread(await getTalk(id))).toBe("Introducción");
    // When he goes on section by section
    // Then it opens at the next one each time, and at none when all are read
    for (const next of ["Desarrollo", "Cierre", null]) {
      const current = (await getTalk(id)) as Talk;
      const { until } = current.sections.find((s) => s.until > current.readUntil)!;
      expect(firstUnread((await readUntil(id, until)).body)).toBe(next);
    }
  });

  it("TALK-03 progress never goes back, so a late answer from another device loses nothing", async () => {
    // Given a talk read up to 300
    const id = await givenATalk();
    await readUntil(id, 300);
    // When another device says it was read up to 100
    const res = await readUntil(id, 100);
    // Then it stays at 300
    expect(res.status).toBe(200);
    expect(res.body.readUntil).toBe(300);
  });

  it.each([
    ["beyond the end of the video", DURATION + 1],
    ["negative", -1],
    ["not whole", 1.5],
    ["a text", "100"],
  ])("TALK-03 refuses a progress that is %s", async (_label, second) => {
    // Given a talk
    const id = await givenATalk();
    // When the progress makes no sense
    // Then it is refused and nothing changes
    expect((await readUntil(id, second)).status).toBe(400);
    expect((await getTalk(id)).readUntil).toBe(0);
  });

  it("TALK-06 a talk finished without reading the rest leaves the list and can be recovered", async () => {
    // Given a talk read in part, with a kept section
    const id = await givenATalk();
    await readUntil(id, 100);
    await keep(id, 100);
    // When it is finished
    await setTalk(id, "done");
    // Then it leaves the list, and its kept section stays in Para ver
    expect(await idsIn("/api/talks", [id])).toEqual([]);
    expect(await idsIn("/api/talks?status=done", [id])).toEqual([id]);
    expect((await keptGroup(id))?.sections).toHaveLength(1);
    // And when it is recovered it continues where it was
    expect(firstUnread((await setTalk(id, "open")).body)).toBe("Desarrollo");
  });

  it("TALK-06 refuses an unknown status, an unknown field and a talk that does not exist", async () => {
    // Given a talk and a news card
    const id = await givenATalk();
    const newsId = await givenANewsCard();
    // When the request is wrong
    // Then it is refused
    expect((await setTalk(id, "otro")).status).toBe(400);
    expect((await call("PUT", `/api/talks/${id}/status`, { body: { status: "done", x: 1 } })).status).toBe(400);
    expect((await call("GET", "/api/talks?status=otro")).status).toBe(400);
    expect((await setTalk("no-existe-0", "done")).status).toBe(404);
    expect((await call("GET", `/api/talks/${newsId}`)).status).toBe(404);
  });
});

describe("keeping sections to watch", () => {
  it("TALK-04 a section can be kept and the mark undone", async () => {
    // Given a talk
    const id = await givenATalk();
    // When a section is kept
    const kept = await keep(id, 100);
    // Then the talk says so, with the section's title, and his progress does not change
    expect(kept.body.kept).toEqual([{ t: 100, title: "Desarrollo", keptAt: expect.any(String), watchedAt: null }]);
    expect(kept.body.readUntil).toBe(0);
    // And when it is undone it is no longer kept
    expect((await keep(id, 100, false)).body.kept).toEqual([]);
    expect(await keptGroup(id)).toBeUndefined();
    // And it can be kept again
    expect((await keep(id, 100)).body.kept).toHaveLength(1);
  });

  it("TALK-04 undoing a mark that does not exist changes nothing", async () => {
    // Given a talk with nothing kept
    const id = await givenATalk();
    // When a mark is undone
    const res = await keep(id, 100, false);
    // Then it answers the talk as it is
    expect(res.status).toBe(200);
    expect(res.body.kept).toEqual([]);
  });

  it("TALK-05 Para ver groups the kept sections by video, the last kept video first", async () => {
    // Given two talks with kept sections, marked out of order
    const first = await givenATalk();
    const second = await givenATalk();
    await keep(first, 300);
    await keep(first, 0);
    await new Promise((resolve) => setTimeout(resolve, 5));
    await keep(second, 100);
    // When Para ver is read
    // Then each video is once, the last one first, with its sections in the order of the video
    expect(await idsIn("/api/kept", [first, second])).toEqual([second, first]);
    expect((await keptGroup(first))!.sections.map((s) => s.t)).toEqual([0, 300]);
    expect(await keptGroup(first)).toMatchObject({ video: talk(first).video });
  });

  it("TALK-05 a kept section can be marked as watched and unmarked, keeping when it was kept", async () => {
    // Given a kept section
    const id = await givenATalk();
    const { keptAt } = (await keep(id, 100)).body.kept[0];
    // When it is marked as watched
    const watched = (await keep(id, 100, true, true)).body.kept[0];
    // Then it stays in Para ver as watched
    expect(watched).toMatchObject({ keptAt, watchedAt: expect.any(String) });
    expect((await keptGroup(id))!.sections).toHaveLength(1);
    // And it can be unmarked
    expect((await keep(id, 100)).body.kept[0]).toMatchObject({ keptAt, watchedAt: null });
  });

  it("TALK-05 refuses a watched section that is not kept, a second without a section and a wrong body", async () => {
    // Given a talk
    const id = await givenATalk();
    // When the request makes no sense
    // Then it is refused
    expect((await keep(id, 100, false, true)).status).toBe(400);
    expect((await call("PUT", `/api/talks/${id}/kept/100`, { body: { kept: true } })).status).toBe(400);
    expect((await keep(id, 101)).status).toBe(404);
    expect((await keep("no-existe-0", 100)).status).toBe(404);
    expect((await call("PUT", `/api/talks/${id}/kept/abc`, { body: { kept: true, watched: false } })).status).toBe(404);
  });
});

describe("TALK-08 a talk processed again", () => {
  it("TALK-08 continues at the same second, even with other sections", async () => {
    // Given a talk read up to 300 (its first two sections)
    const id = await givenATalk();
    await readUntil(id, 300);
    // When it is processed again and split in other sections
    await processedAgain(id, [section(0, "A"), section(150, "B"), section(300, "C"), section(450, "D")]);
    // Then it continues at the one that starts at 300
    const body = await getTalk(id);
    expect(body.readUntil).toBe(300);
    expect(firstUnread(body)).toBe("C");
  });

  it("TALK-08 a new section read only in part is shown again", async () => {
    // Given a talk read up to 300
    const id = await givenATalk();
    await readUntil(id, 300);
    // When a new section goes from 200 to 450
    await processedAgain(id, [section(0, "A"), section(200, "B"), section(450, "C")]);
    // Then it continues at that one
    expect(firstUnread(await getTalk(id))).toBe("B");
  });

  it("TALK-08 the kept sections stay, with their second and title, and can still be watched or undone", async () => {
    // Given a kept section that starts at 100
    const id = await givenATalk();
    await keep(id, 100);
    // When the talk is processed again and no section starts there
    await processedAgain(id, [section(0, "A"), section(250, "B")]);
    // Then it is still kept, with the title it had
    expect((await getTalk(id)).kept).toMatchObject([{ t: 100, title: "Desarrollo" }]);
    expect((await keptGroup(id))!.sections).toHaveLength(1);
    // And its marks still work
    expect((await keep(id, 100, true, true)).body.kept[0]).toMatchObject({ title: "Desarrollo", watchedAt: expect.any(String) });
    expect((await keep(id, 100, false)).body.kept).toEqual([]);
  });

  it("TALK-08 a finished talk stays finished", async () => {
    // Given a finished talk
    const id = await givenATalk();
    await setTalk(id, "done");
    // When it is processed again
    await processedAgain(id, [section(0, "A")]);
    // Then it does not come back to the list
    expect(await idsIn("/api/talks", [id])).toEqual([]);
  });
});
