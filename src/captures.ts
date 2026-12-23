// Videos shared from the phone, until the engine processes them (docs/specs/capture.md, ADR-0023). The only code that
// writes `captures`. A video is ready when it has a row in `items`, whatever its row here says.

import type { Actor } from "./core/audit";
import type { Status } from "./reading";
import { invalid, notFound, type Result } from "./result";
import { save, untilDone } from "./write";

type Stored = "waiting" | "failed" | "removed";

interface CaptureRow {
  id: string;
  title: string | null;
  shared_at: string;
  status: Stored;
  reason: string | null;
  updated_at: string;
}

export interface Capture {
  id: string;
  title: string | null;
  sharedAt: string | null;
  status: Stored | "ready";
  reason: string | null;
  item: { kind: "news" | "talk"; status: Status } | null;
}

const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;
const MAX_TITLE = 300;
const MAX_REASON = 500;

const isText = (value: unknown, max: number): value is string =>
  typeof value === "string" && /\S/.test(value) && value.length <= max;

const captureOf = (row: CaptureRow): Capture => ({
  id: row.id,
  title: row.title,
  sharedAt: row.shared_at,
  status: row.status,
  reason: row.reason,
  item: null,
});

const rowOf = (db: D1Database, id: string) =>
  db.prepare("SELECT * FROM captures WHERE id = ?").bind(id).first<CaptureRow>();

/** The video as Joaquin sees it, or null if the app knows nothing of it. */
async function getCapture(db: D1Database, id: string): Promise<Capture | null> {
  const row = await rowOf(db, id);
  const item = await db
    .prepare("SELECT items.kind, items.title, reading.status FROM items JOIN reading ON reading.item_id = items.id WHERE items.id = ?")
    .bind(id)
    .first<{ kind: "news" | "talk"; title: string; status: Status }>();
  if (!item) return row && captureOf(row);
  return {
    id,
    title: item.title,
    sharedAt: row?.shared_at ?? null,
    status: "ready",
    reason: null,
    item: { kind: item.kind, status: item.status },
  };
}

async function list(db: D1Database, statuses: Stored[], order: "ASC" | "DESC"): Promise<Capture[]> {
  const { results } = await db
    .prepare(
      `SELECT * FROM captures WHERE status IN (${statuses.map(() => "?").join(", ")})
         AND NOT EXISTS (SELECT 1 FROM items WHERE items.id = captures.id)
       ORDER BY shared_at ${order}, id`,
    )
    .bind(...statuses)
    .all<CaptureRow>();
  return results.map(captureOf);
}

/** What Joaquin sees (CAP-05). */
export const listCaptures = (db: D1Database) => list(db, ["waiting", "failed"], "DESC");

/** What the engine has to process (CAP-06). */
export const listWaiting = (db: D1Database) => list(db, ["waiting"], "ASC");

/** Applies `change` over the row that was read; `null` = leave it as it is. Answers whether the video was shared. */
async function updateCapture(
  db: D1Database,
  id: string,
  actor: Actor,
  change: (row: CaptureRow) => Partial<CaptureRow> | null,
  now: Date,
): Promise<boolean> {
  let known = true;
  await untilDone(async () => {
    const before = await rowOf(db, id);
    known = before !== null;
    const changes = before && change(before);
    if (!changes) return true;
    const after: CaptureRow = { ...before, ...changes, updated_at: now.toISOString() };
    return save(
      db,
      db
        .prepare(
          `UPDATE captures SET title = ?, shared_at = ?, status = ?, reason = ?, updated_at = ?
           WHERE id = ? AND status = ? AND shared_at = ?`,
        )
        .bind(after.title, after.shared_at, after.status, after.reason, after.updated_at, id, before.status, before.shared_at),
      {
        changedAt: after.updated_at,
        actor,
        operation: after.status === "removed" ? "delete" : "update",
        entity: "captures",
        entityId: id,
        before,
        after,
      },
    );
  });
  return known;
}

/** Joaquin shares a video (CAP-01, CAP-03). Only a new or a removed one becomes waiting. */
export async function shareVideo(db: D1Database, id: string, title: unknown, now = new Date()): Promise<Result<Capture>> {
  if (!VIDEO_ID.test(id)) return invalid("Not the id of a YouTube video");
  if (title !== null && !isText(title, MAX_TITLE)) return invalid(`title must be null or a text of up to ${MAX_TITLE} characters`);

  const known = await getCapture(db, id);
  if (known && known.status !== "removed") return { ok: true, value: known };

  const ts = now.toISOString();
  const row: CaptureRow = { id, title, shared_at: ts, status: "waiting", reason: null, updated_at: ts };
  let created = false;
  if (known) {
    await updateCapture(db, id, "pwa", (before) => {
      created = before.status === "removed";
      return created ? row : null;
    }, now);
  } else {
    created = await save(
      db,
      db
        .prepare("INSERT OR IGNORE INTO captures (id, title, shared_at, status, reason, updated_at) VALUES (?, ?, ?, ?, ?, ?)")
        .bind(row.id, row.title, row.shared_at, row.status, row.reason, row.updated_at),
      { changedAt: ts, actor: "pwa", operation: "create", entity: "captures", entityId: id, before: null, after: row },
    );
  }
  return { ok: true, value: (await getCapture(db, id))!, created };
}

/** Joaquin removes a video from the list, or sends a failed one to be processed again (CAP-05). */
export async function setCaptureStatus(
  db: D1Database,
  id: string,
  status: "waiting" | "removed",
  now = new Date(),
): Promise<Result<Capture>> {
  const known = await updateCapture(db, id, "pwa", (row) => (row.status === status ? null : { status, reason: null }), now);
  return known ? { ok: true, value: (await getCapture(db, id))! } : notFound;
}

/** The engine could not process a video (CAP-06). It changes only one that is still waiting. */
export async function failCapture(db: D1Database, id: string, reason: unknown, now = new Date()): Promise<Result<Capture>> {
  if (!isText(reason, MAX_REASON)) return invalid(`reason must be a text of up to ${MAX_REASON} characters`);
  const capture = await getCapture(db, id);
  if (!capture) return notFound;
  if (capture.status !== "waiting") return { ok: true, value: capture };
  await updateCapture(db, id, "script", (row) => (row.status === "waiting" ? { status: "failed", reason } : null), now);
  return { ok: true, value: (await getCapture(db, id))! };
}
