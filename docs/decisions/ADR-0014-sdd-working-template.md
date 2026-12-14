# ADR-0014: Working method from the SDD template: `AGENTS.md`, functional specs, contracts

- Status: Accepted (2026-12-13)
- Date: 2026-12-11
- Amends: ADR-0001 (Record decisions as ADRs)

## Context
Joaquin develops his other projects with an `AGENTS.md` template built around spec-driven development (SDD):
`docs/` is the source of truth, specs hold numbered requirements, contracts are machine-checkable, and the plan
lives in its own file. `ping` grew its own variant in `CLAUDE.md` (plan and ADR index inside it, API and schema as
Markdown, specs mixing behavior with implementation details such as headers, D1 batches or the service worker).
Starting `ingest-content`, Joaquin asked to bring `ping` (the template every system is created from) in line with
his template, with two changes of his own (2026-12-11):
- the specs folder stays `docs/specs/`;
- **specs say only what the system does (functional requirements); how it is built goes in ADRs**, so the two do
  not mix in the next systems.

## Decision
- **One instructions file:** `AGENTS.md`, from Joaquin's template, filled in for the repo. `CLAUDE.md` only imports
  it (`@AGENTS.md`). How to install, run and test goes in `README.md`.
- **Docs layout** (each file created when first needed):
  - `docs/specs/`: functional requirements only, numbered `<PREFIX>-NN`, one prefix per file, numbers never
    reused. No implementation details: those are in ADRs and contracts, which the spec may link.
  - `docs/architecture.md`: how the system is built (components, stack, where each thing runs), linking the ADRs.
  - `docs/contracts/`: interface contracts the code must comply with, each checked by contract tests: the HTTP API
    as **OpenAPI**, the database as **ODCS** (Open Data Contract Standard; schema plus its rules as descriptions,
    no SLAs). A contract test applies the migrations and compares the real schema with the ODCS file.
  - `docs/PLAN.md`: build order and status.
  - `docs/tests/`: the spec → test trace, one file per spec file; manual checks are recorded there with steps,
    expected result and why they are not automated.
  - `docs/decisions/ADR-NNNN-<title>.md`, with the index in `docs/decisions/README.md` (was `CLAUDE.md`). The 13
    existing ADRs are renamed to this pattern; their content does not change.
- **Ownership:** specs, architecture, contracts and ADRs are agreed in the chat before their files are written;
  Claude owns tests, code, `docs/tests/` and `docs/PLAN.md`.
- **New tests** are written as Given-When-Then. Existing tests are not rewritten for this.
- **PR description:** the template's, with "Tests / verificación" and an optional "Evidencia" section.
- What `ping` already had and the template does not say stays in `AGENTS.md`'s repo-specific section: green CI
  before opening a PR, stacked PRs, citing an ADR with its title the first time, repo visibility, and the Cloudflare
  rules (no delete, no free-form SQL, `workers_dev` and `preview_urls` off).

## Consequences
- Done in three PRs: (1) `AGENTS.md`, plan, architecture, ADR renames and index; (2) contracts: OpenAPI and ODCS
  with their contract tests, replacing `docs/api.md` and `docs/db-schema.md`; (3) the specs rewritten as functional
  requirements, with the implementation details they hold moved to ADRs or contracts. Systems created before this
  (`libreta`) are not migrated unless Joaquin asks.
- ADR-0001's text still describes the old file names and the index in `CLAUDE.md`; its "Amended by" line points
  here (accepted ADRs are immutable).
- Joaquin updates his own template (`docs/spec/` → `docs/specs/`, functional-only specs) so the next projects start
  the same way.
