# Spec: Access gate (`ACC`)

- Status: Proposed
- Rewritten as functional requirements on 2026-12-14 (ADR-0019, Implementation details out of the specs); the
  behavior did not change
- Decisions: ADR-0004 (Cloudflare Access as the gate, JWT re-checked in the Worker)
- Contract: statuses and bodies of each answer in `docs/contracts/openapi.yaml`
- Tests: `test/access.test.ts`, recorded in `docs/tests/access.md`

Only Joaquin can use the system's API. A **valid session** is a login through the team's Cloudflare Access for this
system's Access application, not expired, for the one allowed person.

| Id | Requirement |
| --- | --- |
| ACC-01 | A request without an Access session is refused as not authenticated. |
| ACC-02 | A session that was not issued by the team's Access (e.g. a forged one) is refused as not authenticated. |
| ACC-03 | A session issued for another Access application of the team is refused as not authenticated. |
| ACC-04 | A session issued by another Access team is refused as not authenticated. |
| ACC-05 | An expired session is refused as not authenticated. |
| ACC-06 | A valid session of anyone other than the allowed person is refused as forbidden. |
| ACC-07 | The allowed person is recognized whatever the letter case of the email and any spaces around it. |
| ACC-08 | **Fail closed:** if the system does not know who is allowed, or which Access team and application to trust (missing, empty or still a placeholder), every request is refused with a server error, whatever the session. |
| ACC-09 | No answer of the API, errors included, may be kept by the browser, the app or any cache in between, so private data does not survive the session (e.g. the back button after logging out, or a shared device). |
| ACC-10 | With a valid session, the API tells who is logged in: the allowed email, in lower case. |
| ACC-11 | With a valid session, an API route that does not exist answers "not found". |
| ACC-12 | Refusals and errors carry a short message and never reveal the contents of the session. |
