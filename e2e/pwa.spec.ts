// Specs: docs/specs/talks.md (TALK-*), docs/specs/news.md (NEWS-*) and docs/specs/pwa.md (PWA-*), on the screen. Runs
// against the TEST-ONLY server (e2e/worker.ts). Given-When-Then.

import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { section, sendNews, sendTalk, type Item } from "./items";

const tab = (page: Page, name: string) => page.getByRole("navigation").getByRole("link", { name });
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const card = (page: Page, item: Item) => page.locator("article", { hasText: item.title });
const heading = (page: Page, name: string) => page.getByRole("heading", { name, exact: true });
const notice = (page: Page) => page.locator("#notice");

async function openTalks(page: Page) {
  await page.goto("/#charlas");
  await expect(page.locator("#app")).not.toHaveAttribute("aria-busy", "true");
}

async function startReading(page: Page, talk: Item, name = "Leer") {
  await openTalks(page);
  await card(page, talk).getByRole("button", { name, exact: true }).click();
}

/** What the server has for the talk. */
const saved = async (request: APIRequestContext, talk: Item) => (await request.get(`/api/talks/${talk.id}`)).json();
const comeBack = (page: Page) => page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));

test.describe("Charlas", () => {
  test("TALK-01 a talk shows what is needed to choose, and can be discarded and recovered", async ({ page, request }) => {
    // Given a talk
    const talk = await sendTalk(request);
    // When the Charlas tab is opened
    await openTalks(page);
    // Then it shows the video's data, the thesis and the titles of the sections
    const entry = card(page, talk);
    await expect(entry).toContainText(`La tesis inventada de ${talk.id}.`);
    await expect(entry).toContainText("Oradora Inventada · Conferencia · Canal de prueba · 1:06:40 · 20/11/2026");
    await expect(entry.getByRole("listitem")).toHaveText(["La introducción", "El desarrollo", "El cierre"]);
    await expect(entry.getByRole("link", { name: talk.title })).toHaveAttribute("href", `https://www.youtube.com/watch?v=${talk.id}`);
    // And when it is discarded it leaves the list, and can be recovered
    await entry.getByRole("button", { name: "Descartar" }).click();
    await expect(entry).toHaveCount(0);
    await button(page, "Ver terminadas y descartadas").click();
    await page.locator("li", { hasText: talk.title }).getByRole("button", { name: "Recuperar" }).click();
    await expect(entry.getByRole("button", { name: "Leer", exact: true })).toBeVisible();
    await expect.poll(async () => (await saved(request, talk)).status).toBe("open");
  });

  test("TALK-02 one section per screen, with the video's data and the thesis always visible, and the quality at the end", async ({ page, request }) => {
    // Given a talk
    const talk = await sendTalk(request);
    // When it is read
    await startReading(page, talk);
    // Then each screen has one section, with its link to the second, under the video's data
    for (const [title, clock, second] of [["La introducción", "0:00", 0], ["El desarrollo", "1:20", 80], ["El cierre", "1:01:40", 3700]] as const) {
      await expect(heading(page, title)).toBeVisible();
      await expect(page.getByText(`Un párrafo inventado sobre ${title}.`)).toBeVisible();
      await expect(page.getByRole("link", { name: clock })).toHaveAttribute("href", `https://www.youtube.com/watch?v=${talk.id}&t=${second}s`);
      await expect(page.getByText("Un párrafo inventado")).toHaveCount(1);
      await expect(page.locator(".video")).toBeInViewport();
      await expect(page.locator(".video")).toContainText(talk.title);
      await expect(page.locator(".video")).toContainText("La tesis inventada");
      await button(page, title === "El cierre" ? "Terminar" : "Siguiente").click();
    }
    // And after the last one comes the quality
    await expect(heading(page, "Calidad")).toBeVisible();
    await expect(page.getByText("Un sponsor inventado.")).toBeVisible();
    await expect(page.getByText("Un nombre mal oído.")).toBeVisible();
    await expect(page.locator(".video")).toContainText(talk.title);
  });

  test("TALK-02 a long thesis does not push the section nor the buttons off a small screen", async ({ page, request }) => {
    // Given a small phone and a talk with a very long title
    await page.setViewportSize({ width: 360, height: 560 });
    const id = (await sendTalk(request)).id;
    const talk = await sendTalk(request, { item: { id, title: `Charla ${id} ${"con un título muy largo ".repeat(14)}`.trim() }, writtenAt: "2026-12-05T10:00:00Z" });
    // When it is read
    await startReading(page, talk);
    // Then the section and the buttons are on the screen
    await expect(heading(page, "La introducción")).toBeInViewport();
    await expect(button(page, "Siguiente")).toBeInViewport({ ratio: 1 });
  });

  test("TALK-03 it continues at the first section not read, also on another device", async ({ page, request, browser }) => {
    // Given a talk whose first section was read
    const talk = await sendTalk(request);
    await startReading(page, talk);
    await button(page, "Siguiente").click();
    await expect(heading(page, "El desarrollo")).toBeVisible();
    // When he goes back a section, it is only to look
    await button(page, "Anterior").click();
    await expect(heading(page, "La introducción")).toBeVisible();
    await expect.poll(async () => (await saved(request, talk)).readUntil).toBe(80);
    // Then on another device it opens at the second one
    const other = await (await browser.newContext()).newPage();
    await startReading(other, talk, "Seguir leyendo");
    await expect(heading(other, "El desarrollo")).toBeVisible();
  });

  test("TALK-04 TALK-05 a section is kept to watch later, watched and taken out of Para ver", async ({ page, request }) => {
    // Given a talk open at its second section
    const talk = await sendTalk(request);
    await startReading(page, talk);
    await button(page, "Siguiente").click();
    // When the section is kept
    await button(page, "Ver después").click();
    // Then he stays there, and it can be undone and kept again
    await expect(heading(page, "El desarrollo")).toBeVisible();
    await page.getByRole("button", { name: "Para ver", pressed: true }).click();
    await button(page, "Ver después").click();
    // And Para ver has it, grouped by video, with its link to the second
    await tab(page, "Para ver").click();
    const group = card(page, talk);
    await expect(group.getByRole("heading", { name: "El desarrollo" })).toBeVisible();
    await expect(group.getByRole("link", { name: "Abrir en 1:20" })).toHaveAttribute("href", `https://www.youtube.com/watch?v=${talk.id}&t=80s`);
    // And it can be marked as watched and unmarked
    await group.getByRole("button", { name: "Ya lo vi" }).click();
    await expect.poll(async () => (await saved(request, talk)).kept[0].watchedAt).not.toBeNull();
    await group.getByRole("button", { name: "Visto", pressed: true }).click();
    await expect.poll(async () => (await saved(request, talk)).kept[0].watchedAt).toBeNull();
    // And taken out
    await group.getByRole("button", { name: "Quitar" }).click();
    await expect(group).toHaveCount(0);
    await expect.poll(async () => (await saved(request, talk)).kept).toEqual([]);
  });

  test("TALK-06 a talk can be finished without reading the rest, and its kept sections stay", async ({ page, request }) => {
    // Given a talk with a kept section
    const talk = await sendTalk(request);
    await startReading(page, talk);
    await button(page, "Ver después").click();
    // When it is finished there
    await button(page, "Terminar acá, sin leer el resto").click();
    // Then it leaves the list and can be recovered, and its section is still in Para ver
    await expect(button(page, "Ver terminadas y descartadas")).toBeVisible();
    await expect(card(page, talk)).toHaveCount(0);
    await button(page, "Ver terminadas y descartadas").click();
    await expect(page.locator("li", { hasText: talk.title })).toContainText("Terminada");
    await tab(page, "Para ver").click();
    await expect(card(page, talk).getByRole("heading", { name: "La introducción" })).toBeVisible();
  });

  test("TALK-06 a talk read to the end is finished at once, even if the app is closed on the last screen", async ({ page, request }) => {
    // Given a talk open at its last section
    const talk = await sendTalk(request, { sections: [section(0, "La única parte")] });
    await startReading(page, talk);
    // When he touches Terminar
    await button(page, "Terminar").click();
    // Then the talk is finished, with the last screen still there
    await expect(heading(page, "Terminaste la charla")).toBeVisible();
    await expect.poll(async () => (await saved(request, talk)).status).toBe("done");
    // And it is not in the list any more
    await button(page, "Volver a Charlas").click();
    await expect(button(page, "Ver terminadas y descartadas")).toBeVisible();
    await expect(card(page, talk)).toHaveCount(0);
  });

  test("TALK-07 the started talks come first, and there is no count of talks left", async ({ page, request }) => {
    // Given an older talk already started and a newer one
    const older = await sendTalk(request, { addedAt: "2026-12-10T10:00:00Z" });
    const newer = await sendTalk(request, { addedAt: "2026-12-11T10:00:00Z" });
    await request.put(`/api/talks/${older.id}/progress`, { data: { readUntil: 80 } });
    // When the list is opened
    await openTalks(page);
    // Then the started one is above, and the tab has only its name
    const titles = await page.locator("article h2").allTextContents();
    expect(titles.indexOf(older.title)).toBeLessThan(titles.indexOf(newer.title));
    await expect(tab(page, "Charlas")).toHaveText("Charlas");
  });

  test("TALK-08 a section kept before the talk was split again shows as kept where it falls", async ({ page, request }) => {
    // Given a section kept at 80, and the talk processed again with a section from 50 on
    const talk = await sendTalk(request);
    await request.put(`/api/talks/${talk.id}/kept/80`, { data: { kept: true, watched: false } });
    await sendTalk(request, { item: talk, writtenAt: "2026-12-05T10:00:00Z", sections: [section(0, "Parte A"), section(50, "Parte B")] });
    // When that section is read
    await startReading(page, talk);
    await expect(button(page, "Ver después")).toBeVisible();
    await button(page, "Siguiente").click();
    // Then it shows as kept, and undoing it works
    await page.getByRole("button", { name: "Para ver", pressed: true }).click();
    await expect(button(page, "Ver después")).toBeVisible();
    await expect.poll(async () => (await saved(request, talk)).kept).toEqual([]);
  });
});

