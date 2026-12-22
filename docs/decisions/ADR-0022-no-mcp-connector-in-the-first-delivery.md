# ADR-0022: No MCP connector in the first delivery

- Status: Accepted (2026-12-22)
- Date: 2026-12-22

## Context
The `ping` template brings an MCP connector so Claude can read and write each system (ADR-0013, MCP connector
authenticated by Access Managed OAuth). The first delivery of this app is reading on the phone, and the engine sends
its results without it (ADR-0020, The engine sends its results with Access Managed OAuth). Nothing in the agreed specs
(`TALK`, `NEWS`, `SYNC`) needs Claude inside the app. Joaquin decided to leave it out (2026-12-22).

## Decision
- The connector is removed from this repo: the `/mcp` endpoint, its code, its tests, its spec (`MCP-*`) with its trace,
  and its dependency. The notes example of the template goes too, replaced by this app's API and tables.
- The numbers `MCP-*`, `NOTE-*` and `AUD-*` are not reused.
- The `mcp` actor stays among the allowed values of `audit_log`, which is a table of the template.
- `ping` and `libreta` keep their connectors.

## Consequences
- Less code and one less way in.
- ADR-0013 does not apply here while there is no connector. Adding one later needs its own spec and ADR, and can start
  from `ping`'s code.
