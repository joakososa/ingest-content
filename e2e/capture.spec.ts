// Spec: docs/specs/capture.md (CAP-*), the phone's part. Android's share menu cannot be opened here: the tests open the
// address that Android opens, as the manifest says. Runs against the TEST-ONLY server (e2e/worker.ts). Given-When-Then.

import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { randomId, sendNews, sendTalk } from "./items";

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const confirmation = (page: Page) => page.locator("#shared");
const entry = (page: Page, id: string) => page.locator(`#waiting li[data-id="${id}"]`);
const notice = (page: Page) => page.locator("#notice");

/** What Android opens when a link is shared to the app. */
async function share(page: Page, params: Record<string, string>) {
  await page.goto(`/?${new URLSearchParams(params)}`);
}
const shareVideo = (page: Page, id: string, title = "Una charla inventada") =>
  share(page, { title, text: `https://youtu.be/${id}?si=rastreo` });

type Capture = { id: string; status: string; title: string | null };
const inApp = async (request: APIRequestContext, id: string) =>
  ((await (await request.get("/api/captures")).json()) as Capture[]).find((capture) => capture.id === id);
const fail = (request: APIRequestContext, id: string, reason: string) =>
  request.put(`/api/sync/captures/${id}/failure`, { data: { reason } });

/** The service worker answers the shared address once it controls the page. */
async function openInstalled(page: Page) {
  await page.goto("/");
  await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller)).toBe(true);
}

test("CAP-01 the app offers itself to receive links, with the parameters that the page reads", async ({ request }) => {
  // Given the manifest that Android reads
  const manifest = await (await request.get("/manifest.webmanifest")).json();
  // When its share target is read
  // Then a share opens the app with the link in the address
  expect(manifest.share_target).toEqual({ action: "/", method: "GET", params: { title: "title", text: "text", url: "url" } });
});

test("CAP-01 sharing saves the video at once and confirms it", async ({ page, request }) => {
  // Given a video that the app does not have
  const id = randomId();
  // When it is shared
  await shareVideo(page, id);
  // Then the app confirms it with no other step, and it is waiting
  await expect(confirmation(page)).toContainText("Guardado");
  await expect(entry(page, id)).toContainText("Una charla inventada");
  await expect(entry(page, id)).toContainText("Esperando");
  expect(await inApp(request, id)).toMatchObject({ status: "waiting", title: "Una charla inventada" });
  // And opening the page again does not share it again
  expect(new URL(page.url()).search).toBe("");
});

test("CAP-02 every form of a video's link is the same video, and the rest is not", async ({ page }) => {
  // Given links in the forms that YouTube gives, and others that are not of a video
  await page.goto("/");
  const id = "aB3-_xYz019";
  const videos = [
    `https://youtu.be/${id}`,
    `https://youtu.be/${id}?si=rastreo&t=90`,
    `https://www.youtube.com/watch?v=${id}`,
    `https://m.youtube.com/watch?app=desktop&v=${id}&list=PL123&t=1m30s`,
    `https://music.youtube.com/watch?v=${id}`,
    `https://youtube.com/shorts/${id}?feature=share`,
    `https://www.youtube.com/live/${id}`,
    `https://www.youtube.com/embed/${id}`,
    `Mirá esto: https://youtu.be/${id}. Está bueno`,
    `HTTPS://WWW.YOUTUBE.COM/watch?v=${id}`,
  ];
  const others = [
    "",
    "un texto sin link",
    "https://www.youtube.com/playlist?list=PL123",
    "https://www.youtube.com/@canal",
    "https://www.youtube.com/watch?v=corto",
    `https://example.com/watch?v=${id}`,
    `https://youtube.com.example.com/watch?v=${id}`,
    `https://example.com/?u=https://youtu.be/${id}`,
    id,
  ];
  // When the app reads them
  const read = (texts: string[]) =>
    page.evaluate(async (list) => {
      const path = "/share.js"; // a variable, so that TypeScript does not look for it
      const { videoIdIn } = await import(path);
      return list.map((text) => videoIdIn(text));
    }, texts);
  // Then it finds that video in the first ones and nothing in the others
  expect(await read(videos)).toEqual(videos.map(() => id));
  expect(await read(others)).toEqual(others.map(() => null));
});

