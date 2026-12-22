-- ingest-content: the cards and sheets Joaquin reads and what he did with them.
-- Contract: docs/contracts/database.odcs.yaml (what each column holds).

-- Content. Written only by the engine's sending script (ADR-0020).
CREATE TABLE items (
  id                TEXT PRIMARY KEY,          -- YouTube video id
  kind              TEXT NOT NULL CHECK (kind IN ('news', 'talk')),
  url               TEXT NOT NULL,
  title             TEXT NOT NULL,
  channel           TEXT NOT NULL,
  published_on      TEXT NOT NULL,             -- YYYY-MM-DD
  duration          INTEGER NOT NULL,          -- whole seconds
  added_at          TEXT NOT NULL,             -- ISO 8601, UTC (as every *_at)
  result_json       TEXT NOT NULL,
  result_written_at TEXT NOT NULL,
  created_at        TEXT NOT NULL,
  updated_at        TEXT NOT NULL
);

-- Reading state, apart from the content so that sending an item again never touches it (ADR-0021).
CREATE TABLE reading (
  item_id    TEXT PRIMARY KEY REFERENCES items (id),
  status     TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'discarded')),
  read_until INTEGER NOT NULL DEFAULT 0,       -- second of the video up to which he has read
  updated_at TEXT NOT NULL
);

CREATE INDEX reading_status ON reading (status);

CREATE TABLE kept_sections (
  item_id    TEXT NOT NULL REFERENCES items (id),
  t          INTEGER NOT NULL,                 -- second where the section started when it was kept
  title      TEXT NOT NULL,
  kept_at    TEXT NOT NULL,
  watched_at TEXT,
  removed_at TEXT,                             -- the mark was undone; NULL = kept
  PRIMARY KEY (item_id, t)
);

-- Audit log: one row per successful write, from any actor. Part of the template.
CREATE TABLE audit_log (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  changed_at  TEXT NOT NULL,
  actor       TEXT NOT NULL CHECK (actor IN ('pwa', 'mcp', 'script')),
  operation   TEXT NOT NULL,
  entity      TEXT NOT NULL,
  entity_id   TEXT NOT NULL,
  before_json TEXT,                            -- whole row as JSON before the change (NULL on create)
  after_json  TEXT                             -- whole row as JSON after the change
);

CREATE INDEX audit_log_entity ON audit_log (entity, entity_id);
