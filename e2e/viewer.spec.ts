// Spec: docs/specs/viewer.md (VIEW-*). Runs against the local viewer on invented items (e2e/start-viewer.py).
// Tests are Given-When-Then. Each test that marks an item resets it first, so a retry starts from the same state.

import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const card = (page: Page, videoId: string) => page.locator(`article[data-video-id="${videoId}"]`);
const visibleIds = (page: Page) =>
  page.locator('[role="tabpanel"]:not([hidden]) .feed article').evaluateAll((els) =>
    els.map((e) => (e as HTMLElement).dataset.videoId));

async function setSeen(request: APIRequestContext, videoId: string, seen: boolean) {
  const response = await request.put(`/api/items/${videoId}/seen`, { data: { seen } });
  expect(response.ok()).toBe(true);
}

test("VIEW-01 shows the Noticias tab with its ready items not seen, last added first", async ({ page }) => {
  // Given an inbox with ready news items, one of them seen, and other items
  // When the page is opened
  await page.goto("/");

  // Then the Noticias tab is selected and lists the news not seen, the last added first
  await expect(page.getByRole("tab", { name: /Noticias/ })).toHaveAttribute("aria-selected", "true");
  await expect.poll(() => visibleIds(page)).toEqual(["noticia1xxx", "noticia2xxx", "marcar00001"]);
  await expect(page.getByRole("tab", { name: /Noticias/ })).toHaveText("Noticias (3)");
});

