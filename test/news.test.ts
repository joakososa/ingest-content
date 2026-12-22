// Spec: docs/specs/news.md (NEWS-*). Given-When-Then.

import { describe, expect, it } from "vitest";
import { call } from "./helpers";
import { givenANewsCard, givenATalk, idsIn, news, setNews } from "./items";

describe("NEWS-01 the news list", () => {
  it("NEWS-01 lists the cards not seen, the last added first, with their contents", async () => {
    // Given two cards added on different days, sent in the other order
    const newer = await givenANewsCard({ addedAt: "2026-12-09T10:00:00Z" });
    const older = await givenANewsCard({ addedAt: "2026-12-03T10:00:00Z" });
    // When the list is read
    const list = (await call("GET", "/api/news")).body as { video: { id: string } }[];
    // Then the last added is first, and a card has the video's data, the summary and the facts
    expect(await idsIn("/api/news", [older, newer])).toEqual([newer, older]);
    const sent = news(newer);
    expect(list.find((card) => card.video.id === newer)).toEqual({
      video: sent.video,
      addedAt: "2026-12-09T10:00:00.000Z",
      status: "open",
      summary: "Un resumen inventado.",
      facts: [{ t: 12, text: "Un hecho inventado." }],
    });
  });

  it("NEWS-01 a card marked as seen moves to the seen ones, and can be unmarked", async () => {
    // Given a card
    const id = await givenANewsCard();
    // When it is marked as seen
    const seen = await setNews(id, "done");
    // Then it leaves the list and is among the seen ones
    expect(seen.body.status).toBe("done");
    expect(await idsIn("/api/news", [id])).toEqual([]);
    expect(await idsIn("/api/news?status=done", [id])).toEqual([id]);
    // And when it is unmarked it goes back
    await setNews(id, "open");
    expect(await idsIn("/api/news", [id])).toEqual([id]);
  });

  it("NEWS-01 refuses a status that a card cannot have, and a card that does not exist", async () => {
    // Given a card and a talk
    const id = await givenANewsCard();
    const talkId = await givenATalk();
    // When the status is not one of a card, or the id is not of a card
    // Then it is refused
    expect((await setNews(id, "discarded")).status).toBe(400);
    expect((await call("GET", "/api/news?status=otro")).status).toBe(400);
    expect((await setNews("no-existe-0", "done")).status).toBe(404);
    expect((await setNews(talkId, "done")).status).toBe(404);
  });
});
