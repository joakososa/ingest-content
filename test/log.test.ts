// Spec: docs/specs/log.md (LOG-*). Given-When-Then.

import { env } from "cloudflare:workers";
import { describe, expect, it } from "vitest";
import { call } from "./helpers";
import { auditRows, failCapture, getTalk, givenANewsCard, givenASharedVideo, givenATalk, keep, readUntil, send, setCapture, setNews, setTalk, share, talk, talkResult, videoId } from "./items";

const parse = (json: string | null) => (json === null ? null : JSON.parse(json));

describe("LOG-01 every change leaves a record", () => {
  it("LOG-01 an item sent by the engine and sent again with another result", async () => {
    // Given a talk sent by the engine
    const id = await givenATalk();
    // When it is sent again with another result
    await send(talk(id, { writtenAt: "2026-12-05T10:00:00Z", result: talkResult({ thesis: "Otra." }) }));
    // Then the engine's changes are recorded, with the content before and after
    const rows = await auditRows(id);
    expect(rows.map((r) => [r.actor, r.operation, r.entity])).toEqual([
      ["script", "create", "items"],
      ["script", "create", "reading"],
      ["script", "update", "items"],
    ]);
    expect(rows[0]!.before_json).toBeNull();
    expect(parse(parse(rows[2]!.before_json).result_json).thesis).toBe("Una tesis inventada.");
    expect(parse(parse(rows[2]!.after_json).result_json).thesis).toBe("Otra.");
  });

  it("LOG-01 what Joaquin does with a talk", async () => {
    // Given a talk
    const id = await givenATalk();
    const sent = (await auditRows(id)).length;
    // When he reads a section, keeps one, marks it as watched, undoes it and finishes the talk
    await readUntil(id, 100);
    await keep(id, 100);
    await keep(id, 100, true, true);
    await keep(id, 100, false);
    await setTalk(id, "done");
    // Then each change has its record, by the app
    const rows = (await auditRows(id)).slice(sent);
    expect(rows.map((r) => [r.actor, r.operation, r.entity, r.entity_id])).toEqual([
      ["pwa", "update", "reading", id],
      ["pwa", "create", "kept_sections", `${id}:100`],
      ["pwa", "update", "kept_sections", `${id}:100`],
      ["pwa", "delete", "kept_sections", `${id}:100`],
      ["pwa", "update", "reading", id],
    ]);
    expect([parse(rows[0]!.before_json).read_until, parse(rows[0]!.after_json).read_until]).toEqual([0, 100]);
    expect([parse(rows[4]!.before_json).status, parse(rows[4]!.after_json).status]).toEqual(["open", "done"]);
    expect(rows[0]!.changed_at).toBe(parse(rows[0]!.after_json).updated_at);
  });

  it("LOG-01 what happens to a shared video", async () => {
    // Given a video shared by Joaquin
    const id = await givenASharedVideo();
    // When the engine cannot process it, he sends it again, removes it and shares it once more
    await failCapture(id, "Es privado.");
    await setCapture(id, "waiting");
    await setCapture(id, "removed");
    await share(id);
    // Then each change has its record, by who made it, and the last one is the row as it was saved
    const rows = await auditRows(id);
    expect(rows.map((r) => [r.actor, r.operation, r.entity, parse(r.after_json).status])).toEqual([
      ["pwa", "create", "captures", "waiting"],
      ["script", "update", "captures", "failed"],
      ["pwa", "update", "captures", "waiting"],
      ["pwa", "delete", "captures", "removed"],
      ["pwa", "update", "captures", "waiting"],
    ]);
    expect(parse(rows[2]!.before_json).reason).toBe("Es privado.");
    expect(parse(rows[4]!.after_json)).toEqual(await env.DB.prepare("SELECT * FROM captures WHERE id = ?").bind(id).first());
  });

  it("LOG-01 the record's 'after' is the row as it was saved", async () => {
    // Given a talk with a change in each table
    const id = await givenATalk();
    await readUntil(id, 100);
    await keep(id, 100);
    // When the last record of each table is compared with its row
    const rows = await auditRows(id);
    for (const [entity, column] of [["items", "id"], ["reading", "item_id"], ["kept_sections", "item_id"]] as const) {
      const row = await env.DB.prepare(`SELECT * FROM ${entity} WHERE ${column} = ?`).bind(id).first();
      // Then they are the same
      expect(parse(rows.filter((r) => r.entity === entity).at(-1)!.after_json)).toEqual(row);
    }
  });

  it("LOG-01 a change whose record cannot be saved is not saved either", async () => {
    // Given a talk, and a record that cannot be written
    const id = await givenATalk();
    const fresh = videoId();
    await env.DB.prepare("ALTER TABLE audit_log RENAME TO audit_log_off").run();
    let answers: number[];
    try {
      // When changes are made
      answers = [
        (await readUntil(id, 100)).status,
        (await keep(id, 100)).status,
        (await send(talk(fresh))).status,
      ];
    } finally {
      await env.DB.prepare("ALTER TABLE audit_log_off RENAME TO audit_log").run();
    }
    // Then they fail and nothing changed
    expect(answers).toEqual([500, 500, 500]);
    expect(await getTalk(id)).toMatchObject({ readUntil: 0, kept: [] });
    expect((await call("GET", `/api/talks/${fresh}`)).status).toBe(404);
  });
});

