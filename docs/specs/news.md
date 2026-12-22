# Spec: News in the cloud app (`NEWS`)

- Status: Agreed with Joaquin (2026-12-21); first delivery of the cloud app
- Decisions: ADR-0015 (Local MVP before the cloud app). How it is built goes in later ADRs and contracts
- Tests: recorded in `docs/tests/news.md` (with the code)

| Id | Requirement |
| --- | --- |
| NEWS-01 | The **Noticias** tab works as in the local viewer: it lists the news cards not marked as seen, the last added first (VIEW-01), each with the contents of VIEW-02, and **Marcar como visto** and **Ver vistos** work as in VIEW-05. The seen state is the same on every device. |
