// What a write or a read of one thing can answer; src/app.ts turns it into an HTTP answer.

export type Result<T> =
  | { ok: true; value: T; created?: boolean }
  | { ok: false; error: "invalid"; message: string }
  | { ok: false; error: "not_found" };

export const invalid = (message: string) => ({ ok: false, error: "invalid", message }) as const;
export const notFound = { ok: false, error: "not_found" } as const;
