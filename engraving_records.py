"""Records sent by the engraving machines' own software (CNC and laser).

POST /engraving/record takes one record and saves it in `engraving_record`.
The contract is docs/ENGRAVING-RECORDS.md; the table is migrations/001.

This app runs ONE worker, shared with the scan tablets, so a slow database must
never hold it. Connects and statements are capped, and after a failure we answer
503 straight away for RETRY_AFTER seconds instead of trying again; the machines
keep the record and resend it.
"""
import hmac, json, os, threading, time, uuid
from datetime import datetime

import psycopg
from flask import Blueprint, current_app, jsonify, request

TOKEN_SETTING = "ENGRAVING_RECORD_TOKEN"
MAX_BYTES = 64 * 1024
DB_SECONDS = 3
RETRY_AFTER = 30
MAX_DURATION = 10 ** 9     # seconds; anything above this is nonsense, not a long run

# event -> (method that sends it, the field that says when it happened)
EVENTS = {"engraving_complete": ("CNC", "completed_at"),
          "file_loaded": ("Laser", "loaded_at")}

COLUMNS = ("event_id", "event", "method", "happened_at", "started_at",
           "duration_seconds", "engraver", "machine", "order_number", "sku",
           "scan_value", "search_mode", "engraving_text", "raw")
INSERT = ("INSERT INTO engraving_record (%s) VALUES (%s) ON CONFLICT (event_id) DO NOTHING"
          % (", ".join(COLUMNS), ", ".join("%%(%s)s" % c for c in COLUMNS)))

bp = Blueprint("engraving_records", __name__)
_lock = threading.Lock()
_stats = {"saved": 0, "already_had": 0, "refused": 0, "failed": 0,
          "last_saved": None, "last_error": None}
_blocked_until = 0.0


class BadRecord(ValueError):
    """The record can never be saved as sent; the message says why."""


def _no_constant(value):
    raise BadRecord("%s is not a valid number" % value)


def _text(source, name, where=""):
    value = source.get(name)
    if value is not None and not isinstance(value, str):
        raise BadRecord("%s%s must be text" % (where, name))
    return (value or "").strip() or None


def _group(record, name):
    value = record.get(name)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise BadRecord("%s must be an object" % name)
    return value


def _time(record, name, required):
    value = _text(record, name)
    if value is None:
        if required:
            raise BadRecord("%s is missing" % name)
        return None
    try:
        when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise BadRecord("%s is not a date and time" % name)
    if when.utcoffset() is None:
        raise BadRecord("%s has no time zone" % name)
    return when


def parse(body):
    """Bytes of one JSON record -> the values to save. Raises BadRecord."""
    try:
        record = json.loads(body.decode("utf-8"), parse_constant=_no_constant)
    except BadRecord:
        raise
    except (ValueError, RecursionError):
        raise BadRecord("the body is not valid JSON")
    if not isinstance(record, dict):
        raise BadRecord("send one record per call, as a JSON object")
    try:
        raw = json.dumps(record, ensure_ascii=False, allow_nan=False)
    except ValueError:
        raise BadRecord("a number is too large")
    if "\\u0000" in raw.replace("\\\\", ""):   # a typed backslash is not a NUL
        raise BadRecord("text contains an empty (NUL) character")
    try:
        raw.encode("utf-8")
    except UnicodeEncodeError:
        raise BadRecord("text contains a broken character")

    event = record.get("event")
    if not isinstance(event, str) or event not in EVENTS:
        raise BadRecord("event must be one of: " + ", ".join(EVENTS))
    method, when = EVENTS[event]
    if record.get("method") != method:
        raise BadRecord("method must be %s for %s" % (method, event))
    try:
        event_id = str(uuid.UUID(_text(record, "event_id") or ""))
    except ValueError:
        raise BadRecord("event_id must be a UUID")
    duration = record.get("duration_seconds")
    if duration is not None:
        if isinstance(duration, bool) or not isinstance(duration, (int, float)):
            raise BadRecord("duration_seconds must be a number")
        if abs(duration) > MAX_DURATION:
            raise BadRecord("duration_seconds is too large")
        if duration < 0:        # the PC's clock was set back mid-run: a real engraving,
            duration = None     # but how long it took is unknown (raw keeps the number)
    case, scan = _group(record, "case"), _group(record, "scan")
    return {
        "event_id": event_id, "event": event, "method": method,
        "happened_at": _time(record, when, required=True),
        "started_at": _time(record, "started_at", required=False),
        "duration_seconds": duration,
        "engraver": _text(record, "engraver"),
        "machine": _text(record, "machine"),
        "order_number": _text(record, "order_number"),
        "sku": _text(case, "sku", "case."),
        "scan_value": _text(scan, "value", "scan."),
        "search_mode": _text(scan, "search_mode", "scan."),
        "engraving_text": _text(record, "engraving_text"),
        "raw": raw,
    }


def save(values):
    """Save one record. True if it is new, False if we already had it."""
    from db import connect
    with connect(timeout=DB_SECONDS) as c, c.cursor() as cur:
        cur.execute("SET LOCAL statement_timeout = %d" % (DB_SECONDS * 1000))
        cur.execute(INSERT, values)
        return cur.rowcount == 1


def _token():
    return os.environ.get(TOKEN_SETTING, "").strip()


def stats():
    """For /health. Says whether a token is set, never what it is."""
    with _lock:
        return dict(_stats, token_set=bool(_token()))


def _count(name, **changes):
    with _lock:
        _stats[name] += 1
        _stats.update(changes)


def _try_later(message):
    return jsonify(status="try_later", message=message), 503, {"Retry-After": str(RETRY_AFTER)}


@bp.post("/engraving/record")
def receive():
    global _blocked_until
    token = _token()
    if not token:
        return _try_later("the receiving side is not switched on yet")
    scheme, _, sent = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(
            sent.strip().encode("utf-8"), token.encode("utf-8")):
        return jsonify(status="error", message="wrong or missing token"), 401
    try:
        if request.content_length is None or request.content_length > MAX_BYTES:
            raise BadRecord("the record must be under %d KB, sent with a Content-Length"
                            % (MAX_BYTES // 1024))
        values = parse(request.get_data())
    except BadRecord as e:
        _count("refused")
        print("[engraving-record] refused:", e, flush=True)
        return jsonify(status="error", message=str(e)), 400

    if time.monotonic() < _blocked_until:
        return _try_later("the database is not answering")
    try:
        new = current_app.config.get("ENGRAVING_RECORD_SAVE", save)(values)
    except (psycopg.DataError, psycopg.errors.ProgramLimitExceeded) as e:
        # Postgres can never store this one, so resending it is pointless.
        _count("refused")
        print("[engraving-record] refused by the database:", values["event_id"], repr(e), flush=True)
        return jsonify(status="error", message="a value is too long or can't be stored"), 400
    except Exception as e:
        _blocked_until = time.monotonic() + RETRY_AFTER
        # /health is public: name the kind of error there, details only in the log.
        _count("failed", last_error=type(e).__name__)
        print("[engraving-record] not saved:", values["event_id"], repr(e), flush=True)
        return _try_later("the record could not be saved")
    if new:
        _count("saved", last_error=None,
               last_saved=datetime.now().astimezone().isoformat(timespec="seconds"))
        return jsonify(status="saved", event_id=values["event_id"]), 201
    _count("already_had", last_error=None)
    return jsonify(status="already_had", event_id=values["event_id"]), 200
