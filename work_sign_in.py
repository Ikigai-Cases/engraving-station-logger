"""Signing in with an Ikigai Google account, through the Marketing App (its app/app_sign_in.py is the other half).

The SAME file sits in the Warehouse dashboard and in Engraved Reuse; change it in one, change it in both. Standard library
only, and nothing to set up: no Google keys and no key shared between the apps.

    go, cookie = S.start("/where-they-were")        the button: send them to `go`, and set `cookie`
    email, back, problem = S.finish(query, cookies) they are back: who it is, or what went wrong, in words
    S.session(email) / S.who(cookies)               kept signed in here for 30 days by this app's own signed cookie
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

HUB = "https://ikigai-marketing.onrender.com/auth/app"
DAYS = 30
SESSION, TRIP = "ik_work", "ik_work_trip"
_SAFE = "HttpOnly; Secure; SameSite=Lax"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def cookie(header: str, name: str) -> str:
    for part in (header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == name:
            return v
    return ""


def here(path: str | None) -> str:
    """A page of this app, never another site."""
    p = path or "/"
    bad = not p.startswith("/") or p[1:2] in ("/", "\\") or p.startswith("/auth/") or any(ord(c) < 33 for c in p)
    return "/" if bad or len(p) > 500 else p


class WorkSignIn:
    def __init__(self, app: str, secret: str):
        """`secret`: a setting only this service has; the key for its cookies is made from it. With none, the key is made
        up at each start, so people sign in again after a restart; the app is never left open."""
        self.app = app
        self.key = hashlib.sha256(f"ikigai-work-sign-in|{app}|{secret}".encode()).digest() if secret else secrets.token_bytes(32)

    def _mac(self, body: str) -> str:
        return _b64(hmac.new(self.key, body.encode(), hashlib.sha256).digest())

    def start(self, back: str = "/") -> tuple[str, str]:
        state, proof = _b64(secrets.token_bytes(32)), _b64(secrets.token_bytes(32))
        q = {"app": self.app, "c": _b64(hashlib.sha256(proof.encode()).digest()), "s": state}
        trip = f"{state}.{proof}.{urllib.parse.quote(here(back), safe='')}"
        return HUB + "?" + urllib.parse.urlencode(q), f"{TRIP}={trip}; Path=/auth; Max-Age=600; {_SAFE}"

    def finish(self, query: dict, cookies: str) -> tuple[str | None, str, str]:
        state, _, rest = cookie(cookies, TRIP).partition(".")
        proof, _, back = rest.partition(".")
        if not state or not proof or not hmac.compare_digest(state.encode(), str(query.get("s", "")).encode()):
            return None, "/", "That sign-in expired. Try again."
        try:
            email = self._ask(str(query.get("code", "")), proof)
        except urllib.error.HTTPError as e:
            return None, "/", "That sign-in expired. Try again." if e.code == 400 else "Sign-in isn't answering right now. Try again in a minute."
        except Exception as e:                                          # noqa: BLE001  (a network fault is not a sign-in)
            print("work sign-in:", type(e).__name__, e, flush=True)
            return None, "/", "Sign-in isn't answering right now. Try again in a minute."
        return email, here(urllib.parse.unquote(back)), ""

    def _ask(self, code: str, proof: str) -> str:
        req = urllib.request.Request(HUB + "/email", json.dumps({"app": self.app, "code": code, "v": proof}).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            email = json.loads(r.read())["email"]
        if "@" not in email:
            raise ValueError("no email came back")
        return email

    def session(self, email: str) -> list[str]:
        body = _b64(json.dumps({"email": email, "exp": int(time.time()) + DAYS * 86400}).encode())
        return [f"{SESSION}={body}.{self._mac(body)}; Path=/; Max-Age={DAYS * 86400}; {_SAFE}", f"{TRIP}=; Path=/auth; Max-Age=0"]

    def who(self, cookies: str) -> str | None:
        body, _, mac = cookie(cookies, SESSION).partition(".")
        if not body or not hmac.compare_digest(mac.encode(), self._mac(body).encode()):
            return None
        said = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return said["email"] if said["exp"] > time.time() else None

    @staticmethod
    def sign_out() -> str:
        return f"{SESSION}=; Path=/; Max-Age=0; {_SAFE}"
