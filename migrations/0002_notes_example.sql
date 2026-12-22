-- The template's notes example. Nothing is deployed yet: this file is deleted, with the rest of the example, when the
-- PWA stops using it (row 6e of docs/PLAN.md).

CREATE TABLE notes (
  id          TEXT PRIMARY KEY,                -- client-generated UUID (makes creation idempotent)
  text        TEXT NOT NULL,
  created_at  TEXT NOT NULL,                   -- ISO 8601, UTC
  updated_at  TEXT NOT NULL,                   -- ISO 8601, UTC
  version     INTEGER NOT NULL DEFAULT 1,      -- optimistic concurrency: writes must send the version they read
  deleted_at  TEXT                             -- soft delete; NULL = visible
);

CREATE INDEX notes_visible ON notes (deleted_at, created_at);