test.describe("Noticias", () => {
  test("NEWS-01 a card has its summary and facts, and can be marked as seen and unmarked", async ({ page, request }) => {
    // Given a news card
    const news = await sendNews(request);
    // When the app is opened
    await page.goto("/");
    // Then the card shows its contents, with links to the second
    const entry = card(page, news);
    await expect(entry).toContainText(`El resumen inventado de ${news.id}.`);
    await expect(entry).toContainText("Canal de prueba · 1:06:40 · 20/11/2026");
    await expect(entry.getByRole("listitem")).toContainText("Un hecho inventado con un número: 42.");
    await expect(entry.getByRole("link", { name: "1:15" })).toHaveAttribute("href", `https://www.youtube.com/watch?v=${news.id}&t=75s`);
    // And marked as seen it leaves the list, is among the seen ones, and can be unmarked
    await entry.getByRole("button", { name: "Marcar como visto" }).click();
    await expect(entry).toHaveCount(0);
    await button(page, "Ver vistos").click();
    await entry.getByRole("button", { name: "Desmarcar" }).click();
    await expect(entry.getByRole("button", { name: "Marcar como visto" })).toBeVisible();
  });

  test("NEWS-01 text from the videos is shown as text, never as markup", async ({ page, request }) => {
    // Given a title with markup
    const title = `<img src=x onerror="document.title='roto'"> ${Date.now()}`;
    await sendNews(request, title);
    // When the list is shown
    await page.goto("/");
    // Then the markup is read as text and does nothing
    await expect(page.getByRole("link", { name: title })).toBeVisible();
    await expect(page).toHaveTitle("Ingest");
  });
});

