// The API and the marks still to be sent (docs/specs/pwa.md, PWA-08, PWA-09, PWA-11).

export class SessionExpired extends Error {}
export class Offline extends Error {}
export class ServerProblem extends Error {}

async function call(method, path, body) {
  let res;
  try {
    res = await fetch(path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      credentials: "same-origin",
      redirect: "manual", // Access answers an expired session with a redirect to its login page
    });
  } catch {
    throw new Offline();
  }
  if (res.type === "opaqueredirect" || res.status === 401 || res.status === 403) throw new SessionExpired();
  if (res.status >= 500 || res.status === 429) throw new ServerProblem(`${method} ${path}: ${res.status}`);
  return res;
}

/** The JSON of a GET, or null when it does not exist. */
export async function get(path) {
  const res = await call("GET", path);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`GET ${path}: ${res.status}`);
  try {
    return await res.json();
  } catch {
    throw new Offline(); // the connection was lost halfway
  }
}

// ---------- marks and shared videos still to be sent ----------
// The only thing of Joaquin's that the phone keeps: `{path, body}` of each PUT, never cards or sheets (PWA-09, CAP-04). A PUT says the
// final state, so for each path only the last mark matters and sending it twice is harmless.

const KEY = "ingest.pending";
let memory = null; // used only when the browser refuses to store

export function pending() {
  if (memory) return memory;
  try {
    return JSON.parse(localStorage.getItem(KEY)) ?? [];
  } catch {
    return [];
  }
}

function save(marks) {
  try {
    localStorage.setItem(KEY, JSON.stringify(marks));
    memory = null;
  } catch {
    memory = marks;
  }
}

export function queue(mark) {
  save([...pending().filter((m) => m.path !== mark.path), mark]);
}

export function unqueue(path) {
  save(pending().filter((m) => m.path !== path));
}

let sending = null;

/**
 * Sends what is pending, one at a time, and calls `onSent(path, status, answer)` for each one that was accepted. Answers
 * whether the server refused any mark (those are forgotten).
 */
export function sendPending(onSent) {
  sending ??= (async () => {
    let refused = false;
    for (let mark = pending()[0]; mark; mark = pending()[0]) {
      const res = await call("PUT", mark.path, mark.body);
      // If it was marked again meanwhile, the new mark stays in the queue.
      const sent = JSON.stringify(mark);
      save(pending().filter((m) => JSON.stringify(m) !== sent));
      if (res.ok) onSent(mark.path, res.status, await res.json().catch(() => null));
      else refused = true;
    }
    return refused;
  })().finally(() => (sending = null));
  return sending;
}
