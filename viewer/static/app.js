// Local viewer (docs/specs/viewer.md, ADR-0017): plain JS, no framework, no build step.
// Every text from the store is set with textContent: titles and results are content, never markup.
"use strict";

const TALK_TYPES = { conference: "Conferencia", interview: "Entrevista", essay: "Ensayo" };
const TABS = ["news", "talk", "queue"];

const state = { items: [], tab: "news", showSeen: { news: false, talk: false } };

// --- Small helpers -----------------------------------------------------------------------------------------------------

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "text") node.textContent = value;
    else if (key === "class") node.className = value;
    else if (key === "dataset") Object.assign(node.dataset, value);
    else if (key === "on") for (const [event, handler] of Object.entries(value)) node.addEventListener(event, handler);
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  for (const child of children.flat()) if (child !== null && child !== undefined) node.append(child);
  return node;
}

/** Link to the video, at a second when given (VIEW-02, VIEW-03). Built from the id, never from stored text. */
function videoLink(videoId, second) {
  const url = new URL("https://www.youtube.com/watch");
  url.searchParams.set("v", videoId);
  if (Number.isInteger(second)) url.searchParams.set("t", `${second}s`);
  return url.href;
}

/** Seconds as m:ss or h:mm:ss. */
function clock(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = String(seconds % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

/** YYYYMMDD as dd/mm/yyyy. */
function date(yyyymmdd) {
  const m = /^(\d{4})(\d{2})(\d{2})$/.exec(yyyymmdd || "");
  return m ? `${m[3]}/${m[2]}/${m[1]}` : "";
}

function external(href, ...children) {
  return el("a", { href, target: "_blank", rel: "noopener noreferrer" }, ...children);
}

function timestamp(videoId, second) {
  return external(videoLink(videoId, second), clock(second));
}

function moments(videoId, list, emptyText) {
  if (!list.length) return el("p", { class: "empty", text: emptyText });
  return el("ul", { class: "moments" },
    list.map((m) => el("li", {}, el("span", { class: "ts" }, timestamp(videoId, m.t)), m.text)));
}

function header(item, extra = []) {
  const v = item.video;
  const meta = [v.channel, ...extra, date(v.upload_date), clock(v.duration)].filter(Boolean).join(" · ");
  return [
    el("h2", {}, external(videoLink(item.video_id), v.title)),
    el("p", { class: "meta", text: meta }),
  ];
}

function seenButton(item) {
  const label = item.seen ? "Desmarcar" : "Marcar como visto";
  return el("div", { class: "actions" },
    el("button", { class: "action", type: "button", text: label, on: { click: () => mark(item.video_id, !item.seen) } }));
}

// --- Cards and sheets --------------------------------------------------------------------------------------------------

/** A news card (VIEW-02). */
function newsCard(item) {
  const r = item.result;
  return el("article", { class: "card news", dataset: { videoId: item.video_id } },
    header(item),
    el("p", { class: "summary", text: r.summary }),
    el("h3", { text: "Hechos" }),
    moments(item.video_id, r.facts, ""),
    seenButton(item));
}

/** A talk sheet (VIEW-03): header, thesis, argument in order (expandable, collapsed at first) and quality. */
function talkSheet(item) {
  const r = item.result;
  const q = r.quality;
  return el("article", { class: "card talk", dataset: { videoId: item.video_id } },
    header(item, [r.speakers.join(", "), TALK_TYPES[r.talk_type] ?? r.talk_type]),
    el("h3", { text: "Tesis" }),
    el("p", { class: "thesis", text: r.thesis }),
    el("h3", { text: "Argumento" }),
    el("ol", { class: "sections" }, r.sections.map((s) => el("li", { class: "section" },
      el("div", {}, el("span", { class: "ts" }, timestamp(item.video_id, s.t)), el("strong", { text: s.title })),
      el("p", { class: "short", text: s.short }),
      el("details", {}, el("summary", { text: "Ver más" }), el("p", { class: "long", text: s.long }))))),
    el("h3", { text: "Calidad" }),
    el("dl", { class: "quality" },
      el("dt", { text: "Contenido" }), el("dd", { text: q.content }),
      el("dt", { text: "Publicidad y sponsors" }), el("dd", {}, moments(item.video_id, q.ads, "Ninguna.")),
      el("dt", { text: "Necesita la imagen" }), el("dd", {}, moments(item.video_id, q.needs_image, "Nada.")),
      el("dt", { text: "Título frente al contenido" }), el("dd", { text: q.title_vs_content }),
      el("dt", { text: "Problemas de la transcripción" }),
      el("dd", {}, q.transcript_problems.length
        ? el("ul", {}, q.transcript_problems.map((p) => el("li", { text: p })))
        : el("p", { class: "empty", text: "Ninguno." }))),
    seenButton(item));
}

// --- Panels ------------------------------------------------------------------------------------------------------------

function readyOf(kind) {
  return state.items.filter((i) => i.status === "ready" && i.result && i.result.kind === kind);
}

function feedPanel(kind) {
  const ready = readyOf(kind);
  const unseen = ready.filter((i) => !i.seen);
  const seen = ready.filter((i) => i.seen);
  const render = kind === "news" ? newsCard : talkSheet;
  const nothing = kind === "news" ? "No hay noticias sin ver." : "No hay charlas sin ver.";
  const open = state.showSeen[kind];
  const toggle = el("button", {
    class: "toggle", type: "button", "aria-expanded": open ? "true" : "false",
    text: `${open ? "Ocultar vistos" : "Ver vistos"} (${seen.length})`,
    on: { click: () => { state.showSeen[kind] = !open; render_(); } },
  });
  return [
    el("div", { class: "feed" }, unseen.length ? unseen.map(render) : el("p", { class: "empty", text: nothing })),
    toggle,
    open ? el("div", { class: "seen-list" },
      el("h2", { text: "Vistos" }),
      seen.length ? seen.map(render) : el("p", { class: "empty", text: "Todavía no marcaste ninguno." })) : null,
  ];
}

function title(item) {
  return item.video && item.video.title ? item.video.title : item.video_id;
}

function queuePanel() {
  const pending = state.items.filter((i) => i.status === "pending");
  const failed = state.items.filter((i) => i.status === "failed");
  const entry = (item, reason) => el("li", { dataset: { videoId: item.video_id } },
    external(videoLink(item.video_id), title(item)),
    reason ? el("div", { class: "reason", text: reason }) : null);
  return el("div", { class: "queue" },
    el("section", { class: "pending" },
      el("h2", { text: `Pendientes (${pending.length})` }),
      pending.length
        ? el("ul", {}, pending.map((i) => entry(i, i.rejected_reason)))
        : el("p", { class: "empty", text: "No hay ítems sin procesar." })),
    el("section", { class: "failed" },
      el("h2", { text: `Fallidos (${failed.length})` }),
      failed.length
        ? el("ul", {}, failed.map((i) => entry(i, i.reason)))
        : el("p", { class: "empty", text: "No falló ninguno." })));
}

function render_() {
  const counts = {
    news: readyOf("news").filter((i) => !i.seen).length,
    talk: readyOf("talk").filter((i) => !i.seen).length,
    queue: state.items.filter((i) => i.status !== "ready").length,
  };
  const names = { news: "Noticias", talk: "Charlas", queue: "Pendientes y fallidos" };
  for (const tab of TABS) {
    const button = document.getElementById(`tab-${tab}`);
    const panel = document.getElementById(`panel-${tab}`);
    const selected = tab === state.tab;
    button.textContent = `${names[tab]} (${counts[tab]})`;
    button.setAttribute("aria-selected", selected ? "true" : "false");
    panel.hidden = !selected;
    if (selected) panel.replaceChildren(...[tab === "queue" ? queuePanel() : feedPanel(tab)].flat().filter(Boolean));
  }
}

// --- Server --------------------------------------------------------------------------------------------------------------

function showError(message) {
  const box = document.getElementById("error");
  box.textContent = message;
  box.hidden = !message;
}

async function load() {
  try {
    const response = await fetch("/api/items", { cache: "no-store" });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || `error ${response.status}`);
    state.items = body.items;
    showError("");
  } catch (error) {
    showError(`No se pudieron leer los ítems: ${error.message}`);
  }
  render_();
}

async function mark(videoId, seen) {
  try {
    const response = await fetch(`/api/items/${encodeURIComponent(videoId)}/seen`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ seen }),
    });
    if (!response.ok) throw new Error((await response.json()).error || `error ${response.status}`);
  } catch (error) {
    showError(`No se pudo guardar: ${error.message}`);
    return;
  }
  await load();
}

function selectTab(tab) {
  state.tab = TABS.includes(tab) ? tab : "news";
  if (location.hash !== `#${state.tab}`) history.replaceState(null, "", `#${state.tab}`);
  render_();
}

for (const tab of TABS) document.getElementById(`tab-${tab}`).addEventListener("click", () => selectTab(tab));
state.tab = TABS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "news";
// Back to the page after reading elsewhere: show what changed (e.g. the engine processed more items).
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") load(); });
load();
