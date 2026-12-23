// The deploy configuration is this system's, not the template's (ADR-0002, ADR-0008, ADR-0022). Given-When-Then.

import { describe, expect, it } from "vitest";
import wranglerText from "../wrangler.jsonc?raw";

/** The configuration without its comment lines (it has no trailing commas). */
const config = JSON.parse(wranglerText.replace(/^\s*\/\/.*$/gm, ""));

describe("Deploy configuration (wrangler.jsonc)", () => {
  it("ADR-0002 the Worker, its address and its database are ingest-content's, never ping's", () => {
    // Given the configuration that a merge to main deploys
    // When its names are read
    // Then they are this system's, so a deploy cannot touch ping
    expect(config.name).toBe("ingest-content");
    expect(config.routes).toEqual([{ pattern: "ingest.joakososa.dev", custom_domain: true }]);
    expect(config.d1_databases.map((d: { database_name: string }) => d.database_name)).toEqual(["ingest-content"]);
    expect(config.d1_databases.map((d: { database_id: string }) => d.database_id)).toEqual([
      "90577298-e60a-41dd-9148-476fbe1d74e0",
    ]);
    expect(wranglerText).not.toContain("9a0fefef-30ef-4750-8af5-26747ee70772"); // ping's database
  });

  it("ADR-0008 workers.dev and preview URLs, which would bypass Access, are off", () => {
    // Given the same configuration
    // When its public addresses are read
    // Then only the custom domain is on
    expect(config.workers_dev).toBe(false);
    expect(config.preview_urls).toBe(false);
  });

  it("ADR-0022 only the API runs the Worker: there is no MCP endpoint", () => {
    // Given the same configuration
    // When the paths that run the Worker first are read
    // Then the API is the only one
    expect(config.assets.run_worker_first).toEqual(["/api/*"]);
  });
});
