-- Videos shared from the phone, for the engine to process (ADR-0023).
-- Contract: docs/contracts/database.odcs.yaml (what each column holds).
CREATE TABLE captures (
  id         TEXT PRIMARY KEY,                 -- YouTube video id; ready = it has a row in `items`
  title      TEXT,                             -- the one YouTube sent, if any
  shared_at  TEXT NOT NULL,
  status     TEXT NOT NULL CHECK (status IN ('waiting', 'failed', 'removed')),
  reason     TEXT,                             -- why it failed
  updated_at TEXT NOT NULL,
  CHECK ((status = 'failed') = (reason IS NOT NULL))
);

CREATE INDEX captures_status ON captures (status);
