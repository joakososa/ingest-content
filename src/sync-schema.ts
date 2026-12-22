// What the engine's sending script may send: the `SyncItem` schema of docs/contracts/openapi.yaml, as code. The
// contract test checks that both are the same. Every object refuses unknown fields, so a transcript cannot get in.

const text = { type: "string", pattern: "\\S" };
const second = { type: "integer", minimum: 0 };
const dateTime = { type: "string", format: "date-time" };

const object = (properties: Record<string, unknown>) => ({
  type: "object",
  required: Object.keys(properties),
  additionalProperties: false,
  properties,
});
const list = (items: unknown) => ({ type: "array", items });
const nonEmptyList = (items: unknown) => ({ type: "array", minItems: 1, items });

const moment = object({ t: second, text });

const video = object({
  id: { type: "string", pattern: "^[A-Za-z0-9_-]{11}$" },
  url: { type: "string", pattern: "^https://" },
  title: text,
  channel: text,
  publishedOn: { type: "string", format: "date" },
  duration: { type: "integer", minimum: 1 },
});

const newsResult = object({ kind: { const: "news" }, prompt: text, summary: text, facts: nonEmptyList(moment) });

const talkResult = object({
  kind: { const: "talk" },
  prompt: text,
  talkType: { enum: ["conference", "interview", "essay"] },
  speakers: nonEmptyList(text),
  thesis: text,
  sections: nonEmptyList(object({ t: second, title: text, short: text })),
  quality: object({
    content: text,
    ads: list(moment),
    needsImage: list(moment),
    titleVsContent: text,
    transcriptProblems: list(text),
  }),
});

export const SYNC_ITEM_SCHEMA = object({
  video,
  addedAt: dateTime,
  writtenAt: dateTime,
  seen: { type: "boolean" },
  result: { oneOf: [newsResult, talkResult] },
});

export interface Moment {
  t: number;
  text: string;
}
export interface Video {
  id: string;
  url: string;
  title: string;
  channel: string;
  publishedOn: string;
  duration: number;
}
export interface NewsResult {
  kind: "news";
  prompt: string;
  summary: string;
  facts: Moment[];
}
export interface TalkResult {
  kind: "talk";
  prompt: string;
  talkType: "conference" | "interview" | "essay";
  speakers: string[];
  thesis: string;
  sections: { t: number; title: string; short: string }[];
  quality: {
    content: string;
    ads: Moment[];
    needsImage: Moment[];
    titleVsContent: string;
    transcriptProblems: string[];
  };
}
export interface SyncItem {
  video: Video;
  addedAt: string;
  writtenAt: string;
  seen: boolean;
  result: NewsResult | TalkResult;
}
