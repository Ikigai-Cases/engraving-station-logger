# Engraving records from the machines (contract version 1)

The CNC and laser software each send one record per engraving to this app. This
page is the one description of that message; tests check the app against it.

## Sending a record

`POST https://engraving-station-logger.onrender.com/engraving/record`

- `Authorization: Bearer <token>`. The token is the `ENGRAVING_RECORD_TOKEN`
  setting in Render and the keyring on each machine. It never goes in a repo.
- One JSON record per call, under 64 KB, exactly as `completion_record`
  (bcnc-pillcase) or `load_record` (lightburnselect) builds it.

## Answers

| Answer | Meaning | What the machine does |
|---|---|---|
| 201 | Saved | Done |
| 200 | We already had this `event_id` | Done |
| 400 | The record is bad; `message` says why | Don't retry; keep it for a person to look at |
| 401 | Wrong or missing token | Don't retry until the token is fixed |
| 503 or a timeout | Can't save right now | Retry later with the same `event_id` (wait `Retry-After` seconds) |

## What is checked

| Field | Rule |
|---|---|
| `event` + `method` | `engraving_complete` + `CNC`, or `file_loaded` + `Laser`. Anything else is refused |
| `event_id` | A UUID, new for each engraving, the same on every retry |
| `completed_at` (CNC), `loaded_at` (Laser) | Required, with a time zone |
| `started_at` | Optional, with a time zone |
| `duration_seconds` | Optional number. Below 0 (the PC's clock was set back mid-run) is saved as unknown |
| `engraver`, `machine`, `order_number`, `engraving_text`, `case.sku`, `scan.value`, `scan.search_mode` | Text or empty |

Every other field is kept as sent in `raw`.

## What the words mean

- **Engraving complete**: the CNC ran the whole program without an error.
- **File loaded**: LightBurn accepted the file. It does **not** prove the laser
  engraved it, so it is never called an engraving, and it has no duration.

## Where records go

Table `engraving_record` in the warehouse contribution database. It is separate
from `event`, where the tablets' scans go, and does **not** change the
productivity numbers. Counting both would count the same work twice.

## Going live, and undoing it

1. Run `migrations/001_engraving_record.sql` on the contribution database.
2. Set `ENGRAVING_RECORD_TOKEN` in Render.
3. Merge. Check `/health`: `engraving_records.token_set` is `true`.

Without a token the address answers 503 and saves nothing. To stop it, remove
the token or revert the merge; the scan tablets are not affected.