describe("LOG-02 no change, no record", () => {
  it("LOG-02 repeated and refused requests leave no record", async () => {
    // Given a talk read in part, finished and with a kept section, and a seen card
    const id = await givenATalk();
    await readUntil(id, 300);
    await keep(id, 100);
    await setTalk(id, "done");
    const card = await givenANewsCard({ seen: true });
    const before = [(await auditRows(id)).length, (await auditRows(card)).length];
    // When the same is asked again, or something that is refused
    await send(talk(id));
    await readUntil(id, 300);
    await readUntil(id, 100);
    await readUntil(id, -1);
    await keep(id, 100);
    await keep(id, 300, false);
    await keep(id, 101);
    await setTalk(id, "done");
    await setTalk(id, "otro");
    await setNews(card, "done");
    // Then there are no new records
    expect([(await auditRows(id)).length, (await auditRows(card)).length]).toEqual(before);
  });

  it("LOG-02 sharing, removing or failing again leaves no record", async () => {
    // Given a removed video, a failed one and one already in the app
    const [removed, failed, ready] = [await givenASharedVideo(), await givenASharedVideo(), await givenATalk()];
    await setCapture(removed, "removed");
    await failCapture(failed);
    const count = async () => Promise.all([removed, failed, ready].map(async (id) => (await auditRows(id)).length));
    const before = await count();
    // When the same is asked again, or something that is refused
    await setCapture(removed, "removed");
    await failCapture(removed);
    await share(failed);
    await failCapture(failed, "Otra razón.");
    await share(ready);
    await setCapture(failed, "otro");
    // Then there are no new records
    expect(await count()).toEqual(before);
  });

  it("LOG-02 the same video shared twice at once leaves one record", async () => {
    // Given a video that the app does not have
    const id = videoId();
    // When it arrives twice at once
    const answers = await Promise.all([share(id), share(id)]);
    // Then it is saved once
    expect(answers.map((a) => a.status).sort()).toEqual([200, 201]);
    expect(await auditRows(id)).toHaveLength(1);
  });

  it("LOG-02 two identical requests at the same time leave one record", async () => {
    // Given a talk
    const id = await givenATalk();
    const before = (await auditRows(id)).length;
    // When the same progress arrives twice at once
    const answers = await Promise.all([readUntil(id, 100), readUntil(id, 100)]);
    // Then both are accepted and only one is recorded
    expect(answers.map((a) => a.status)).toEqual([200, 200]);
    expect(await auditRows(id)).toHaveLength(before + 1);
  });
});
