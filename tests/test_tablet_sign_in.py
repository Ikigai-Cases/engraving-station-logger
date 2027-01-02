"""The tablet sign-in does nothing until it is turned on, and the open status page names nobody."""
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SINK", "csv")
os.environ.setdefault("CSV_PATH", "/tmp/tablet-tests.csv")
import app as A  # noqa: E402
import work_sign_in  # noqa: E402

HTML = {"Accept": "text/html"}


def test_off_nothing_changes(monkeypatch):
    monkeypatch.delenv("REQUIRE_TABLET_SIGN_IN", raising=False)
    c = A.app.test_client()
    assert c.get("/", headers=HTML).status_code == 200 and b"Sign this tablet in" not in c.get("/", headers=HTML).data
    assert c.get("/state?station=Engraving 1").status_code == 200


def test_on_the_stations_are_locked_and_the_machines_are_not(monkeypatch):
    monkeypatch.setenv("REQUIRE_TABLET_SIGN_IN", "1")
    c = A.app.test_client()
    assert b"Sign this tablet in" in c.get("/fulfillment", headers=HTML).data
    for path in ("/login", "/log", "/logout", "/fulfill/login", "/fulfill/log", "/fulfill/undo"):
        assert c.post(path, json={}).status_code == 401, path
    assert c.get("/state").status_code == 401 and c.get("/health").status_code == 200
    assert b"needs signing in" not in c.post("/engraving/record", json={}).data          # its own token decides
    assert c.get("/auth/start").headers["Location"].startswith(work_sign_in.HUB + "?app=stations&")


def test_the_status_page_names_nobody():
    with A._lock:
        A._current["Engraving 1"] = A.ENGRAVERS[0]
    try:
        said = A.app.test_client().get("/health").text
    finally:
        A._current.clear()
    assert not any(n in said for n in A.ENGRAVERS + A.FULFILLERS) and '"stations_in_use":1' in said.replace(" ", "")
