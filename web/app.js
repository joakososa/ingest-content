// The PWA (docs/specs/news.md, talks.md, capture.md and pwa.md; ADR-0009, PWA freshness: refresh on open and focus, cached shell).
// Plain JS, no framework, no build step. Every text of the contents is set as text, never as markup.

import { get, Offline, pending, queue, sendPending as send, SessionExpired, unqueue } from "./api.js";
import { sharedIn } from "./share.js";

const TALK_TYPES = { conference: "Conferencia", interview: "Entrevista", essay: "Ensayo" };
const RETRY_MS = 30_000;
const END = Infinity; // the screen after the last section

const $ = (selector) => document.querySelector(selector);

// What the server answered, with the marks still to be sent applied. Lives only in memory (PWA-09).
const data = { news: null, talks: null, kept: null, talk: null, captures: null };
const showClosed = { news: false, talks: false };
let at = 0; // the second of the section on the screen: it survives a refresh with other sections (PWA-03)
let openedFromList = false;
let shared = null; // the last shared video, as the app answered it, to confirm it (CAP-01, CAP-03)
let lookingFor = null; // the news card to show when its list is drawn

// ---------- small helpers ----------

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "onclick") node.addEventListener("click", value);
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined));
  return node;
}

/** `key` identifies the button inside its screen, to keep the focus when the screen is drawn again. */
function button(label, key, onclick, { kind = "", pressed, expanded } = {}) {
  return el("button", { type: "button", class: `button ${kind}`, "data-key": key, "aria-pressed": pressed, "aria-expanded": expanded, onclick }, label);
}

// `aria-pressed` and `aria-expanded` need the word "false", which `el` takes as no attribute.
const yesNo = (value) => (value ? "true" : "false");

/** Link to the video, at a second when given. Built from the id, never from stored text. */
function videoLink(id, second, attrs, ...children) {
  const url = new URL("https://www.youtube.com/watch");
  url.searchParams.set("v", id);
  if (Number.isInteger(second)) url.searchParams.set("t", `${second}s`);
  return el("a", { ...attrs, href: url.href, target: "_blank", rel: "noopener noreferrer" }, ...children);
}

