// Spec: docs/specs/sync.md (SYNC-*). Given-When-Then.

import { env } from "cloudflare:workers";
import { describe, expect, it } from "vitest";
import { call } from "./helpers";
import { DURATION, getTalk, givenANewsCard, givenATalk, idsIn, news, newsResult, section, send, setNews, talk, talkResult, videoId } from "./items";

describe("SYNC-01 what the engine processes appears in the app", () => {
  it("SYNC-01 a sent talk and a sent news card appear in their lists", async () => {
    // Given a talk and a news card processed on the PC
    // When the script sends them
    const talkId = await givenATalk();
    const newsId = await givenANewsCard();
    // Then each one is in its own list and not in the other
    expect(await idsIn("/api/talks", [talkId, newsId])).toEqual([talkId]);
    expect(await idsIn("/api/news", [talkId, newsId])).toEqual([newsId]);
  });

  it("SYNC-01 sending the same result again duplicates and changes nothing", async () => {
    // Given a talk already sent
    const id = await givenATalk();
    const before = await env.DB.prepare("SELECT * FROM items WHERE id = ?").bind(id).first();
    // When it is sent again
    const again = await send(talk(id));
    // Then it answers as existing and its row is untouched
    expect(again.status).toBe(200);
    expect(await idsIn("/api/talks", [id])).toEqual([id]);
    expect(await env.DB.prepare("SELECT * FROM items WHERE id = ?").bind(id).first()).toEqual(before);
  });

  it("SYNC-01 a result written again replaces the previous one", async () => {
    // Given a talk already sent
    const id = await givenATalk();
    // When it is processed again and sent
    const res = await send(talk(id, { writtenAt: "2026-12-05T10:00:00Z", result: talkResult({ thesis: "Otra tesis." }) }));
    // Then the app shows the new one
    expect(res.status).toBe(200);
    expect(res.body).toEqual({ id, writtenAt: "2026-12-05T10:00:00.000Z" });
    expect((await getTalk(id)).thesis).toBe("Otra tesis.");
  });

  it("SYNC-01 the script can ask which results the app has, whatever the offset of their date", async () => {
    // Given a result dated in Argentina time, as the engine does
    const id = await givenATalk({ writtenAt: "2026-12-02T07:00:00-03:00" });
    // When the script asks what the app has, and sends it again dated in UTC
    const list = (await call("GET", "/api/sync/items")).body as { id: string; writtenAt: string }[];
    const again = await send(talk(id, { writtenAt: "2026-12-02T10:00:00Z", result: talkResult({ thesis: "No debería entrar." }) }));
    // Then it is listed with that moment, and it counts as the same result
    expect(list.find((item) => item.id === id)).toEqual({ id, writtenAt: "2026-12-02T10:00:00.000Z" });
    expect(again.status).toBe(200);
    expect((await getTalk(id)).thesis).toBe("Una tesis inventada.");
  });

  const other = videoId();
  it.each([
    ["not an object", () => ["x"]],
    ["the id of another video", (id: string) => ({ ...talk(id), video: talk(other).video })],
    ["no result", (id: string) => ({ ...talk(id), result: undefined })],
    ["a talk without sections", (id: string) => talk(id, { result: talkResult({ sections: [] }) })],
    ["a talk with the fields of a news card", (id: string) => talk(id, { result: { ...newsResult(), kind: "talk" } })],
    ["a date without offset", (id: string) => talk(id, { writtenAt: "2026-12-02T10:00:00" })],
    ["a date that does not exist", (id: string) => talk(id, { addedAt: "2026-13-40T10:00:00Z" })],
    ["a link that is not https", (id: string) => ({ ...talk(id), video: { ...talk(id).video, url: "javascript:alert(1)" } })],
    ["a section beyond the end of the video", (id: string) => talk(id, { result: talkResult({ sections: [section(DURATION + 1, "x")] }) })],
    ["a section that starts at the end of the video", (id: string) => talk(id, { result: talkResult({ sections: [section(DURATION, "x")] }) })],
    ["two sections at the same second", (id: string) => talk(id, { result: talkResult({ sections: [section(5, "a"), section(5, "b")] }) })],
    ["a fact beyond the end of the video", (id: string) => news(id, { result: newsResult({ facts: [{ t: DURATION + 1, text: "x" }] }) })],
  ])("SYNC-01 refuses an item with %s and saves nothing", async (_label, build) => {
    // Given an item that breaks the contract
    const id = videoId();
    // When it is sent
    const res = await call("PUT", `/api/sync/items/${id}`, { body: build(id) });
    // Then it is refused, saying why, and nothing is saved
    expect(res.status).toBe(400);
    expect(res.body.error).toEqual(expect.any(String));
    expect(await env.DB.prepare("SELECT id FROM items WHERE id = ?").bind(id).first()).toBeNull();
  });
});

describe("SYNC-02 what was processed before", () => {
  it("SYNC-02 an item marked as seen on the PC arrives as seen", async () => {
    // Given a news card and a talk marked as seen in the local viewer
    // When they are sent for the first time
    const newsId = await givenANewsCard({ seen: true });
    const talkId = await givenATalk({ seen: true });
    // Then the card is among the seen ones and the talk among the finished ones, and not in the lists to read
    expect(await idsIn("/api/news?status=done", [newsId])).toEqual([newsId]);
    expect(await idsIn("/api/talks?status=done", [talkId])).toEqual([talkId]);
    expect(await idsIn("/api/news", [newsId])).toEqual([]);
    expect(await idsIn("/api/talks", [talkId])).toEqual([]);
  });

  it("SYNC-02 after the first time the app's own mark wins", async () => {
    // Given a card that arrived as seen and that Joaquin unmarked in the app
    const id = await givenANewsCard({ seen: true });
    await setNews(id, "open");
    // When it is processed again and sent, still seen on the PC
    await send(news(id, { seen: true, writtenAt: "2026-12-05T10:00:00Z" }));
    // Then it stays as he left it in the app
    expect(await idsIn("/api/news", [id])).toEqual([id]);
  });

  it.each([
    ["the item", (id: string) => ({ ...talk(id), transcript: "[00:00] texto" })],
    ["the video", (id: string) => ({ ...talk(id), video: { ...talk(id).video, transcript: "[00:00] texto" } })],
    ["the result", (id: string) => talk(id, { result: talkResult({ transcript: "[00:00] texto" }) })],
    ["a section", (id: string) => talk(id, { result: talkResult({ sections: [{ ...section(0, "a"), long: "texto" }] }) })],
  ])("SYNC-02 a transcript, or any unknown field, in %s is refused", async (_label, build) => {
    // Given an item with a field that the contract does not have
    const id = videoId();
    // When it is sent
    // Then it is refused, so a transcript cannot get in by mistake
    expect((await call("PUT", `/api/sync/items/${id}`, { body: build(id) })).status).toBe(400);
  });
});
