// Contract test of the HTTP API against docs/contracts/openapi.yaml (ADR-0014): every answer's status is documented
// for its operation, its body matches the documented schema, its documented headers are present, and every
// documented answer is exercised by some scenario here. Given-When-Then.

import { describe, expect, it } from "vitest";
import { parse } from "yaml";
import openapiText from "../docs/contracts/openapi.yaml?raw";
import { call, token, type CallOptions } from "./helpers";
import { deref, schemaErrors } from "./contract";
import { SYNC_ITEM_SCHEMA } from "../src/sync-schema";
import { givenANewsCard, givenATalk, keep, news, talk, videoId } from "./items";

type Operation = { responses: Record<string, Response> };
type Response = {
  headers?: Record<string, { required?: boolean; schema: unknown }>;
  content?: Record<string, { schema: unknown }>;
};

const openapi = deref(parse(openapiText)) as {
  paths: Record<string, Record<string, Operation>>;
  components: { schemas: Record<string, unknown> };
};
const exercised = new Set<string>();

/** The documented path template for a concrete path; literal paths win over templated ones. */
function templateFor(path: string): string | undefined {
  const pathOnly = path.split("?")[0]!;
  const matches = Object.keys(openapi.paths).filter((template) => {
    const pattern = template.replace(/\{[^}]+\}/g, "[^/]+");
    return new RegExp(`^${pattern}$`).test(pathOnly);
  });
  return matches.sort((a, b) => (a.match(/\{/g)?.length ?? 0) - (b.match(/\{/g)?.length ?? 0))[0];
}

/** Checks one real answer against the contract and records it as exercised. */
function expectConforms(method: string, path: string, res: { status: number; headers: Headers; body: unknown }) {
  const template = templateFor(path);
  expect(template, `${path} is documented`).toBeDefined();
  const operation = openapi.paths[template!]![method.toLowerCase()];
  expect(operation, `${method} ${template} is documented`).toBeDefined();
  const response = operation!.responses[String(res.status)];
  expect(response, `${method} ${template} documents status ${res.status}`).toBeDefined();
  for (const [name, header] of Object.entries(response!.headers ?? {})) {
    const value = res.headers.get(name);
    if (header.required) expect(value, `header ${name}`).not.toBeNull();
    if (value !== null) expect(schemaErrors(header.schema, value), `header ${name}`).toEqual([]);
  }
  const schema = response!.content?.["application/json"]?.schema;
  if (schema) expect(schemaErrors(schema, res.body), `${method} ${path} ${res.status} body`).toEqual([]);
  exercised.add(`${method.toUpperCase()} ${template} ${res.status}`);
}

async function when(method: string, path: string, opts: CallOptions = {}) {
  const res = await call(method, path, opts);
  expectConforms(method, path, res);
  return res;
}

const noToken = { jwt: null };
const otherEmail = async () => ({ jwt: await token({ email: "otro@example.com" }) });
const notConfigured = { env: { POLICY_AUD: "" } };

async function givenANote(text = "nota de contrato") {
  const id = crypto.randomUUID();
  const res = await call("POST", "/api/notes", { body: { id, text } });
  return { id, note: res.body as { version: number } };
}

describe("API contract (docs/contracts/openapi.yaml)", () => {
  it("GET /api/me: 200, 401, 403 and 500 match the contract", async () => {
    // Given a valid session, no session, another email, or a Worker without Access configured
    // When /api/me is called
    // Then each answer is documented and matches its schema
    expect((await when("GET", "/api/me")).status).toBe(200);
    expect((await when("GET", "/api/me", noToken)).status).toBe(401);
    expect((await when("GET", "/api/me", await otherEmail())).status).toBe(403);
    expect((await when("GET", "/api/me", notConfigured)).status).toBe(500);
  });

  it("GET /api/notes: 200, 401, 403 and 500 match the contract", async () => {
    // Given at least one note
    await givenANote();
    // When the notes are listed with and without a valid session
    // Then each answer matches the contract
    expect((await when("GET", "/api/notes")).status).toBe(200);
    expect((await when("GET", "/api/notes", noToken)).status).toBe(401);
    expect((await when("GET", "/api/notes", await otherEmail())).status).toBe(403);
    expect((await when("GET", "/api/notes", notConfigured)).status).toBe(500);
  });

  it("POST /api/notes: 201, 200, 400, 409, 401, 403 and 500 match the contract", async () => {
    // Given a new id
    const id = crypto.randomUUID();
    // When it is created, created again, created with another text, or sent invalid
    // Then each answer matches the contract
    expect((await when("POST", "/api/notes", { body: { id, text: "hola" } })).status).toBe(201);
    expect((await when("POST", "/api/notes", { body: { id, text: "hola" } })).status).toBe(200);
    expect((await when("POST", "/api/notes", { body: { id, text: "otra" } })).status).toBe(409);
    expect((await when("POST", "/api/notes", { body: { text: "" } })).status).toBe(400);
    expect((await when("POST", "/api/notes", { body: { text: "x" }, ...noToken })).status).toBe(401);
    expect((await when("POST", "/api/notes", { body: { text: "x" }, ...(await otherEmail()) })).status).toBe(403);
    expect((await when("POST", "/api/notes", { body: { text: "x" }, ...notConfigured })).status).toBe(500);
  });

  it("PATCH /api/notes/{id}: 200, 400, 404, 409, 401, 403 and 500 match the contract", async () => {
    // Given an existing note at version 1
    const { id } = await givenANote();
    const path = `/api/notes/${id}`;
    // When it is updated with the current version, a stale version, no version, or an unknown id
    // Then each answer matches the contract
    expect((await when("PATCH", path, { body: { version: 1, text: "cambiada" } })).status).toBe(200);
    expect((await when("PATCH", path, { body: { version: 1, text: "vieja" } })).status).toBe(409);
    expect((await when("PATCH", path, { body: { text: "sin versión" } })).status).toBe(400);
    expect((await when("PATCH", `/api/notes/${crypto.randomUUID()}`, { body: { version: 1, text: "x" } })).status).toBe(404);
    expect((await when("PATCH", path, { body: { version: 2, text: "x" }, ...noToken })).status).toBe(401);
    expect((await when("PATCH", path, { body: { version: 2, text: "x" }, ...(await otherEmail()) })).status).toBe(403);
    expect((await when("PATCH", path, { body: { version: 2, text: "x" }, ...notConfigured })).status).toBe(500);
  });

  /** Calls an operation refused by Access in its three ways, whatever its input. */
  async function expectGated(method: string, path: string) {
    expect((await when(method, path, noToken)).status).toBe(401);
    expect((await when(method, path, await otherEmail())).status).toBe(403);
    expect((await when(method, path, notConfigured)).status).toBe(500);
  }

  it("news: every answer matches the contract", async () => {
    // Given a news card
    const id = await givenANewsCard();
    const path = `/api/news/${id}/status`;
    // When it is listed and marked, well and badly
    // Then each answer is documented and matches its schema
    expect((await when("GET", "/api/news")).status).toBe(200);
    expect((await when("GET", "/api/news?status=x")).status).toBe(400);
    expect((await when("PUT", path, { body: { status: "done" } })).status).toBe(200);
    expect((await when("PUT", path, { body: {} })).status).toBe(400);
    expect((await when("PUT", `/api/news/${videoId()}/status`, { body: { status: "done" } })).status).toBe(404);
    await expectGated("GET", "/api/news");
    await expectGated("PUT", path);
  });

  it("talks and kept sections: every answer matches the contract", async () => {
    // Given a talk with a kept section
    const id = await givenATalk();
    await keep(id, 100, true, true);
    const unknown = videoId();
    // When each operation is called, well and badly
    // Then each answer is documented and matches its schema
    expect((await when("GET", "/api/talks")).status).toBe(200);
    expect((await when("GET", "/api/talks?status=x")).status).toBe(400);
    expect((await when("GET", "/api/kept")).status).toBe(200);
    expect((await when("GET", `/api/talks/${id}`)).status).toBe(200);
    expect((await when("GET", `/api/talks/${unknown}`)).status).toBe(404);
    for (const path of ["/api/talks", "/api/kept", `/api/talks/${id}`]) await expectGated("GET", path);
    for (const [action, good] of [
      ["status", { status: "done" }],
      ["progress", { readUntil: 100 }],
      ["kept/0", { kept: true, watched: false }],
    ] as const) {
      expect((await when("PUT", `/api/talks/${id}/${action}`, { body: good })).status).toBe(200);
      expect((await when("PUT", `/api/talks/${id}/${action}`, { body: {} })).status).toBe(400);
      expect((await when("PUT", `/api/talks/${unknown}/${action}`, { body: good })).status).toBe(404);
      await expectGated("PUT", `/api/talks/${id}/${action}`);
    }
  });

  it("sync: every answer matches the contract", async () => {
    // Given an item that the app does not have
    const id = videoId();
    const path = `/api/sync/items/${id}`;
    // When it is sent, sent again, sent badly, and the list is read
    // Then each answer is documented and matches its schema
    expect((await when("PUT", path, { body: talk(id) })).status).toBe(201);
    expect((await when("PUT", path, { body: talk(id) })).status).toBe(200);
    expect((await when("PUT", path, { body: {} })).status).toBe(400);
    expect((await when("GET", "/api/sync/items")).status).toBe(200);
    await expectGated("PUT", path);
    await expectGated("GET", "/api/sync/items");
  });

  it("the Worker checks what it receives with the contract's SyncItem schema", () => {
    // Given the schema in the Worker's code and the one in the contract
    // When they are compared
    // Then they are the same (descriptions aside), and it accepts the invented items of the tests
    const withoutDescriptions = JSON.parse(
      JSON.stringify(openapi.components.schemas.SyncItem, (key, value) => (key === "description" ? undefined : value)),
    );
    expect(SYNC_ITEM_SCHEMA).toEqual(withoutDescriptions);
    expect(schemaErrors(SYNC_ITEM_SCHEMA, talk(videoId()))).toEqual([]);
    expect(schemaErrors(SYNC_ITEM_SCHEMA, news(videoId()))).toEqual([]);
  });

  it("an unknown /api route: 404 and 401 match the contract", async () => {
    // Given a route that does not exist
    // When it is called with and without a session
    // Then the answers match the contract
    expect((await when("GET", "/api/nope")).status).toBe(404);
    expect((await when("GET", "/api/nope", noToken)).status).toBe(401);
  });

  it("every documented answer is exercised by a scenario above", () => {
    // Given the contract's operations and statuses
    const documented: string[] = [];
    for (const [template, operations] of Object.entries(openapi.paths)) {
      for (const [method, operation] of Object.entries(operations)) {
        for (const status of Object.keys(operation.responses)) documented.push(`${method.toUpperCase()} ${template} ${status}`);
      }
    }
    // When compared with the answers seen in this file
    // Then none is missing: the contract documents nothing that is not tested
    expect(documented.filter((answer) => !exercised.has(answer))).toEqual([]);
  });
});