/** Seconds as m:ss or h:mm:ss. */
function clock(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = String(seconds % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

/** YYYY-MM-DD as dd/mm/yyyy. */
const date = (iso) => (iso ? iso.split("-").reverse().join("/") : null);

function meta(video, extra = []) {
  return el("p", { class: "meta" }, [...extra, video.channel, clock(video.duration), date(video.publishedOn)].filter(Boolean).join(" · "));
}

const talkMeta = (talk) => meta(talk.video, [talk.speakers.join(", "), TALK_TYPES[talk.talkType] ?? talk.talkType]);
const videoTitle = (video) => el("h2", {}, videoLink(video.id, null, {}, video.title));
const empty = (text) => el("p", { class: "empty" }, text);

function moments(videoId, list, none) {
  if (!list.length) return empty(none);
  return el("ul", { class: "moments" }, list.map((m) => el("li", {}, videoLink(videoId, m.t, { class: "time" }, clock(m.t)), el("span", {}, m.text))));
}

// ---------- marks: shown at once, sent when possible (PWA-11) ----------

let revision = 0; // goes up with every mark, so an answer asked for before it is not shown over it

function mark(path, body) {
  queue({ path, body });
  revision++;
  apply({ path, body });
  render();
  sync();
}

/** The effect of a mark on what is on the screen. */
function apply({ path, body }) {
  const [, , kind, id, what, second] = path.split("/");
  if (kind === "captures") return applyCapture(id, what, body);
  if (what === "status" && shared?.id === id && shared.item) shared.item.status = body.status;
  const inList = data[kind]?.find((item) => item.video.id === id);
  const talk = kind === "talks" && data.talk?.video.id === id ? data.talk : null;
  if (what === "status") {
    for (const item of [inList, talk]) if (item) item.status = body.status;
  } else if (what === "progress") {
    for (const item of [inList, talk]) if (item) item.readUntil = Math.max(item.readUntil, body.readUntil);
  } else if (what === "kept") {
    applyKept(id, Number(second), body, talk);
  }
}

function applyKept(id, t, { kept, watched }, talk) {
  const now = new Date().toISOString();
  const title = talk?.sections.find((s) => s.t === t)?.title;
  const change = (list) => {
    const old = list.find((k) => k.t === t);
    const rest = list.filter((k) => k.t !== t);
    if (!kept || (!old && !title)) return rest;
    const entry = old ?? { t, title, keptAt: now };
    return [...rest, { ...entry, watchedAt: watched ? (old?.watchedAt ?? now) : null }].sort((a, b) => a.t - b.t);
  };
  if (talk) talk.kept = change(talk.kept);
  if (!data.kept) return;
  let group = data.kept.find((g) => g.video.id === id);
  if (!group && talk) data.kept.unshift((group = { video: talk.video, sections: [] }));
  if (group) group.sections = change(group.sections);
  data.kept = data.kept.filter((g) => g.sections.length);
}

function applyCapture(id, what, body) {
  if (what !== "status" || !data.captures) return; // a video still to be sent is drawn from the queue
  if (body.status === "removed") data.captures = data.captures.filter((capture) => capture.id !== id);
  const capture = data.captures.find((c) => c.id === id);
  if (capture) Object.assign(capture, { status: body.status, reason: null });
}

const CAPTURE = /^\/api\/captures\/([\w-]+)$/;

/** The answer to a shared video says whether it is new, waiting, failed or ready. */
function onSent(path, status, answer) {
  const id = CAPTURE.exec(path)?.[1];
  if (!id || !answer) return;
  revision++; // the list asked for before does not have it
  if (shared?.id !== id) return;
  shared = { ...answer, isNew: status === 201 };
  if (screen().name === "captures") render();
}

const sendPending = () => send(onSent);

async function sync() {
  try {
    if (await sendPending()) {
      refused = true;
      await load(); // what is on the screen is not what the server has
    } else if (!loading) clearNotice();
  } catch (error) {
    handleError(error);
  }
}

// ---------- notices ----------

let retry;

function showNotice(text, action) {
  $("#notice-text").textContent = text;
  const node = $("#notice-action");
  node.hidden = !action;
  if (action) {
    node.textContent = action.label;
    node.onclick = action.run;
  }
  $("#notice").hidden = false;
}

function clearNotice() {
  clearTimeout(retry);
  $("#notice").hidden = true;
}

const unsent = () => (pending().length ? "Lo último que hiciste queda en el celular y se envía solo cuando se pueda." : "");

function handleError(error, wanted = "") {
  clearTimeout(retry);
  if (error instanceof SessionExpired) {
    return showNotice(["Tu sesión venció.", unsent()].filter(Boolean).join(" "), { label: "Entrar de nuevo", run: () => location.reload() });
  }
  const what = error instanceof Offline ? "Sin conexión." : "Algo salió mal.";
  showNotice([what, wanted, unsent()].filter(Boolean).join(" "));
  if (!(error instanceof Offline)) console.error(error);
  // A weak signal does not always fire "online".
  retry = setTimeout(load, RETRY_MS);
}

// ---------- loading ----------

let loading = null;
let again = false;
let refused = false; // the server refused a mark, and Joaquin was not told yet

/** Asks for what the current screen shows. One at a time: a call during another one asks again at the end. */
function load() {
  if (loading) {
    again = true;
    return loading;
  }
  $("#app").setAttribute("aria-busy", "true");
  loading = (async () => {
    try {
      do {
        again = false;
        if (await sendPending()) refused = true;
        const asked = revision;
        const fresh = await fetchScreen(screen());
        if (asked !== revision) again = true;
        else show(fresh);
      } while (again);
      clearNotice();
      if (refused) showNotice("No se pudo guardar algo de lo que marcaste. Probá de nuevo.");
      refused = false;
    } catch (error) {
      handleError(error);
    } finally {
      loading = null;
      $("#app").setAttribute("aria-busy", "false");
      if (!drawn || !data[screen().name]) render();
    }
  })();
  return loading;
}

async function fetchScreen({ name, id }) {
  const lists = (kind, statuses) => Promise.all(statuses.map((s) => get(`/api/${kind}?status=${s}`))).then((all) => all.flat());
  const [kept, own] = await Promise.all([
    get("/api/kept"),
    name === "news" ? lists("news", showClosed.news ? ["open", "done"] : ["open"])
    : name === "talks" ? lists("talks", showClosed.talks ? ["open", "done", "discarded"] : ["open"])
    : name === "talk" ? get(`/api/talks/${id}`)
    : name === "captures" ? get("/api/captures")
    : null,
  ]);
  return name === "kept" ? { kept } : { kept, [name]: own };
}

function show(fresh) {
  if ("talk" in fresh && !fresh.talk) return leaveTalk();
  const { name } = screen();
  const before = JSON.stringify(data[name]);
  Object.assign(data, fresh);
  pending().forEach(apply);
  drawTabs(name);
  if (drawn && JSON.stringify(data[name]) === before) return;
  if (pressing) drawLater = true;
  else render();
}

// Drawing replaces the buttons, and a tap on a button replaced halfway is lost. So a refresh waits for the finger.
let pressing = false;
let drawLater = false;

function released() {
  setTimeout(() => { // after the click
    pressing = false;
    if (drawLater) render();
  });
}
document.addEventListener("pointerdown", () => (pressing = true), true);
document.addEventListener("pointerup", released, true);
document.addEventListener("pointercancel", released, true);

// ---------- screens ----------

const SCREENS = { "#noticias": "news", "#charlas": "talks", "#para-ver": "kept", "#en-espera": "captures" };

function screen() {
  const id = /^#charla\/([\w-]+)$/.exec(location.hash)?.[1];
  return id ? { name: "talk", id } : { name: SCREENS[location.hash] ?? "news" };
}

async function route() {
  const { name, id } = screen();
  if (name === "talk" && data.talk?.video.id !== id) return openTalk(id);
  if (name !== "talk") openedFromList = false;
  render();
  load();
}

async function openTalk(id) {
  try {
    const talk = await get(`/api/talks/${id}`);
    if (!talk) return leaveTalk();
    data.talk = talk;
    pending().forEach(apply);
  } catch (error) {
    if (data.talk?.video.id !== id) {
      handleError(error, "Para abrir una charla necesitás conexión.");
      if (screen().name === "talk") history.replaceState(null, "", "#charlas");
      return render();
    }
  }
  at = data.talk.sections.find((s) => s.until > data.talk.readUntil)?.t ?? END;
  if (screen().id === id) {
    render();
    return load();
  }
  openedFromList = screen().name === "talks";
  location.hash = `#charla/${id}`; // route() draws it
}

/** Back to the list, without leaving the talk behind the phone's back button. */
function leaveTalk() {
  if (openedFromList) history.back();
  else location.replace("#charlas");
}

function setStatus(kind, item, status) {
  mark(`/api/${kind}/${item.video.id}/status`, { status });
}

function closedToggle(kind, showLabel, hideLabel) {
  const open = showClosed[kind];
  return button(open ? hideLabel : showLabel, "closed", () => {
    showClosed[kind] = !open;
    render();
    load();
  }, { expanded: yesNo(open) });
}

function newsScreen() {
  const card = (item) => el("article", { class: "card", "data-id": item.video.id },
    videoTitle(item.video),
    meta(item.video),
    el("p", {}, item.summary),
    el("h3", {}, "Hechos"),
    moments(item.video.id, item.facts, "Ninguno."),
    item.status === "open"
      ? button("Marcar como visto", `seen-${item.video.id}`, () => setStatus("news", item, "done"))
      : button("Desmarcar", `seen-${item.video.id}`, () => setStatus("news", item, "open")));
  const open = data.news.filter((item) => item.status === "open");
  const seen = data.news.filter((item) => item.status !== "open");
  return el("div", { class: "scroll" },
    open.length ? open.map(card) : empty("No hay noticias sin ver."),
    closedToggle("news", "Ver vistos", "Ocultar vistos"),
    showClosed.news ? el("section", { class: "closed" }, seen.length ? seen.map(card) : empty("Todavía no marcaste ninguna.")) : null);
}

function talksScreen() {
  const card = (talk) => {
    const id = talk.video.id;
    return el("article", { class: "card" },
      videoTitle(talk.video),
      talkMeta(talk),
      el("p", {}, talk.thesis),
      el("ol", { class: "titles" }, talk.sectionTitles.map((title) => el("li", {}, title))),
      el("div", { class: "row" },
        button(talk.readUntil ? "Seguir leyendo" : "Leer", `read-${id}`, () => openTalk(id), { kind: "primary grow" }),
        button("Descartar", `discard-${id}`, () => setStatus("talks", talk, "discarded"))));
  };
  const closed = (talk) => el("li", {},
    el("div", { class: "grow" }, talk.video.title, el("p", { class: "meta" }, talk.status === "done" ? "Terminada" : "Descartada")),
    button("Recuperar", `recover-${talk.video.id}`, () => setStatus("talks", talk, "open")));
  const open = data.talks.filter((talk) => talk.status === "open");
  const rest = data.talks.filter((talk) => talk.status !== "open");
  return el("div", { class: "scroll" },
    open.length ? open.map(card) : empty("No hay charlas por leer."),
    closedToggle("talks", "Ver terminadas y descartadas", "Ocultar terminadas y descartadas"),
    showClosed.talks ? (rest.length ? el("ul", { class: "closed" }, rest.map(closed)) : empty("Todavía no hay ninguna.")) : null);
}

function keptScreen() {
  const section = (id, k) => {
    const keep = (kept, watched) => mark(`/api/talks/${id}/kept/${k.t}`, { kept, watched });
    const watched = Boolean(k.watchedAt);
    return el("section", { class: watched ? "part watched" : "part" },
      el("h3", {}, k.title),
      el("div", { class: "row" },
        videoLink(id, k.t, { class: "button primary" }, `▶ Abrir en ${clock(k.t)}`),
        button(watched ? "✓ Visto" : "Ya lo vi", `watched-${id}-${k.t}`, () => keep(true, !watched), { kind: "toggle", pressed: yesNo(watched) }),
        button("Quitar", `drop-${id}-${k.t}`, () => keep(false, false))));
  };
  return el("div", { class: "scroll" },
    data.kept.length
      ? data.kept.map(({ video, sections }) => el("article", { class: "card" }, videoTitle(video), meta(video), sections.map((k) => section(video.id, k))))
      : empty("Las partes que marques con «Ver después» aparecen acá, para abrirlas en YouTube cuando puedas mirar el video."));
}

const SHARED_TEXT = {
  invalid: () => ["No se guardó", "Eso no es un link a un video de YouTube."],
  queued: () => ["Guardado en el celular", "Falta enviarlo a la app: se envía solo cuando se pueda."],
  waiting: ({ isNew }) =>
    isNew
      ? ["Guardado", "Se procesa la próxima vez que uses el motor en la PC."]
      : ["Ya lo habías compartido", "Está esperando a que uses el motor en la PC."],
  failed: ({ reason }) => ["Ya lo habías compartido, pero no se pudo procesar", reason],
  ready: ({ item }) => [
    "Ya está en la app",
    { open: "", done: item.kind === "news" ? "La marcaste como vista." : "Ya la terminaste.", discarded: "La descartaste." }[item.status],
  ],
};

/** What happened with the video just shared. */
function sharedCard() {
  const [title, text] = SHARED_TEXT[shared.status](shared);
  const { id, item } = shared;
  const open = () => {
    if (item.kind === "talk") return openTalk(id);
    showClosed.news = item.status !== "open";
    lookingFor = id;
    location.hash = "#noticias";
  };
  const recover = () => mark(`/api/${item.kind === "news" ? "news" : "talks"}/${id}/status`, { status: "open" });
  return el("section", { id: "shared", class: "card", role: "status" },
    el("h2", {}, title),
    shared.title ? el("p", {}, shared.title) : null,
    text ? el("p", { class: "meta" }, text) : null,
    item
      ? el("div", { class: "row" },
          button("Abrir", "open-shared", open, { kind: "primary" }),
          item.status !== "open" ? button("Recuperar", "recover-shared", recover) : null)
      : null);
}

function capturesScreen() {
  const remove = (id, queued) => {
    if (shared?.id === id) shared = null;
    if (!queued) return mark(`/api/captures/${id}/status`, { status: "removed" });
    unqueue(`/api/captures/${id}`);
    render();
  };
  const entry = ({ id, title, status, reason }) => el("li", { "data-id": id },
    el("div", {}, videoLink(id, null, {}, title ?? `youtu.be/${id}`)),
    el("p", { class: "meta" }, { queued: "Sin enviar todavía", waiting: "Esperando al motor de la PC", failed: `No se pudo procesar: ${reason}` }[status]),
    el("div", { class: "row" },
      status === "failed"
        ? button("Volver a intentar", `retry-${id}`, () => mark(`/api/captures/${id}/status`, { status: "waiting" }))
        : null,
      button("Quitar", `remove-${id}`, () => remove(id, status === "queued"))));

  const queued = pending()
    .filter(({ path }) => CAPTURE.test(path))
    .map(({ path, body }) => ({ id: CAPTURE.exec(path)[1], title: body.title, status: "queued" }));
  const known = (data.captures ?? []).filter((capture) => !queued.some((q) => q.id === capture.id));
  const all = [...queued.reverse(), ...known];
  return el("div", { class: "scroll" },
    shared ? sharedCard() : null,
    all.length ? el("ul", { id: "waiting", class: "waiting" }, all.map(entry)) : null,
    !all.length && data.captures && !shared
      ? empty("No hay videos en espera. Para agregar uno, tocá Compartir en YouTube y elegí Ingest.")
      : null,
    !data.captures ? empty(loading ? "Cargando…" : "No se pudo cargar el resto de la lista.") : null);
}

function talkScreen() {
  const talk = data.talk;
  const { sections } = talk;
  const id = talk.video.id;
  // The section where `at` falls: after a refresh, the sections may be others (TALK-08).
  const index = at === END ? sections.length : Math.max(0, sections.findLastIndex((s) => s.t <= at));
  const current = sections[index];
  const keptIn = (s) => talk.kept.filter((k) => k.t >= s.t && k.t < s.until);

  const go = (second) => {
    at = second;
    render();
  };
  const finish = () => {
    if (talk.status !== "done") setStatus("talks", talk, "done");
  };
  const finishAndLeave = () => {
    finish();
    leaveTalk();
  };
  const next = () => {
    at = sections[index + 1]?.t ?? END;
    if (current.until > talk.readUntil) mark(`/api/talks/${id}/progress`, { readUntil: current.until });
    else render();
    if (at === END) finish(); // now and not when leaving: he may close the app on the last screen
  };
  const toggleKept = () => {
    const kept = keptIn(current);
    if (kept.length) for (const k of kept) mark(`/api/talks/${id}/kept/${k.t}`, { kept: false, watched: false });
    else mark(`/api/talks/${id}/kept/${current.t}`, { kept: true, watched: false });
  };

  const segment = (s, i) => el("i", { class: keptIn(s).length ? "kept" : s.until <= talk.readUntil || i === index ? "read" : "" });
  const position = current ? `Parte ${index + 1} de ${sections.length}` : "Terminaste todas las partes";
  const top = [
    el("div", { class: "progress", role: "img", "aria-label": position }, sections.map(segment)),
    el("header", { class: "video" }, el("h1", {}, talk.video.title), talkMeta(talk), el("p", {}, talk.thesis)),
  ];
  const previous = index > 0 ? button("Anterior", "previous", () => go(sections[index - 1].t)) : null;

  if (!current) {
    return [
      ...top,
      el("div", { class: "scroll reading" },
        el("h2", { tabindex: -1 }, "Terminaste la charla"),
        el("p", { class: "text" }, keptText(talk.kept.length)),
        quality(id, talk.quality)),
      el("footer", { class: "row" }, previous, button("Volver a Charlas", "finish", finishAndLeave, { kind: "primary grow" })),
    ];
  }
  const kept = keptIn(current).length > 0;
  return [
    ...top,
    el("div", { class: "scroll reading" },
      videoLink(id, current.t, { class: "time" }, `▶ ${clock(current.t)}`),
      el("h2", { tabindex: -1 }, current.title),
      el("p", { class: "text" }, current.short),
      button("Terminar acá, sin leer el resto", "finish", finishAndLeave, { kind: "link" })),
    el("footer", { class: "row" },
      previous,
      button(kept ? "✓ Para ver" : "Ver después", "keep", toggleKept, { kind: "toggle keep", pressed: yesNo(kept) }),
      button(index === sections.length - 1 ? "Terminar" : "Siguiente", "next", next, { kind: "primary grow" })),
  ];
}

function keptText(count) {
  if (!count) return "No guardaste ninguna parte para ver.";
  return `Guardaste ${count} ${count === 1 ? "parte" : "partes"} para ver en YouTube.`;
}

function quality(id, q) {
  return [
    el("h2", {}, "Calidad"),
    el("dl", {},
      el("dt", {}, "Contenido"), el("dd", {}, q.content),
      el("dt", {}, "Publicidad y sponsors"), el("dd", {}, moments(id, q.ads, "Ninguna.")),
      el("dt", {}, "Necesita la imagen"), el("dd", {}, moments(id, q.needsImage, "Nada.")),
      el("dt", {}, "Título frente al contenido"), el("dd", {}, q.titleVsContent),
      el("dt", {}, "Problemas de la transcripción"),
      el("dd", {}, q.transcriptProblems.length ? el("ul", {}, q.transcriptProblems.map((p) => el("li", {}, p))) : empty("Ninguno."))),
  ];
}

// ---------- drawing ----------

const DRAW = { news: newsScreen, talks: talksScreen, kept: keptScreen, talk: talkScreen, captures: capturesScreen };
let drawn = null; // which screen is drawn, null when it has no contents yet

/** Draws the current screen again. On the same screen, the scroll and the focus stay where they were. */
function render() {
  drawLater = false;
  const { name, id } = screen();
  const view = $("#view");
  // The shared videos kept on the phone are shown even when the app's list cannot be loaded (CAP-04).
  const ready = name === "captures" || (data[name] && (name !== "talk" || data.talk.video.id === id));
  const now = ready ? `${name}/${name === "talk" ? `${id}/${at}` : ""}` : null;
  const same = now !== null && now === drawn;
  const scroll = same ? (view.querySelector(".scroll")?.scrollTop ?? 0) : 0;
  const focused = view.contains(document.activeElement) ? document.activeElement.dataset.key : null;
  const sameTalk = !same && name === "talk" && drawn?.startsWith(`talk/${id}/`);

  view.replaceChildren(...[ready ? DRAW[name]() : loading ? empty("Cargando…") : empty("No se pudo cargar.")].flat());
  drawn = now;
  drawTabs(name);
  if (name === "news" && lookingFor && ready) {
    const card = view.querySelector(`[data-id="${CSS.escape(lookingFor)}"]`);
    if (card) lookingFor = null;
    card?.scrollIntoView();
  }
  if (scroll) view.querySelector(".scroll").scrollTop = scroll;
  if (sameTalk) view.querySelector(".reading h2").focus({ preventScroll: true }); // read aloud from the new section
  else if (focused) view.querySelector(`[data-key="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true });
}

function drawTabs(name) {
  const waiting = (data.kept ?? []).flatMap((group) => group.sections).filter((k) => !k.watchedAt).length;
  $("#tab-kept").textContent = waiting ? `Para ver (${waiting})` : "Para ver";
  for (const [tab, active] of [["news", name === "news"], ["talks", name === "talks" || name === "talk"], ["kept", name === "kept"], ["captures", name === "captures"]]) {
    if (active) $(`#tab-${tab}`).setAttribute("aria-current", "page");
    else $(`#tab-${tab}`).removeAttribute("aria-current");
  }
}

// ---------- startup ----------

const arrived = sharedIn(location.search);
if (arrived) {
  // Kept on the phone before anything else, and out of the address so that reloading does not share it again.
  if (arrived.id) queue({ path: `/api/captures/${arrived.id}`, body: { title: arrived.title } });
  shared = { ...arrived, status: arrived.id ? "queued" : "invalid" };
  history.replaceState(null, "", "/#en-espera");
}

window.addEventListener("hashchange", route);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") load();
});
window.addEventListener("online", () => load());
route();

if ("serviceWorker" in navigator) {
  // After a deploy, the first load has the new page with the old kept code. When the new version takes over, load again.
  // Not on the first visit, when there was no old version.
  if (navigator.serviceWorker.controller) {
    navigator.serviceWorker.addEventListener("controllerchange", () => location.reload(), { once: true });
  }
  // Asked for at once: on its own, the browser takes a few seconds to look for a new version.
  navigator.serviceWorker.register("/sw.js").then((registration) => registration.update()).catch((error) => console.warn("Service worker:", error));
}
