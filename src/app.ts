import { Hono } from "hono";
import type { JWTVerifyGetKey } from "jose";
import { requireAccess, type AccessBindings, type AccessIdentity } from "./core/access";
import { failCapture, listCaptures, listWaiting, setCaptureStatus, shareVideo } from "./captures";
import {
  getTalk,
  listKept,
  listNews,
  listTalks,
  NEWS_STATUSES,
  setKept,
  setNewsStatus,
  setProgress,
  setTalkStatus,
  TALK_STATUSES,
  type Status,
} from "./reading";
import type { Result } from "./result";
import { listSyncedItems, syncItem } from "./sync";

export interface Bindings extends AccessBindings {
  DB: D1Database;
  ASSETS: Fetcher;
}

export interface AppDeps {
  /** Where Access public keys come from. Production: the team's JWKS URL. Tests: a local key set. */
  getKeyFor: (env: Bindings) => JWTVerifyGetKey;
}

export type AppEnv = { Bindings: Bindings; Variables: { identity: AccessIdentity } };

async function readJson(req: Request): Promise<Record<string, unknown> | null> {
  try {
    const body = await req.json();
    return body !== null && typeof body === "object" && !Array.isArray(body) ? (body as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

/** A JSON body with exactly these fields, or null. */
async function readFields<K extends string>(req: Request, ...fields: K[]): Promise<Record<K, unknown> | null> {
  const body = await readJson(req);
  const exact = body !== null && Object.keys(body).length === fields.length && fields.every((field) => field in body);
  return exact ? (body as Record<K, unknown>) : null;
}

const isStatus = (value: unknown, allowed: readonly Status[]): value is Status => allowed.includes(value as Status);

export function createApp(deps: AppDeps) {
  const app = new Hono<AppEnv>();

  // Every /api response is private and must never be cached by the browser, the service worker or Cloudflare.
  app.use("/api/*", async (c, next) => {
    await next();
    c.header("Cache-Control", "no-store");
  });
  app.use("/api/*", requireAccess<Bindings>(deps.getKeyFor));

  const reply = (c: { json: (body: unknown, status?: number) => Response }, result: Result<unknown>) => {
    if (result.ok) return c.json(result.value, result.created ? 201 : 200);
    switch (result.error) {
      case "invalid":
        return c.json({ error: result.message }, 400);
      case "not_found":
        return c.json({ error: "Not found" }, 404);
    }
  };

  app.get("/api/me", (c) => c.json({ email: c.var.identity.email }));

  // ---------- reading (docs/specs/news.md, docs/specs/talks.md) ----------

  app.get("/api/news", async (c) => {
    const status = c.req.query("status") ?? "open";
    if (!isStatus(status, NEWS_STATUSES)) return c.json({ error: "Unknown status" }, 400);
    return c.json(await listNews(c.env.DB, status));
  });

  app.put("/api/news/:id/status", async (c) => {
    const body = await readFields(c.req.raw, "status");
    if (!body || !isStatus(body.status, NEWS_STATUSES)) return c.json({ error: "status must be open or done" }, 400);
    return reply(c, await setNewsStatus(c.env.DB, c.req.param("id"), body.status));
  });

  app.get("/api/talks", async (c) => {
    const status = c.req.query("status") ?? "open";
    if (!isStatus(status, TALK_STATUSES)) return c.json({ error: "Unknown status" }, 400);
    return c.json(await listTalks(c.env.DB, status));
  });

  app.get("/api/talks/:id", async (c) => reply(c, await getTalk(c.env.DB, c.req.param("id"))));

  app.put("/api/talks/:id/status", async (c) => {
    const body = await readFields(c.req.raw, "status");
    if (!body || !isStatus(body.status, TALK_STATUSES)) {
      return c.json({ error: "status must be open, done or discarded" }, 400);
    }
    return reply(c, await setTalkStatus(c.env.DB, c.req.param("id"), body.status));
  });

  app.put("/api/talks/:id/progress", async (c) => {
    const second = (await readFields(c.req.raw, "readUntil"))?.readUntil;
    if (typeof second !== "number" || !Number.isInteger(second) || second < 0) {
      return c.json({ error: "readUntil must be a whole second, 0 or more" }, 400);
    }
    return reply(c, await setProgress(c.env.DB, c.req.param("id"), second));
  });

  app.put("/api/talks/:id/kept/:t{[0-9]{1,9}}", async (c) => {
    const body = await readFields(c.req.raw, "kept", "watched");
    if (typeof body?.kept !== "boolean" || typeof body.watched !== "boolean") {
      return c.json({ error: "kept and watched must be true or false" }, 400);
    }
    const marks = { kept: body.kept, watched: body.watched };
    return reply(c, await setKept(c.env.DB, c.req.param("id"), Number(c.req.param("t")), marks));
  });

  app.get("/api/kept", async (c) => c.json(await listKept(c.env.DB)));

  // ---------- videos shared from the phone (docs/specs/capture.md, ADR-0023) ----------

  app.get("/api/captures", async (c) => c.json(await listCaptures(c.env.DB)));

  app.put("/api/captures/:id", async (c) => {
    const body = await readFields(c.req.raw, "title");
    if (!body) return c.json({ error: "title is missing, or there are other fields" }, 400);
    return reply(c, await shareVideo(c.env.DB, c.req.param("id"), body.title));
  });

  app.put("/api/captures/:id/status", async (c) => {
    const status = (await readFields(c.req.raw, "status"))?.status;
    if (status !== "waiting" && status !== "removed") return c.json({ error: "status must be waiting or removed" }, 400);
    return reply(c, await setCaptureStatus(c.env.DB, c.req.param("id"), status));
  });

  app.get("/api/sync/captures", async (c) => c.json(await listWaiting(c.env.DB)));

  app.put("/api/sync/captures/:id/failure", async (c) => {
    const body = await readFields(c.req.raw, "reason");
    if (!body) return c.json({ error: "reason is missing, or there are other fields" }, 400);
    return reply(c, await failCapture(c.env.DB, c.req.param("id"), body.reason));
  });

  // ---------- results sent by the engine (docs/specs/sync.md, ADR-0020) ----------

  app.get("/api/sync/items", async (c) => c.json(await listSyncedItems(c.env.DB)));

  app.put("/api/sync/items/:id", async (c) =>
    reply(c, await syncItem(c.env.DB, c.req.param("id"), await readJson(c.req.raw))),
  );

  app.all("/api/*", (c) => c.json({ error: "Not found" }, 404));

  // Anything else is a static file (normally served before the Worker runs; this is the fallback).
  app.all("*", (c) => c.env.ASSETS.fetch(c.req.raw));

  app.onError((error, c) => {
    console.error(error);
    return c.json({ error: "Internal error" }, 500);
  });

  return app;
}
