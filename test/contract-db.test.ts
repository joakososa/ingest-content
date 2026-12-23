// Contract test of the database against docs/contracts/database.odcs.yaml (ADR-0014): the file is valid ODCS, and
// the schema created by the migrations has exactly its tables, columns, types, required columns, primary keys,
// defaults, indexes and allowed values. Given-When-Then.

import { env } from "cloudflare:workers";
import { describe, expect, it } from "vitest";
import { parse } from "yaml";
import contractText from "../docs/contracts/database.odcs.yaml?raw";
import odcsSchema from "./schemas/odcs-json-schema-v3.2.0.json";
import { schemaErrors } from "./contract";

type Custom = { property: string; value: unknown }[];
type Column = {
  enum?: { value: string }[];
  name: string;
  physicalType: string;
  required?: boolean;
  primaryKey?: boolean;
  primaryKeyPosition?: number;
  customProperties?: Custom;
};
type Table = { name: string; physicalName: string; properties: Column[]; customProperties?: Custom };

const contract = parse(contractText) as { schema: Table[] };
const custom = (props: Custom | undefined, name: string) => props?.find((p) => p.property === name)?.value;

async function rows<T>(sql: string): Promise<T[]> {
  return (await env.DB.prepare(sql).all<T>()).results;
}

describe("Database contract (docs/contracts/database.odcs.yaml)", () => {
  it("the contract is valid ODCS v3.2.0", () => {
    // Given the contract file and the official ODCS JSON Schema
    // When the file is validated
    // Then it has no errors
    expect(schemaErrors(odcsSchema, parse(contractText), "2019-09")).toEqual([]);
  });

  it("the migrations create exactly the tables of the contract", async () => {
    // Given a database with every migration applied (test/setup.ts)
    // When its own tables are listed (not SQLite's, D1's or the migrations log)
    const tables = await rows<{ name: string }>(
      "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_cf_%' AND name <> 'd1_migrations'",
    );
    // Then they are the contract's tables
    expect(tables.map((t) => t.name).sort()).toEqual(contract.schema.map((t) => t.physicalName).sort());
  });

  for (const table of contract.schema) {
    it(`${table.physicalName}: columns, types, required, primary key and defaults match the contract`, async () => {
      // Given the table created by the migrations
      // When its columns are read
      const columns = await rows<{ name: string; type: string; notnull: number; dflt_value: string | null; pk: number }>(
        `PRAGMA table_info(${table.physicalName})`,
      );
      // Then each one is in the contract with the same type, nullability (a primary key counts as required), key
      // position and default, and no more
      expect(columns.map((c) => c.name)).toEqual(table.properties.map((p) => p.name));
      for (const property of table.properties) {
        const column = columns.find((c) => c.name === property.name)!;
        // SQLite allows NULL in a non-INTEGER primary key; the contract counts every primary key as required.
        const actual = {
          column: property.name,
          type: column.type,
          required: column.notnull === 1 || column.pk > 0,
          pk: column.pk,
          default: column.dflt_value,
        };
        expect(actual).toEqual({
          column: property.name,
          type: property.physicalType,
          required: property.required ?? false,
          pk: property.primaryKey ? (property.primaryKeyPosition ?? 1) : 0,
          default: (custom(property.customProperties, "default") as string | undefined) ?? null,
        });
      }
    });

    it(`${table.physicalName}: indexes match the contract`, async () => {
      // Given the table created by the migrations
      // When its explicitly created indexes and their columns are read
      const indexes = await rows<{ name: string; origin: string }>(`PRAGMA index_list(${table.physicalName})`);
      const actual = [];
      for (const index of indexes.filter((i) => i.origin === "c")) {
        const cols = await rows<{ seqno: number; name: string }>(`PRAGMA index_info(${index.name})`);
        actual.push({ name: index.name, columns: cols.sort((a, b) => a.seqno - b.seqno).map((c) => c.name) });
      }
      // Then they are the contract's indexes
      const expected = (custom(table.customProperties, "indexes") as { name: string; columns: string[] }[] | undefined) ?? [];
      expect(actual.sort((a, b) => a.name.localeCompare(b.name))).toEqual(expected.sort((a, b) => a.name.localeCompare(b.name)));
    });
  }

  it("audit_log.actor accepts only the contract's values", async () => {
    // Given the allowed actors of the contract
    const actor = contract.schema.find((t) => t.physicalName === "audit_log")!.properties.find((p) => p.name === "actor")!;
    const insert = (value: string) =>
      env.DB.prepare(
        "INSERT INTO audit_log (changed_at, actor, operation, entity, entity_id) VALUES ('2026-01-01T00:00:00Z', ?, 'create', 'items', 'x')",
      )
        .bind(value)
        .run();
    // When a row is written with each allowed actor and with another one
    // Then the allowed ones are stored and the other one is refused
    for (const { value } of actor.enum!) await expect(insert(value)).resolves.toBeTruthy();
    await expect(insert("otro")).rejects.toThrow();
  });

  for (const [table, column, insert] of [
    ["items", "kind", "INSERT INTO items VALUES ('ctr-' || ?1, ?1, 'u', 't', 'c', 'd', 1, 'a', '{}', 'w', 'c', 'u')"],
    ["reading", "status", "INSERT INTO reading VALUES ('ctr-' || ?1, ?1, 0, 'u')"],
    ["captures", "status", "INSERT INTO captures VALUES ('ctr-' || ?1, NULL, 's', ?1, CASE WHEN ?1 = 'failed' THEN 'r' END, 'u')"],
  ] as const) {
    it(`${table}.${column} accepts only the contract's values`, async () => {
      // Given the allowed values of the contract
      const property = contract.schema.find((t) => t.physicalName === table)!.properties.find((p) => p.name === column)!;
      const parent = "INSERT OR IGNORE INTO items VALUES ('ctr-' || ?1, 'news', 'u', 't', 'c', 'd', 1, 'a', '{}', 'w', 'c', 'u')";
      const write = async (value: string) => {
        if (table === "reading") await env.DB.prepare(parent).bind(value).run();
        return env.DB.prepare(insert).bind(value).run();
      };
      // When a row is written with each allowed value and with another one
      // Then the allowed ones are stored and the other one is refused
      for (const { value } of property.enum!) await expect(write(value)).resolves.toBeTruthy();
      await expect(write("otro")).rejects.toThrow();
      await env.DB.batch(["reading WHERE item_id", "items WHERE id", "captures WHERE id"].map((t) => env.DB.prepare(`DELETE FROM ${t} LIKE 'ctr-%'`)));
    });
  }

  it("captures.reason is there only in a failed video", async () => {
    // Given the rule of the contract
    const insert = (status: string, reason: string | null) =>
      env.DB.prepare("INSERT INTO captures VALUES ('ctr-reason', NULL, 's', ?, ?, 'u')").bind(status, reason).run();
    // When a row breaks it
    // Then it is refused
    await expect(insert("failed", null)).rejects.toThrow();
    await expect(insert("waiting", "x")).rejects.toThrow();
  });
});