test("CAP-02 the link is found in any of the parameters, and its text is not taken as a title", async ({ page, request }) => {
  // Given apps that send the link in different places
  const [asUrl, asTitle] = [randomId(), randomId()];
  // When they share
  await share(page, { url: `https://www.youtube.com/watch?v=${asUrl}` });
  await expect(entry(page, asUrl)).toContainText("Esperando");
  await share(page, { title: `https://youtu.be/${asTitle}` });
  await expect(entry(page, asTitle)).toContainText("Esperando");
  // Then both are saved, without a title
  expect(await inApp(request, asUrl)).toMatchObject({ title: null });
  expect(await inApp(request, asTitle)).toMatchObject({ title: null });
});

test("CAP-02 something that is not a YouTube video is not saved, and the app says so", async ({ page }) => {
  // Given a link of another site
  // When it is shared
  await share(page, { title: "Otra cosa", text: "https://example.com/nota" });
  // Then the app says that it was not saved, and nothing is left to send
  await expect(confirmation(page)).toContainText("No se guardó");
  expect(await page.evaluate(() => localStorage.getItem("ingest.pending") ?? "[]")).toBe("[]");
});

test("CAP-03 sharing again says that it is waiting, or that it failed and why", async ({ page, request }) => {
  // Given a video already shared
  const id = randomId();
  await shareVideo(page, id);
  await expect(entry(page, id)).toBeVisible();
  // When it is shared again
  await shareVideo(page, id);
  // Then the app says that it was already waiting, and it is there once
  await expect(confirmation(page)).toContainText("Ya lo habías compartido");
  await expect(entry(page, id)).toHaveCount(1);
  // And if it failed meanwhile, it says why
  await fail(request, id, "Es privado.");
  await shareVideo(page, id);
  await expect(confirmation(page)).toContainText("Es privado.");
});

test("CAP-03 sharing a talk already in the app lets him open it, and recover it if it was discarded", async ({ page, request }) => {
  // Given a discarded talk
  const talk = await sendTalk(request);
  await request.put(`/api/talks/${talk.id}/status`, { data: { status: "discarded" } });
  // When it is shared
  await shareVideo(page, talk.id);
  // Then the app says that it has it and that it was discarded, and recovers it
  await expect(confirmation(page)).toContainText("Ya está en la app");
  await expect(confirmation(page)).toContainText(talk.title);
  await expect(confirmation(page)).toContainText("descartaste");
  await confirmation(page).getByRole("button", { name: "Recuperar" }).click();
  await expect(confirmation(page).getByRole("button", { name: "Recuperar" })).toHaveCount(0);
  await expect.poll(async () => (await (await request.get(`/api/talks/${talk.id}`)).json()).status).toBe("open");
  // And opens it
  await confirmation(page).getByRole("button", { name: "Abrir" }).click();
  await expect(page.getByRole("heading", { name: "La introducción" })).toBeVisible();
});

test("CAP-03 sharing a news card already seen lets him open it among the seen ones", async ({ page, request }) => {
  // Given a card marked as seen
  const news = await sendNews(request);
  await request.put(`/api/news/${news.id}/status`, { data: { status: "done" } });
  // When it is shared and opened
  await shareVideo(page, news.id);
  await expect(confirmation(page).getByRole("button", { name: "Recuperar" })).toBeVisible();
  await confirmation(page).getByRole("button", { name: "Abrir" }).click();
  // Then its card is on the screen
  await expect(page.getByRole("link", { name: news.title })).toBeInViewport();
});

test("CAP-04 without connection the video is kept on the phone and sent when it returns", async ({ page, request, context }) => {
  // Given the installed app and no connection
  const id = randomId();
  await openInstalled(page);
  await context.setOffline(true);
  // When a video is shared
  await shareVideo(page, id);
  // Then the app opens, keeps it and says that it was not sent yet
  await expect(confirmation(page)).toContainText("Guardado en el celular");
  await expect(entry(page, id)).toContainText("Sin enviar");
  await expect(notice(page)).toContainText("Sin conexión");
  // And it is sent when the connection returns, even if the app was closed
  await page.close();
  const again = await context.newPage();
  await again.goto("/#en-espera");
  await expect(entry(again, id)).toContainText("Sin enviar");
  await context.setOffline(false);
  await expect.poll(async () => (await inApp(request, id))?.status).toBe("waiting");
  await expect(entry(again, id)).toContainText("Esperando");
});

