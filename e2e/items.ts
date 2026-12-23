// Invented items for the browser tests, sent as the engine's script sends them. Never real content (AGENTS.md).

import { expect, type APIRequestContext } from "@playwright/test";

const ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
export const randomId = () => Array.from({ length: 11 }, () => ALPHABET[Math.floor(Math.random() * ALPHABET.length)]).join("");

export interface Item {
  id: string;
  title: string;
}
export type Section = { t: number; title: string; short: string };

export const section = (t: number, title: string): Section => ({ t, title, short: `Un párrafo inventado sobre ${title}.` });
export const SECTIONS = [section(0, "La introducción"), section(80, "El desarrollo"), section(3700, "El cierre")];

const video = ({ id, title }: Item) => ({
  id,
  url: `https://www.youtube.com/watch?v=${id}`,
  title,
  channel: "Canal de prueba",
  publishedOn: "2026-11-20",
  duration: 4000,
});

async function send(request: APIRequestContext, item: Item, result: unknown, changes: object) {
  const res = await request.put(`/api/sync/items/${item.id}`, {
    data: { video: video(item), addedAt: "2026-12-01T10:00:00Z", writtenAt: "2026-12-02T10:00:00Z", seen: false, result, ...changes },
  });
  expect(res.ok(), await res.text()).toBe(true);
}

export async function sendTalk(
  request: APIRequestContext,
  { item, sections = SECTIONS, ...changes }: { item?: Item; sections?: Section[]; writtenAt?: string; addedAt?: string } = {},
): Promise<Item> {
  const id = item?.id ?? randomId();
  const talk = item ?? { id, title: `Charla inventada ${id}` };
  const result = {
    kind: "talk",
    prompt: "talk-v3",
    talkType: "conference",
    speakers: ["Oradora Inventada"],
    thesis: `La tesis inventada de ${id}.`,
    sections,
    quality: {
      content: "Casi todo es contenido.",
      ads: [{ t: 30, text: "Un sponsor inventado." }],
      needsImage: [],
      titleVsContent: "El título cumple.",
      transcriptProblems: ["Un nombre mal oído."],
    },
  };
  await send(request, talk, result, changes);
  return talk;
}

export async function sendNews(request: APIRequestContext, title?: string): Promise<Item> {
  const id = randomId();
  const item = { id, title: title ?? `Noticia inventada ${id}` };
  const facts = [{ t: 75, text: "Un hecho inventado con un número: 42." }];
  await send(request, item, { kind: "news", prompt: "news-v3", summary: `El resumen inventado de ${id}.`, facts }, {});
  return item;
}
