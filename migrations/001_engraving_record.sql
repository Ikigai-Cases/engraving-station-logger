-- One row per record sent by the engraving machines' own software.
-- Kept apart from `event` (the tablet scans) on purpose: counting both would
-- count the same work twice. Nothing here feeds the productivity numbers yet.
-- Contract: docs/ENGRAVING-RECORDS.md. Undo: DROP TABLE engraving_record;
CREATE TABLE IF NOT EXISTS engraving_record (
    event_id         uuid PRIMARY KEY,
    event            text NOT NULL CHECK (event IN ('engraving_complete', 'file_loaded')),
    method           text NOT NULL CHECK (method IN ('CNC', 'Laser')),
    happened_at      timestamptz NOT NULL,   -- completed_at (CNC) or loaded_at (Laser)
    started_at       timestamptz,            -- CNC only
    duration_seconds numeric,                -- CNC only
    engraver         text,
    machine          text,
    order_number     text,
    sku              text,
    scan_value       text,
    search_mode      text,
    engraving_text   text,
    raw              jsonb NOT NULL,         -- the record exactly as sent
    received_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS engraving_record_happened_at ON engraving_record (happened_at);
CREATE INDEX IF NOT EXISTS engraving_record_order_number ON engraving_record (order_number);
