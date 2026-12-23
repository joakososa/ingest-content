// What arrives from Android's share menu (docs/specs/capture.md, ADR-0023).

const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;
const HOSTS = ["youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"];
const MAX_TITLE = 300; // the app's limit

/** The id of the first YouTube video linked in a text, or null (CAP-02). */
export function videoIdIn(text) {
  for (const [link] of text.matchAll(/https?:\/\/[^\s<>"]+/gi)) {
    const id = idOf(link.replace(/[.,;:!?)\]»”']+$/, ""));
    if (id) return id;
  }
  return null;
}

function idOf(link) {
  let url;
  try {
    url = new URL(link);
  } catch {
    return null;
  }
  const [first, second] = url.pathname.split("/").slice(1);
  let id = null;
  if (url.hostname === "youtu.be") id = first;
  else if (!HOSTS.includes(url.hostname)) return null;
  else if (first === "watch") id = url.searchParams.get("v");
  else if (["shorts", "live", "embed", "v"].includes(first)) id = second;
  return VIDEO_ID.test(id ?? "") ? id : null;
}

/** The shared video in the page's address: null if nothing was shared, `{id: null}` if it is not a video. */
export function sharedIn(search) {
  const params = new URLSearchParams(search);
  const [url, text, title] = ["url", "text", "title"].map((name) => (params.get(name) ?? "").trim());
  if (!url && !text && !title) return null;
  const id = [url, text, title].map(videoIdIn).find(Boolean) ?? null;
  return { id, title: title && !/https?:\/\//i.test(title) ? title.slice(0, MAX_TITLE) : null };
}