test.describe("The app", () => {
  test("PWA-01 has what Chrome needs to offer installing it", async ({ page, request }) => {
    // Given the app
    await page.goto("/");
    // When its manifest is read
    const manifestHref = await page.locator('link[rel="manifest"]').getAttribute("href");
    const manifest = await (await request.get(manifestHref!)).json();
    // Then it has a name, icons that load and a service worker
    await expect(page).toHaveTitle("Ingest");
    expect(manifest).toMatchObject({ name: "Ingest", display: "standalone", start_url: "/" });
    const sizes = manifest.icons.map((i: { sizes: string }) => i.sizes);
    expect(sizes).toEqual(expect.arrayContaining(["192x192", "512x512"]));
    expect(manifest.icons.some((i: { purpose?: string }) => i.purpose === "maskable")).toBe(true);
    for (const icon of manifest.icons) expect((await request.get(icon.src)).ok()).toBe(true);
    await expect.poll(() => page.evaluate(async () => !!(await navigator.serviceWorker.getRegistration()))).toBe(true);
  });

  test("PWA-01 the phone's back button goes from a talk to the list", async ({ page, request }) => {
    // Given a talk open from the list
    const talk = await sendTalk(request);
    await startReading(page, talk);
    await expect(heading(page, "La introducción")).toBeVisible();
    // When he goes back
    await page.goBack();
    // Then he is in the list, not out of the app
    await expect(card(page, talk)).toBeVisible();
  });

  test("PWA-03 coming back refreshes the list", async ({ page, request }) => {
    // Given the list open
    await openTalks(page);
    // When a talk arrives and the app comes back to the front
    const talk = await sendTalk(request);
    await expect(card(page, talk)).toHaveCount(0);
    await comeBack(page);
    // Then it is there
    await expect(card(page, talk)).toBeVisible();
  });

  test("PWA-03 coming back does not move him from the section he is reading", async ({ page, request }) => {
    // Given a talk open at its second section
    const talk = await sendTalk(request);
    await startReading(page, talk);
    await button(page, "Siguiente").click();
    await expect.poll(async () => (await saved(request, talk)).readUntil).toBe(80);
    // When the talk is processed again, he read it all on another device, and the app comes back to the front
    await request.put(`/api/talks/${talk.id}/progress`, { data: { readUntil: 4000 } });
    const sections = [section(0, "Nueva A"), section(40, "Nueva B"), section(80, "El desarrollo, mejor contado"), section(3700, "Nueva D")];
    await sendTalk(request, { item: talk, writtenAt: "2026-12-05T10:00:00Z", sections });
    await comeBack(page);
    // Then he sees the new text of the same second of the video
    await expect(heading(page, "El desarrollo, mejor contado")).toBeVisible();
  });

  test("PWA-09 the phone keeps the app and the marks to be sent, never the cards or sheets", async ({ page, request, context }) => {
    // Given a talk and a card already shown, and a mark that could not be sent
    const talk = await sendTalk(request);
    const news = await sendNews(request);
    await page.goto("/");
    await expect(card(page, news)).toBeVisible();
    await startReading(page, talk);
    await expect(heading(page, "La introducción")).toBeVisible();
    await context.setOffline(true);
    await button(page, "Siguiente").click();
    await expect(notice(page)).toContainText("Sin conexión");
    // When everything the browser keeps is read
    const kept = await page.evaluate(async () => {
      const paths: string[] = [];
      let text = JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage });
      for (const name of await caches.keys()) {
        const cache = await caches.open(name);
        for (const req of await cache.keys()) {
          paths.push(new URL(req.url).pathname);
          text += await (await cache.match(req))!.text();
        }
      }
      return { paths, text, databases: (await indexedDB.databases()).length };
    });
    // Then there are the app's files and the mark, and nothing of the contents
    expect(kept.paths.length).toBeGreaterThan(0);
    expect(kept.paths.filter((path) => path.startsWith("/api/"))).toEqual([]);
    expect(kept.text).toContain(`/api/talks/${talk.id}/progress`);
    for (const content of [talk.title, news.title, "inventad"]) expect(kept.text).not.toContain(content);
    expect(kept.databases).toBe(0);
  });

  test("PWA-10 is in Spanish, fits 360 px in every screen and has a dark mode", async ({ browser, request }) => {
    // Given a talk with a kept section, a card and a title without spaces
    const talk = await sendTalk(request);
    await request.put(`/api/talks/${talk.id}/kept/0`, { data: { kept: true, watched: false } });
    await sendNews(request, `Título${"larguísimo".repeat(12)}`);
    const open = async (colorScheme: "light" | "dark") =>
      (await browser.newContext({ viewport: { width: 360, height: 740 }, colorScheme })).newPage();
    const light = await open("light");
    // When each screen is opened at 360 px
    for (const screen of ["#noticias", "#charlas", "#para-ver", `#charla/${talk.id}`]) {
      await light.goto(`/${screen}`);
      await expect(light.getByRole("heading").first()).toBeVisible();
      // Then nothing is wider than the screen
      const widths = await light.evaluate(() => [document.documentElement, ...document.querySelectorAll("#app, #view, .scroll")].map((e) => e.scrollWidth));
      expect(Math.max(...widths), screen).toBeLessThanOrEqual(360);
    }
    expect(await light.locator("html").getAttribute("lang")).toBe("es");
    // And the dark mode has other colors
    const dark = await open("dark");
    await dark.goto("/");
    const background = (page: Page) => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    expect(await background(dark)).not.toBe(await background(light));
  });

  test("PWA-11 without connection he goes on reading the open talk, and the marks are sent when it returns", async ({ page, request, context }) => {
    // Given a talk open, and the connection lost
    const talk = await sendTalk(request);
    const other = await sendTalk(request);
    await startReading(page, talk);
    await expect(heading(page, "La introducción")).toBeVisible();
    await context.setOffline(true);
    // When he reads on and keeps a section
    await button(page, "Siguiente").click();
    await button(page, "Ver después").click();
    await button(page, "Siguiente").click();
    // Then he can, and the app says that it is not saved yet
    await expect(heading(page, "El cierre")).toBeVisible();
    await expect(notice(page)).toContainText("Sin conexión");
    expect((await saved(request, talk)).readUntil).toBe(0);
    // And another talk needs connection, without losing the place in the list
    await tab(page, "Charlas").click();
    await card(page, other).getByRole("button", { name: "Leer", exact: true }).click();
    await expect(notice(page)).toContainText("Para abrir una charla necesitás conexión");
    await expect(card(page, other)).toBeVisible();
    // And when the connection returns everything is sent and the notice goes
    await context.setOffline(false);
    await expect.poll(async () => (await saved(request, talk)).readUntil).toBe(3700);
    expect((await saved(request, talk)).kept.map((k: { t: number }) => k.t)).toEqual([80]);
    await expect(notice(page)).toBeHidden();
  });

  test("PWA-09 a new version of the app replaces the one kept on the phone at once, on the same screen", async ({ page }) => {
    // Given the app open on a screen, kept on the phone, and not reloaded by that first time
    await page.goto("/#en-espera");
    await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller)).toBe(true);
    await page.reload();
    await page.evaluate(() => document.body.setAttribute("data-old", "yes"));
    // When a new version takes over (for the browser, another address of the service worker is another version)
    await page.evaluate(() => navigator.serviceWorker.register("/sw.js?another-version").then(() => {}));
    // Then the page is loaded again, so that it never mixes the new page with the old code
    await expect(page.locator("body[data-old]")).toHaveCount(0);
    await expect(page).toHaveURL(/#en-espera$/);
    await expect(page.locator("#tab-captures")).toHaveAttribute("aria-current", "page");
  });

  test("PWA-11 marks made without connection are sent even if the app was closed", async ({ page, request, context }) => {
    // Given a mark made without connection
    const talk = await sendTalk(request);
    await startReading(page, talk);
    await expect(heading(page, "La introducción")).toBeVisible();
    await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller)).toBe(true);
    await context.setOffline(true);
    await button(page, "Siguiente").click();
    await expect(notice(page)).toContainText("Sin conexión");
    // When the app is closed and opened again, still without connection
    await page.close();
    const again = await context.newPage();
    await again.goto("/#charlas");
    await expect(notice(again)).toContainText("Sin conexión");
    // Then when the connection returns the mark is sent
    await context.setOffline(false);
    await expect.poll(async () => (await saved(request, talk)).readUntil).toBe(80);
  });
});

