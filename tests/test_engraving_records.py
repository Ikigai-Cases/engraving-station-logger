"""The engraving record contract, walked through the real routes and a real Postgres.

    TEST_DATABASE_URL=postgresql://... python -m pytest tests

The database tests need a throwaway database; never point this at a live one.
The fixtures were built by the machines' own record builders, with made-up values.
"""
import json, os, pathlib, sys, threading, uuid
from datetime import datetime

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["SINK"] = "csv"
os.environ["CSV_PATH"] = "/tmp/engraving-record-tests.csv"
TEST_DB = os.environ.get("TEST_DATABASE_URL", "")
os.environ["DATABASE_URL"] = TEST_DB

import app as station_app          # noqa: E402
import engraving_records as er     # noqa: E402
import db                          # noqa: E402

TOKEN = "test-token"
URL = "/engraving/record"
FIXTURES = ("cnc", "cnc_by_hand", "laser")


def fixture(name):
    return json.loads((ROOT / "tests/fixtures" / (name + ".json")).read_text())


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv(er.TOKEN_SETTING, TOKEN)
    monkeypatch.setattr(er, "_blocked_until", 0.0)
    station_app.app.config.pop("ENGRAVING_RECORD_SAVE", None)
    yield station_app.app.test_client()
    station_app.app.config.pop("ENGRAVING_RECORD_SAVE", None)


@pytest.fixture
def table():
    if not TEST_DB:
        pytest.fail("TEST_DATABASE_URL is not set, so saving was not tested")
    with db.connect() as c:
        c.execute("DROP TABLE IF EXISTS engraving_record")
        for _ in range(2):         # running the migration twice is harmless
            c.execute((ROOT / "migrations/001_engraving_record.sql").read_text())


def send(client, record, token=TOKEN):
    body = record if isinstance(record, (bytes, str)) else json.dumps(record)
    return client.post(URL, data=body, headers={"Authorization": "Bearer " + token})


def rows():
    with db.connect() as c:
        return c.execute("SELECT * FROM engraving_record").fetchall()


@pytest.mark.parametrize("name", FIXTURES)
def test_real_records_are_saved_whole_then_recognised(client, table, name):
    record = fixture(name)
    assert send(client, record).status_code == 201
    assert send(client, record).status_code == 200
    [row] = rows()
    assert row["raw"] == record
    assert str(row["event_id"]) == record["event_id"]
    assert row["engraver"] == record["engraver"]
    assert row["order_number"] == record["order_number"]
    assert row["sku"] == record["case"]["sku"]
    assert row["scan_value"] == record["scan"]["value"]
    assert row["happened_at"] == datetime.fromisoformat(record.get("completed_at") or record["loaded_at"])


def test_same_record_sent_at_once_is_saved_once(client, table):
    record, codes = fixture("cnc"), []
    def go():
        codes.append(send(station_app.app.test_client(), record).status_code)
    threads = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert sorted(codes) == [200] * 7 + [201]
    assert len(rows()) == 1


def test_wrong_or_missing_token_is_refused(client):
    assert send(client, fixture("cnc"), "wrong").status_code == 401
    assert send(client, fixture("cnc"), "wröng").status_code == 401
    assert client.post(URL, json=fixture("cnc")).status_code == 401


def test_without_a_token_setting_nothing_is_accepted(client, monkeypatch):
    monkeypatch.delenv(er.TOKEN_SETTING)
    assert send(client, fixture("cnc"), "").status_code == 503


BAD = {
    "unknown event": {"event": "something_else"},
    "event is a list": {"event": []},
    "method doesn't match event": {"method": "Laser"},
    "no event_id": {"event_id": None},
    "event_id not a UUID": {"event_id": "12"},
    "no completed_at": {"completed_at": None},
    "time without a zone": {"completed_at": "2026-12-29T17:00:00"},
    "nonsense time": {"started_at": "yesterday"},
    "absurd duration": {"duration_seconds": 10 ** 4000},
    "infinite duration": {"duration_seconds": 1e999},
    "duration as text": {"duration_seconds": "5"},
    "engraver is a number": {"engraver": 5},
    "case is text": {"case": "Weekly"},
    "NUL character": {"engraving_text": "a\x00b"},
    "broken character": {"engraving_text": "\ud800"},
}


