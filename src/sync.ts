// Receiving the engine's results (docs/specs/sync.md, ADR-0020). The only code that writes `items`. What Joaquin did
// with an item (src/reading.ts) is created with it and never touched again from here (ADR-0021).

import { Validator, type Schema } from "@cfworker/json-schema";
import { auditIfChanged } from "./core/audit";
import { invalid, type Result } from "./result";
import { SYNC_ITEM_SCHEMA, type SyncItem } from "./sync-schema";

export interface ItemRow {
  id: string;
  kind: "news" | "talk";
  url: string;
  title: string;
  channel: string;
  published_on: string;
  duration: number;
  added_at: string;
  result_json: string;
  result_written_at: string;
  created_at: string;
  updated_at: string;
}

export interface SyncedItem {
  id: string;
  writtenAt: string;
}

const validator = new Validator(SYNC_ITEM_SCHEMA as Schema, "2020-12");

/** Why the item cannot be saved, or null. */
function problemOf(id: string, body: unknown): string | null {
  const checked = validator.validate(body);
  if (!checked.valid) {
    // The last error is the most specific one; it names the place, never the content.
    const last = checked.errors.at(-1);
    return `The item does not match the contract at ${last?.instanceLocation ?? "#"} (${last?.keyword ?? "schema"})`;
  }
  const { video, addedAt, writtenAt, result } = body as SyncItem;
  if (video.id !== id) return "video.id is not the id of the address";
  if ([addedAt, writtenAt].some((date) => Number.isNaN(Date.parse(date)))) return "A date does not exist";

  const seconds =
    result.kind === "news"
      ? result.facts.map((fact) => fact.t)
      : [...result.sections, ...result.quality.ads, ...result.quality.needsImage].map((moment) => moment.t);
  if (seconds.some((t) => t > video.duration)) return "A second is beyond the end of the video";
  if (result.kind === "talk") {
    // Reading progress is a second of the video (ADR-0021): it needs every section to last something.
    const starts = result.sections.map((section) => section.t);
    if (new Set(starts).size !== starts.length) return "Two sections start at the same second";
    if (starts.includes(video.duration)) return "A section starts at the end of the video";
  }
  return null;
}

export async function listSyncedItems(db: D1Database): Promise<SyncedItem[]> {
  const { results } = await db
    .prepare("SELECT id, result_written_at AS writtenAt FROM items ORDER BY id")
    .all<SyncedItem>();
  return results;
}

/** Creates the item, or replaces its content if the result is another one (SYNC-01). */
export async function syncItem(
  db: D1Database,
  id: string,
  body: unknown,
  now: Date = new Date(),
): Promise<Result<SyncedItem>> {
  const problem = problemOf(id, body);
  if (problem !== null) return invalid(problem);

  const { video, seen, result, ...dates } = body as SyncItem;
  const ts = now.toISOString();
  const writtenAt = new Date(dates.writtenAt).toISOString();
  const row: ItemRow = {
    id,
    kind: result.kind,
    url: video.url,
    title: video.title,
    channel: video.channel,
    published_on: video.publishedOn,
    duration: video.duration,
    added_at: new Date(dates.addedAt).toISOString(),
    result_json: JSON.stringify(result),
    result_written_at: writtenAt,
    created_at: ts,
    updated_at: ts,
  };
  const value: SyncedItem = { id, writtenAt };

  const reading = { item_id: id, status: seen ? "done" : "open", read_until: 0, updated_at: ts };
  const audit = { changedAt: ts, actor: "script", entityId: id } as const;
  const [insert] = await db.batch([
    db
      .prepare(
        `INSERT OR IGNORE INTO items (id, kind, url, title, channel, published_on, duration, added_at, result_json,
           result_written_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      )
      .bind(
        row.id, row.kind, row.url, row.title, row.channel, row.published_on, row.duration, row.added_at,
        row.result_json, row.result_written_at, row.created_at, row.updated_at,
      ),
    auditIfChanged(db, { ...audit, operation: "create", entity: "items", before: null, after: row }),
    db
      .prepare("INSERT OR IGNORE INTO reading (item_id, status, read_until, updated_at) VALUES (?, ?, ?, ?)")
      .bind(reading.item_id, reading.status, reading.read_until, reading.updated_at),
    auditIfChanged(db, { ...audit, operation: "create", entity: "reading", before: null, after: reading }),
  ]);
  if (insert?.meta.changes === 1) return { ok: true, value, created: true };

  const before = await db.prepare("SELECT * FROM items WHERE id = ?").bind(id).first<ItemRow>();
  if (!before || before.result_written_at === writtenAt) return { ok: true, value };

  const after: ItemRow = { ...row, created_at: before.created_at };
  await db.batch([
    // Only over the content that was read: if the same result arrives twice at once, the second changes nothing.
    db
      .prepare(
        `UPDATE items SET kind = ?, url = ?, title = ?, channel = ?, published_on = ?, duration = ?, added_at = ?,
           result_json = ?, result_written_at = ?, updated_at = ? WHERE id = ? AND result_written_at = ?`,
      )
      .bind(
        after.kind, after.url, after.title, after.channel, after.published_on, after.duration, after.added_at,
        after.result_json, after.result_written_at, after.updated_at, id, before.result_written_at,
      ),
    auditIfChanged(db, { ...audit, operation: "update", entity: "items", before, after }),
  ]);
  return { ok: true, value };
}
