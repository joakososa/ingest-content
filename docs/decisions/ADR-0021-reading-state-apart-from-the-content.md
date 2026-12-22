# ADR-0021: Reading state apart from the content, matched by the second of the video

- Status: Accepted (2026-12-22)
- Date: 2026-12-22

## Context
Joaquin reads a talk in several sittings and on more than one device (`TALK-03`, he continues at the first section he
has not read), and keeps sections to watch later (`TALK-04`). When a talk is processed again its sheet is replaced and
may be split in other sections, but what he read and kept must survive (`TALK-08`, progress is matched by the second of
the video). Storing "section 3 is read" would break there.

## Decision
- **Two owners, separate tables.** `items` holds the content and only the engine writes it. `reading` (one row per
  item) and `kept_sections` hold what Joaquin did and only the app writes them, except when an item is created
  (ADR-0020, The engine sends its results with Access Managed OAuth). Sending an item again never touches his state.
- **Progress is one number, `read_until`:** the second of the video up to which he has read. Sections are read in
  order, so that is enough. **Siguiente** sets it to the end of the section, which is where the next one starts (or the
  video's duration, for the last one). A section is read when it ends at or before `read_until`; the talk opens at the
  first one that does not. With a different split, a section read only in part is shown again.
- `read_until` **only goes up:** a lower value changes nothing. **Anterior** only moves the screen.
- **One status per item:** `open`, `done` (a news card marked as seen, a finished talk) or `discarded` (talks only).
  Recovering it is going back to `open`, with its progress intact.
- **A kept section is stored by its second**, with a copy of its title. It stays in **Para ver** even if a later sheet
  has no section starting there. While reading, a section shows as kept if a kept second falls inside it. Undoing it
  sets `removed_at`; the row stays (ADR-0006, Soft delete and audit log).
- **These writes do not carry `version`**, unlike ADR-0005 (Optimistic concurrency with an integer `version`). Each one
  says the final value ("finished", "read up to 640", "kept"), so repeating it is harmless, there is no text to lose
  and the last one wins. A 409 would only interrupt the reading. A write that changes nothing leaves no audit row.

## Consequences
- Processing again, retrying and using two devices need no special code: they follow from the data.
- Changes made on two devices at almost the same time are not detected; the last mark stays, and both are in the audit
  log.
- If reading out of order is ever wanted, one number is not enough and this has to change.
