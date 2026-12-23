// Invented items and helpers for the tests of the reading API. Never real content (AGENTS.md).

import { env } from "cloudflare:workers";
import { expect } from "vitest";
import { call } from "./helpers";

const ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

/** An invented YouTube video id. */
export const videoId = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(11)), (byte) => ALPHABET[byte % 64]).join("");

export const DURATION = 600;

const envelope = (id: string) => ({
  video: {
    id,
    url: `https://www.youtube.com/watch?v=${id}`,
    title: `Video inventado ${id}`,
    channel: "Canal de prueba",
    publishedOn: "2026-11-20",
    duration: DURATION,
  },
  addedAt: "2026-12-01T10:00:00Z",
  writtenAt: "2026-12-02T10:00:00Z",
  seen: false,
});

export const section = (t: number, title: string) => ({ t, title, short: `Un párrafo inventado sobre ${title}.` });

/** Three sections: 0 to 100, 100 to 300 and 300 to the end (600). */
export const SECTIONS = [section(0, "Introducción"), section(100, "Desarrollo"), section(300, "Cierre")];

export const talkResult = (changes: Record<string, unknown> = {}) => ({
  kind: "talk",
  prompt: "talk-v3",
  talkType: "conference",
  speakers: ["Oradora Inventada"],
  thesis: "Una tesis inventada.",
  sections: SECTIONS,
  quality: {
    content: "Casi todo es contenido.",
    ads: [{ t: 30, text: "Sponsor inventado." }],
    needsImage: [],
    titleVsContent: "El título cumple.",
    transcriptProblems: [],
  },
  ...changes,
});

export const newsResult = (changes: Record<string, unknown> = {}) => ({
  kind: "news",
  prompt: "news-v3",
  summary: "Un resumen inventado.",
  facts: [{ t: 12, text: "Un hecho inventado." }],
  ...changes,
});

export type Changes = Partial<ReturnType<typeof envelope>> & { result?: Record<string, unknown> };

export const talk = (id: string, changes: Changes = {}) => ({ ...envelope(id), result: talkResult(), ...changes });
export const news = (id: string, changes: Changes = {}) => ({ ...envelope(id), result: newsResult(), ...changes });

export const send = (item: { video: { id: string } }) => call("PUT", `/api/sync/items/${item.video.id}`, { body: item });

export async function givenATalk(changes: Changes = {}): Promise<string> {
  const id = videoId();
  expect((await send(talk(id, changes))).status).toBe(201);
  return id;
}

export async function givenANewsCard(changes: Changes = {}): Promise<string> {
  const id = videoId();
  expect((await send(news(id, changes))).status).toBe(201);
  return id;
}

export const getTalk = async (id: string) => (await call("GET", `/api/talks/${id}`)).body;
export const readUntil = (id: string, second: unknown) =>
  call("PUT", `/api/talks/${id}/progress`, { body: { readUntil: second } });
export const setTalk = (id: string, status: string) => call("PUT", `/api/talks/${id}/status`, { body: { status } });
export const setNews = (id: string, status: string) => call("PUT", `/api/news/${id}/status`, { body: { status } });
export const keep = (id: string, t: number, kept = true, watched = false) =>
  call("PUT", `/api/talks/${id}/kept/${t}`, { body: { kept, watched } });

export const share = (id: string, title: string | null = null) => call("PUT", `/api/captures/${id}`, { body: { title } });
export const setCapture = (id: string, status: string) => call("PUT", `/api/captures/${id}/status`, { body: { status } });
export const failCapture = (id: string, reason = "El video no tiene subtítulos.") =>
  call("PUT", `/api/sync/captures/${id}/failure`, { body: { reason } });

export async function givenASharedVideo(title: string | null = null): Promise<string> {
  const id = videoId();
  expect((await share(id, title)).status).toBe(201);
  return id;
}

type Listed = { video: { id: string } };

/** The ids of a list, only the given ones: other tests share the database. */
export async function idsIn(path: string, among: string[]): Promise<string[]> {
  const list = (await call("GET", path)).body as Listed[];
  return list.map((entry) => entry.video.id).filter((id) => among.includes(id));
}

export const auditRows = async (id: string) =>
  (
    await env.DB.prepare("SELECT * FROM audit_log WHERE entity_id = ?1 OR entity_id LIKE ?1 || ':%' ORDER BY id")
      .bind(id)
      .all<{ actor: string; operation: string; entity: string; entity_id: string; changed_at: string; before_json: string | null; after_json: string | null }>()
  ).results;
