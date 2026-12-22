// Helpers for the contract tests (ADR-0014): load a contract file and validate values against its JSON Schemas.

import { Validator, type Schema } from "@cfworker/json-schema";

/** Inlines every local `$ref` ("#/a/b") of an OpenAPI document, so a schema can be validated on its own. */
export function deref(doc: unknown, node: unknown = doc, seen: string[] = []): unknown {
  if (Array.isArray(node)) return node.map((item) => deref(doc, item, seen));
  if (node === null || typeof node !== "object") return node;
  const obj = node as Record<string, unknown>;
  if (typeof obj.$ref === "string" && obj.$ref.startsWith("#/")) {
    if (seen.includes(obj.$ref)) throw new Error(`Recursive $ref ${obj.$ref}`);
    let target: unknown = doc;
    for (const key of obj.$ref.slice(2).split("/")) target = (target as Record<string, unknown>)[key];
    if (target === undefined) throw new Error(`Unresolved $ref ${obj.$ref}`);
    return deref(doc, target, [...seen, obj.$ref]);
  }
  return Object.fromEntries(Object.entries(obj).map(([key, value]) => [key, deref(doc, value, seen)]));
}

/** Validation errors of `value` against `schema` (empty when it is valid). */
export function schemaErrors(schema: unknown, value: unknown, draft: "2019-09" | "2020-12" = "2020-12"): string[] {
  const result = new Validator(schema as Schema, draft, false).validate(value);
  return result.valid ? [] : result.errors.map((e) => `${e.instanceLocation}: ${e.error}`);
}