test("VIEW-01 the Charlas tab lists the talks", async ({ page }) => {
  // Given the page open
  await page.goto("/");

  // When the Charlas tab is chosen
  await page.getByRole("tab", { name: /Charlas/ }).click();

  // Then it lists the ready talks, and no news
  await expect.poll(() => visibleIds(page)).toEqual(["charla1xxxx"]);
  await expect(page).toHaveURL(/#talk$/);
});

test("VIEW-02 a news card shows the video's data, the summary and the facts with links to their second", async ({ page }) => {
  // Given a ready news item of a 90-second video published on 2026-11-20
  // When the page is opened
  await page.goto("/");
  const news = card(page, "noticia1xxx");

  // Then its card has the title linked to the video, channel, date, duration, summary and facts
  await expect(news.getByRole("heading", { name: "Noticia inventada más nueva" })).toBeVisible();
  await expect(news.getByRole("link", { name: "Noticia inventada más nueva" }))
    .toHaveAttribute("href", "https://www.youtube.com/watch?v=noticia1xxx");
  await expect(news.locator(".meta")).toHaveText("Canal de prueba · 20/11/2026 · 1:30");
  await expect(news.locator(".summary")).toHaveText("Un resumen inventado de la noticia nueva. Tiene dos oraciones.");
  await expect(news.locator(".moments li")).toHaveText([
    "0:00Un hecho inventado con un número: 42.",
    "1:01Otro hecho inventado.",
  ]);
  // and each fact opens the video at its exact second, in a new tab
  const fact = news.getByRole("link", { name: "1:01" });
  await expect(fact).toHaveAttribute("href", "https://www.youtube.com/watch?v=noticia1xxx&t=61s");
  await expect(fact).toHaveAttribute("target", "_blank");
});

test("VIEW-02 text from the store is shown as text, never as markup", async ({ page }) => {
  // Given a news item whose title contains HTML
  // When the page is opened
  await page.goto("/");

  // Then the title is shown as written, and no element is made from it
  await expect(card(page, "noticia2xxx").locator("h2")).toHaveText("Noticia vieja <b>sin marcado</b>");
  await expect(card(page, "noticia2xxx").locator("h2 b")).toHaveCount(0);
});

test("VIEW-03 a talk sheet shows its header, thesis, argument in order and quality", async ({ page }) => {
  // Given a ready talk: an interview with two speakers, two sections and one sponsor
  // When its tab is opened
  await page.goto("/#talk");
  const talk = card(page, "charla1xxxx");

  // Then the header has title, channel, speakers, type, date and duration
  await expect(talk.locator("h2")).toHaveText("Charla inventada");
  await expect(talk.locator(".meta"))
    .toHaveText("Canal de prueba · Oradora Inventada, Orador Inventado · Entrevista · 20/11/2026 · 1:30");
  // and the thesis
  await expect(talk.locator(".thesis")).toHaveText("Una tesis inventada en dos oraciones. Sirve solo para los tests.");
  // and the sections in order, each with a link to the second where it starts, its title and its short paragraph
  await expect(talk.locator(".section strong")).toHaveText(["Introducción", "Desarrollo"]);
  await expect(talk.locator(".section").nth(1).getByRole("link", { name: "0:31" }))
    .toHaveAttribute("href", "https://www.youtube.com/watch?v=charla1xxxx&t=31s");
  await expect(talk.locator(".short")).toHaveText(["Un párrafo corto.", "Otro párrafo."]);
  // and the quality: content, sponsors with their second, what needs the image, title against content, transcript
  const quality = talk.locator(".quality");
  await expect(quality).toContainText("Casi todo es contenido; el gancho dura unos segundos.");
  await expect(quality.getByRole("link", { name: "0:50" }))
    .toHaveAttribute("href", "https://www.youtube.com/watch?v=charla1xxxx&t=50s");
  await expect(quality).toContainText("Un sponsor inventado.");
  await expect(quality).toContainText("El título promete lo que la charla da.");
  await expect(quality.locator("dt")).toHaveText(["Contenido", "Publicidad y sponsors", "Necesita la imagen",
    "Título frente al contenido", "Problemas de la transcripción"]);
  // and nothing else: no verdict, no actions, no "for you"
  await expect(talk.locator("h3")).toHaveText(["Tesis", "Argumento", "Calidad"]);
});

test("VIEW-03 the longer version of each section starts collapsed and opens on demand", async ({ page }) => {
  // Given a talk sheet open
  await page.goto("/#talk");
  const first = card(page, "charla1xxxx").locator(".section").first();

  // Then every longer version starts hidden
  await expect(card(page, "charla1xxxx").locator(".long").first()).toBeHidden();
  await expect(card(page, "charla1xxxx").locator(".long").nth(1)).toBeHidden();

  // When "Ver más" of the first section is clicked
  await first.getByText("Ver más").click();

  // Then its longer version shows, and the other stays hidden
  await expect(first.locator(".long")).toHaveText("Un párrafo más largo, con más.");
  await expect(card(page, "charla1xxxx").locator(".long").nth(1)).toBeHidden();
});

test("VIEW-05 an item marked as seen leaves its tab, also in another browser", async ({ page, request, browser }) => {
  // Given a news item not seen
  await setSeen(request, "marcar00001", false);
  await page.goto("/");
  await expect(card(page, "marcar00001")).toBeVisible();

  // When "Marcar como visto" is clicked on it
  await card(page, "marcar00001").getByRole("button", { name: "Marcar como visto" }).click();

  // Then it leaves the tab and the count goes down
  await expect(page.locator(".feed").locator('[data-video-id="marcar00001"]')).toHaveCount(0);
  await expect(page.getByRole("tab", { name: /Noticias/ })).toHaveText("Noticias (2)");

  // and a fresh browser (no shared storage) does not show it either: the state is kept on the PC
  const other = await browser.newContext();
  const otherPage = await other.newPage();
  await otherPage.goto("/");
  await expect.poll(() => visibleIds(otherPage)).toEqual(["noticia1xxx", "noticia2xxx"]);
  await other.close();
  await setSeen(request, "marcar00001", false);
});

test("VIEW-05 Ver vistos shows the seen items and lets Joaquin unmark them", async ({ page, request }) => {
  // Given a seen news item
  await setSeen(request, "visto000001", true);
  await page.goto("/");
  await expect(page.locator(".feed").locator('[data-video-id="visto000001"]')).toHaveCount(0);

  // When "Ver vistos" is clicked
  await page.getByRole("button", { name: /Ver vistos/ }).click();

  // Then the seen item is listed with a button to unmark it
  const seen = page.locator(".seen-list").locator('[data-video-id="visto000001"]');
  await expect(seen).toBeVisible();

  // When it is unmarked
  await seen.getByRole("button", { name: "Desmarcar" }).click();

  // Then it is back in the tab
  await expect(page.locator(".feed").locator('[data-video-id="visto000001"]')).toBeVisible();
  await setSeen(request, "visto000001", true);
});

test("VIEW-06 Pendientes y fallidos lists the pending items and the failed ones with their reason", async ({ page }) => {
  // Given a pending item whose last result was refused, and a failed item
  // When that section is opened
  await page.goto("/");
  await page.getByRole("tab", { name: /Pendientes y fallidos/ }).click();

  // Then the pending item is listed by its title, with why its result was refused
  const pending = page.locator(".pending li");
  await expect(pending).toHaveCount(1);
  await expect(pending).toContainText("Video pendiente inventado");
  await expect(pending.locator(".reason")).toHaveText("el resultado no se guardó: falta el resumen");
  // and the failed one, without a title (YouTube gave none), by its id and with its reason
  const failed = page.locator(".failed li");
  await expect(failed).toHaveCount(1);
  await expect(failed).toContainText("fallido0001");
  await expect(failed.locator(".reason")).toHaveText("el video es privado");
  await expect(page.getByRole("tab", { name: /Pendientes y fallidos/ })).toHaveText("Pendientes y fallidos (2)");
});

test("ADR-0017 the page is readable in dark mode", async ({ browser }) => {
  // Given a browser that prefers dark mode, and one that prefers light mode
  const colors: string[] = [];
  for (const colorScheme of ["light", "dark"] as const) {
    const context = await browser.newContext({ colorScheme });
    const page = await context.newPage();
    await page.goto("/");
    await expect(card(page, "noticia1xxx")).toBeVisible();

    // When the page's background is read
    colors.push(await page.evaluate(() => getComputedStyle(document.body).backgroundColor));
    await context.close();
  }

  // Then dark mode has a dark background and light mode a light one
  const lightness = (rgb: string) => rgb.match(/\d+/g)!.slice(0, 3).map(Number).reduce((a, b) => a + b, 0) / 3;
  expect(lightness(colors[0]!)).toBeGreaterThan(200);
  expect(lightness(colors[1]!)).toBeLessThan(60);
});
