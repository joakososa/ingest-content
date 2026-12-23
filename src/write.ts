// Writes that say the final value (ADR-0021, ADR-0023). Each one only applies over the row that was read, so its
// record has the real "before" (LOG-01). If another request got in between, it reads again.

import { auditIfChanged, type AuditEntry } from "./core/audit";

const ATTEMPTS = 5;

/** Runs `attempt` until it answers true: nothing to change, or changed. */
export async function untilDone(attempt: () => Promise<boolean>): Promise<void> {
  for (let i = 0; i < ATTEMPTS; i++) if (await attempt()) return;
  throw new Error("Too many changes at the same time");
}

/** Saves a change and its record together; false if the statement changed nothing. */
export async function save(db: D1Database, statement: D1PreparedStatement, entry: AuditEntry): Promise<boolean> {
  const [write] = await db.batch([statement, auditIfChanged(db, entry)]);
  return write?.meta.changes === 1;
}