@pytest.mark.parametrize("change", BAD.values(), ids=BAD.keys())
def test_bad_records_get_400(client, change):
    answer = send(client, dict(fixture("cnc"), **change))
    assert answer.status_code == 400 and answer.json["message"]


@pytest.mark.parametrize("body", [b"", b"not json", b"[]", b"\xff", b'{"duration_seconds": NaN}', b'{"extra": 1e400}',
                                  b"[" * 60000, b'"' + b"a" * er.MAX_BYTES + b'"'])
def test_bad_bodies_get_400(client, body):
    assert send(client, body).status_code == 400


def test_a_literal_backslash_u0000_is_not_a_nul(client, table):
    record = dict(fixture("cnc"), engraving_text="\\u0000")
    assert send(client, record).status_code == 201


def test_clock_set_back_mid_run_is_still_saved(client, table):
    assert send(client, dict(fixture("cnc"), duration_seconds=-1.0)).status_code == 201
    [row] = rows()
    assert row["duration_seconds"] is None and row["raw"]["duration_seconds"] == -1.0


def test_a_record_postgres_cannot_store_does_not_hold_up_the_next(client, table):
    huge = "".join(uuid.uuid4().hex for _ in range(400))
    assert send(client, dict(fixture("cnc"), order_number=huge)).status_code == 400
    assert send(client, fixture("laser")).status_code == 201


def test_a_silent_connection_is_dropped_quickly(client, table):
    with db.connect(timeout=er.DB_SECONDS) as c:
        assert c.info.get_parameters()["tcp_user_timeout"] == str(er.DB_SECONDS * 1000)


def test_database_trouble_says_retry_and_does_not_hold_up_the_tablets(client):
    tries = []
    def broken(values):
        tries.append(1)
        raise OSError("secret-host refused")
    station_app.app.config["ENGRAVING_RECORD_SAVE"] = broken
    first = send(client, fixture("cnc"))
    assert first.status_code == 503 and first.headers["Retry-After"]
    assert send(client, fixture("cnc")).status_code == 503
    assert len(tries) == 1                      # the second answer didn't wait on the database
    health = client.get("/health")
    assert health.status_code == 200
    assert "secret-host" not in health.text and TOKEN not in health.text
    assert health.json["engraving_records"]["token_set"] is True


def test_missing_table_says_retry(client):
    if not TEST_DB:
        pytest.fail("TEST_DATABASE_URL is not set")
    with db.connect() as c:
        c.execute("DROP TABLE IF EXISTS engraving_record")
    assert send(client, fixture("cnc")).status_code == 503


def test_tablet_journey_still_works(client):
    station = station_app.STATIONS[0]
    assert client.get("/scan?station=" + station).status_code == 200
    assert client.post("/login", json={"station": station, "engraver": "Test"}).json["status"] == "ok"
    tote = uuid.uuid4().hex
    assert client.post("/log", json={"station": station, "tote": tote}).json["status"] == "ok"
    assert client.post("/log", json={"station": station, "tote": tote}).json["status"] == "duplicate"
    assert client.post("/logout", json={"station": station}).json["status"] == "ok"


def test_the_contract_page_names_what_the_code_uses():
    page = (ROOT / "docs/ENGRAVING-RECORDS.md").read_text()
    for word in (URL, er.TOKEN_SETTING, *er.EVENTS, "%d KB" % (er.MAX_BYTES // 1024),
                 *(when for _, when in er.EVENTS.values()), "201", "200", "400", "401", "503"):
        assert word in page