test("CAP-04 a video shared without connection can be removed before it is sent", async ({ page, request, context }) => {
  // Given a video kept on the phone
  const id = randomId();
  await openInstalled(page);
  await context.setOffline(true);
  await shareVideo(page, id);
  // When it is removed and the connection returns
  await entry(page, id).getByRole("button", { name: "Quitar" }).click();
  await expect(entry(page, id)).toHaveCount(0);
  await context.setOffline(false);
  await expect(notice(page)).toBeHidden();
  // Then it never reaches the app
  expect(await inApp(request, id)).toBeUndefined();
});

test("CAP-04 the shared address is answered by the phone, before any login", async ({ page, context }) => {
  // Given the installed app, and a server that only redirects to the login page (the session expired)
  await openInstalled(page);
  const asked: string[] = [];
  await context.route("**/*", (route) => {
    asked.push(new URL(route.request().url()).search);
    return route.fulfill({ status: 302, headers: { Location: "https://e2e.cloudflareaccess.com/cdn-cgi/access/login" } });
  });
  const id = randomId();
  // When a video is shared
  await shareVideo(page, id);
  // Then the video is on the phone, and the shared address never went to the server
  await expect(entry(page, id)).toContainText("Sin enviar");
  expect(asked.filter((search) => search.includes(id))).toEqual([]);
});

test.describe("with the server's answers changed by the test", () => {
  // Once the service worker controls the page, Playwright no longer sees nor changes the page's requests.
  test.use({ serviceWorkers: "block" });

  test("CAP-04 with the session expired the video is kept and sent after logging in", async ({ page, request }) => {
    // Given an expired session
    const id = randomId();
    await page.route("**/api/**", (route) =>
      route.fulfill({ status: 302, headers: { Location: "https://e2e.cloudflareaccess.com/cdn-cgi/access/login" } }),
    );
    // When a video is shared
    await shareVideo(page, id);
    // Then the app says that the session expired and that the video is on the phone
    await expect(notice(page)).toContainText("Tu sesión venció");
    await expect(entry(page, id)).toContainText("Sin enviar");
    // And after logging in it is sent
    await page.unroute("**/api/**");
    await button(page, "Entrar de nuevo").click();
    await expect(entry(page, id)).toContainText("Esperando");
    expect(await inApp(request, id)).toMatchObject({ status: "waiting" });
  });
});

test("CAP-05 the list shows what failed and why, and lets him send it again or remove it", async ({ page, request }) => {
  // Given a video that failed and one waiting
  const [failed, waiting] = [randomId(), randomId()];
  for (const id of [failed, waiting]) await request.put(`/api/captures/${id}`, { data: { title: null } });
  await fail(request, failed, "No tiene subtítulos.");
  // When the list is opened
  await page.goto("/#en-espera");
  // Then each one says how it is; without a title, its link is shown
  await expect(entry(page, waiting)).toContainText("Esperando");
  await expect(entry(page, failed)).toContainText("No tiene subtítulos.");
  await expect(entry(page, failed).getByRole("link")).toHaveAttribute("href", `https://www.youtube.com/watch?v=${failed}`);
  await expect(entry(page, waiting).getByRole("button", { name: "Volver a intentar" })).toHaveCount(0);
  // And the failed one can be sent again
  await entry(page, failed).getByRole("button", { name: "Volver a intentar" }).click();
  await expect(entry(page, failed)).toContainText("Esperando");
  await expect.poll(async () => (await inApp(request, failed))?.status).toBe("waiting");
  // And the other one removed
  await entry(page, waiting).getByRole("button", { name: "Quitar" }).click();
  await expect(entry(page, waiting)).toHaveCount(0);
  await expect.poll(async () => await inApp(request, waiting)).toBeUndefined();
});

test("CAP-05 the list fits 360 px, also with a long title", async ({ browser, request }) => {
  // Given a failed video with a title without spaces, and the four tabs
  const id = randomId();
  await request.put(`/api/captures/${id}`, { data: { title: "larguísimo".repeat(20) } });
  await fail(request, id, "Una razón inventada bastante larga. ".repeat(5));
  const page = await (await browser.newContext({ viewport: { width: 360, height: 740 } })).newPage();
  // When the list is opened
  await page.goto("/#en-espera");
  await expect(entry(page, id)).toBeVisible();
  // Then nothing is wider than the screen
  const widths = await page.evaluate(() => [document.documentElement, ...document.querySelectorAll("#app, .tabs, #view, .scroll")].map((e) => e.scrollWidth));
  expect(Math.max(...widths)).toBeLessThanOrEqual(360);
});
