// What Joaquin reads and what he does with it: the lists, a talk, his progress and the kept sections
// (docs/specs/news.md, docs/specs/talks.md, ADR-0021). The only code that changes `reading` and `kept_sections`
// after an item is created.

import { auditIfChanged, type AuditEntry } from "./core/audit";
import { invalid, notFound, type Result } from "./result";
import type { NewsResult, TalkResult, Video } from "./sync-schema";
import type { ItemRow } from "./sync";

export type Status = "open" | "done" | "discarded";
export const NEWS_STATUSES: readonly Status[] = ["open", "done"];
export const TALK_STATUSES: readonly Status[] = ["open", "done", "discarded"];

interface ReadingRow {
  item_id: string;
  status: Status;
  read_until: number;
  updated_at: string;
}
interface KeptRow {
  item_id: string;
  t: number;
  title: string;
  kept_at: string;
  watched_at: string | null;
  removed_at: string | null;
}
type JoinedRow = ItemRow & Pick<ReadingRow, "status" | "read_until">;

// ---------- answers (docs/contracts/openapi.yaml) ----------

const videoOf = (row: ItemRow): Video => ({
  id: row.id,
  url: row.url,
  title: row.title,
  channel: row.channel,
  publishedOn: row.published_on,
  duration: row.duration,
});

const keptOf = (row: Pick<KeptRow, "t" | "title" | "kept_at" | "watched_at">) => ({ t: row.t, title: row.title, keptAt: row.kept_at, watchedAt: row.watched_at });

/** The sections in the order of the video, each one until the next one starts, the last until the end. */
function sectionsOf(row: ItemRow) {
  const sections = (JSON.parse(row.result_json) as TalkResult).sections.toSorted((a, b) => a.t - b.t);
  return sections.map((section, i) => ({ ...section, until: sections[i + 1]?.t ?? row.duration }));
}

function newsOf(row: JoinedRow) {
  const { summary, facts } = JSON.parse(row.result_json) as NewsResult;
  // A talk that was discarded and then processed again as news counts as seen.
  return { video: videoOf(row), addedAt: row.added_at, status: row.status === "open" ? "open" : "done", summary, facts };
}

function talkHeaderOf(row: JoinedRow) {
  const { talkType, speakers, thesis } = JSON.parse(row.result_json) as TalkResult;
  return { video: videoOf(row), addedAt: row.added_at, status: row.status, talkType, speakers, thesis, readUntil: row.read_until };
}

function talkOf(row: JoinedRow, kept: KeptRow[]) {
  const { quality } = JSON.parse(row.result_json) as TalkResult;
  return { ...talkHeaderOf(row), sections: sectionsOf(row), quality, kept: kept.map(keptOf) };
}

export type News = ReturnType<typeof newsOf>;
export type Talk = ReturnType<typeof talkOf>;

// ---------- reading ----------

const JOINED = "SELECT items.*, reading.status, reading.read_until FROM items JOIN reading ON reading.item_id = items.id";

const itemOfKind = (db: D1Database, id: string, kind: "news" | "talk") =>
  db.prepare(`${JOINED} WHERE items.id = ? AND items.kind = ?`).bind(id, kind).first<JoinedRow>();

export async function listNews(db: D1Database, status: Status): Promise<News[]> {
  const { results } = await db
    .prepare(`${JOINED} WHERE items.kind = 'news' AND (reading.status = 'open') = ? ORDER BY items.added_at DESC, items.id`)
    .bind(status === "open" ? 1 : 0)
    .all<JoinedRow>();
  return results.map(newsOf);
}

/** Started ones first, then the last added first (TALK-07). */
export async function listTalks(db: D1Database, status: Status) {
  const { results } = await db
    .prepare(
      `${JOINED} WHERE items.kind = 'talk' AND reading.status = ?
       ORDER BY reading.read_until > 0 DESC, items.added_at DESC, items.id`,
    )
    .bind(status)
    .all<JoinedRow>();
  return results.map((row) => ({ ...talkHeaderOf(row), sectionTitles: sectionsOf(row).map((section) => section.title) }));
}

export async function getTalk(db: D1Database, id: string): Promise<Result<Talk>> {
  const row = await itemOfKind(db, id, "talk");
  if (!row) return notFound;
  const { results } = await db
    .prepare("SELECT * FROM kept_sections WHERE item_id = ? AND removed_at IS NULL ORDER BY t")
    .bind(id)
    .all<KeptRow>();
  return { ok: true, value: talkOf(row, results) };
}

/** Para ver: the video with the last section kept first; inside a video, in its order (TALK-05). */
export async function listKept(db: D1Database) {
  // Two tables with a `title`: the section's is read under another name.
  const { results } = await db
    .prepare(
      `SELECT items.*, k.t, k.title AS section_title, k.kept_at, k.watched_at
       FROM kept_sections AS k JOIN items ON items.id = k.item_id WHERE k.removed_at IS NULL
       ORDER BY MAX(k.kept_at) OVER (PARTITION BY k.item_id) DESC, k.item_id, k.t`,
    )
    .all<ItemRow & Pick<KeptRow, "t" | "kept_at" | "watched_at"> & { section_title: string }>();
  const groups = new Map<string, { video: Video; sections: ReturnType<typeof keptOf>[] }>();
  for (const row of results) {
    const group = groups.get(row.id) ?? { video: videoOf(row), sections: [] };
    group.sections.push(keptOf({ ...row, title: row.section_title }));
    groups.set(row.id, group);
  }
  return [...groups.values()];
}