test.describe("The app, with the server's answers changed by the test", () => {
  // Once the service worker controls the page, Playwright no longer sees nor changes the page's requests.
  test.use({ serviceWorkers: "block" });

  test("PWA-03 a refresh during a tap does not lose the tap", async ({ page, request }) => {
    // Given a talk open, and a finger down on Siguiente
    const talk = await sendTalk(request);
    await startReading(page, talk);
    await expect(heading(page, "La introducción")).toBeVisible();
    await expect(page.locator("#app")).toHaveAttribute("aria-busy", "false");
    await button(page, "Siguiente").hover();
    await page.mouse.down();
    // When the refresh brings a new sheet before the finger is up
    const sections = [section(0, "La introducción, mejor contada"), section(80, "El desarrollo, mejor contado")];
    await sendTalk(request, { item: talk, writtenAt: "2026-12-05T10:00:00Z", sections });
    const refreshed = page.waitForResponse(`**/api/talks/${talk.id}`);
    await comeBack(page);
    await refreshed;
    await expect(page.locator("#app")).toHaveAttribute("aria-busy", "false");
    await page.mouse.up();
    // Then he is in the next section, with its new text
    await expect(heading(page, "El desarrollo, mejor contado")).toBeVisible();
    await expect.poll(async () => (await saved(request, talk)).readUntil).toBe(80);
  });

  test("PWA-08 an expired session offers to log in again, and keeps what was marked", async ({ page, request }) => {
    // Given a talk open, and what Access does when the session expired: redirect API calls to its login page
    const talk = await sendTalk(request);
    await startReading(page, talk);
    await page.route("**/api/**", (route) =>
      route.fulfill({ status: 302, headers: { Location: "https://e2e.cloudflareaccess.com/cdn-cgi/access/login" } }),
    );
    // When he marks a section as read
    await button(page, "Siguiente").click();
    // Then the app says so and offers to log in
    await expect(notice(page)).toContainText("Tu sesión venció");
    await expect(button(page, "Entrar de nuevo")).toBeVisible();
    // And after logging in the mark is sent
    await page.unroute("**/api/**");
    await button(page, "Entrar de nuevo").click();
    await expect.poll(async () => (await saved(request, talk)).readUntil).toBe(80);
  });

  test("PWA-11 a mark that the server refuses is not tried forever", async ({ page, request }) => {
    // Given a talk open, and a server that refuses its marks
    const talk = await sendTalk(request);
    await startReading(page, talk);
    await page.route("**/progress", (route) => route.fulfill({ status: 400, json: { error: "no" } }));
    // When he marks a section as read
    await button(page, "Siguiente").click();
    // Then the app says so and forgets the mark
    await expect(notice(page)).toContainText("No se pudo guardar");
    expect(await page.evaluate(() => localStorage.getItem("ingest.pending"))).toBe("[]");
  });
});