// ---------- writing ----------
// Each write says the final value (ADR-0021) and only applies over the row that was read, so its record has the real
// "before" (LOG-01). If another request got in between, it reads again.

const ATTEMPTS = 5;

/** Runs `attempt` until it answers true: nothing to change, or changed. */
async function untilDone(attempt: () => Promise<boolean>): Promise<void> {
  for (let i = 0; i < ATTEMPTS; i++) if (await attempt()) return;
  throw new Error("Too many changes at the same time");
}

/** Saves a change and its record together; false if the statement changed nothing. */
async function save(db: D1Database, statement: D1PreparedStatement, entry: Omit<AuditEntry, "actor">): Promise<boolean> {
  const [write] = await db.batch([statement, auditIfChanged(db, { ...entry, actor: "pwa" })]);
  return write?.meta.changes === 1;
}

async function updateReading(db: D1Database, id: string, change: (row: ReadingRow) => Partial<ReadingRow>, now: Date) {
  await untilDone(async () => {
    const before = await db.prepare("SELECT * FROM reading WHERE item_id = ?").bind(id).first<ReadingRow>();
    if (!before) throw new Error("Item without reading state");
    const after = { ...before, ...change(before), updated_at: now.toISOString() };
    if (after.status === before.status && after.read_until === before.read_until) return true;
    return save(
      db,
      db
        .prepare("UPDATE reading SET status = ?, read_until = ?, updated_at = ? WHERE item_id = ? AND status = ? AND read_until = ?")
        .bind(after.status, after.read_until, after.updated_at, id, before.status, before.read_until),
      { changedAt: after.updated_at, operation: "update", entity: "reading", entityId: id, before, after },
    );
  });
}

export async function setNewsStatus(db: D1Database, id: string, status: Status, now = new Date()): Promise<Result<News>> {
  if (!(await itemOfKind(db, id, "news"))) return notFound;
  await updateReading(db, id, () => ({ status }), now);
  const row = await itemOfKind(db, id, "news");
  return row ? { ok: true, value: newsOf(row) } : notFound;
}

export async function setTalkStatus(db: D1Database, id: string, status: Status, now = new Date()): Promise<Result<Talk>> {
  if (!(await itemOfKind(db, id, "talk"))) return notFound;
  await updateReading(db, id, () => ({ status }), now);
  return getTalk(db, id);
}

/** Read up to a second of the video. It only goes up (ADR-0021). */
export async function setProgress(db: D1Database, id: string, second: number, now = new Date()): Promise<Result<Talk>> {
  const talk = await itemOfKind(db, id, "talk");
  if (!talk) return notFound;
  if (second > talk.duration) return invalid("readUntil is beyond the end of the video");
  await updateReading(db, id, (row) => ({ read_until: Math.max(row.read_until, second) }), now);
  return getTalk(db, id);
}

/** Keeps a section to watch, undoes it, or marks it as watched (TALK-04, TALK-05). */
export async function setKept(
  db: D1Database,
  id: string,
  t: number,
  { kept, watched }: { kept: boolean; watched: boolean },
  now = new Date(),
): Promise<Result<Talk>> {
  if (watched && !kept) return invalid("A section that is not kept cannot be watched");
  const talk = await itemOfKind(db, id, "talk");
  if (!talk) return notFound;
  const section = sectionsOf(talk).find((candidate) => candidate.t === t);
  const ts = now.toISOString();

  let known = true;
  await untilDone(async () => {
    const before = await db.prepare("SELECT * FROM kept_sections WHERE item_id = ? AND t = ?").bind(id, t).first<KeptRow>();
    const isKept = before !== null && before.removed_at === null;
    if (!section && !isKept) {
      known = false; // no section starts there and none was kept there
      return true;
    }
    if (kept === isKept && (!kept || watched === (before?.watched_at != null))) return true;

    const entry = { changedAt: ts, entity: "kept_sections", entityId: `${id}:${t}`, before };
    if (!kept) {
      return save(
        db,
        db.prepare("UPDATE kept_sections SET removed_at = ? WHERE item_id = ? AND t = ? AND removed_at IS NULL AND watched_at IS ?")
          .bind(ts, id, t, before!.watched_at),
        { ...entry, operation: "delete", after: { ...before!, removed_at: ts } },
      );
    }
    const after: KeptRow = {
      item_id: id,
      t,
      title: isKept ? before.title : section!.title,
      kept_at: isKept ? before.kept_at : ts,
      watched_at: watched ? ts : null,
      removed_at: null,
    };
    if (!before) {
      return save(
        db,
        db.prepare("INSERT OR IGNORE INTO kept_sections (item_id, t, title, kept_at, watched_at, removed_at) VALUES (?, ?, ?, ?, ?, NULL)")
          .bind(id, t, after.title, after.kept_at, after.watched_at),
        { ...entry, operation: "create", after },
      );
    }
    return save(
      db,
      db
        .prepare(
          `UPDATE kept_sections SET title = ?, kept_at = ?, watched_at = ?, removed_at = NULL
           WHERE item_id = ? AND t = ? AND kept_at = ? AND watched_at IS ? AND removed_at IS ?`,
        )
        .bind(after.title, after.kept_at, after.watched_at, id, t, before.kept_at, before.watched_at, before.removed_at),
      { ...entry, operation: "update", after },
    );
  });
  return known ? getTalk(db, id) : notFound;
}
