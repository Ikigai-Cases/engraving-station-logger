"""A sign-in for the warehouse tablets, off until somebody turns it on. The SAME file sits in the time clock and the engraving
station logger.

These pages were built with no sign-in, so anyone with the address can open them. Turning this on makes each tablet (or
phone) sign in once with any Ikigai Google account and stay signed in for a year. Nobody types a password at the clock.

TO TURN IT ON, in Render set  REQUIRE_TABLET_SIGN_IN = 1  on that service, then sign each tablet in. Do it between shifts with
someone standing at the tablets: until a tablet has signed in, it shows the sign-in page instead of the clock or the scanner.
TO TURN IT OFF, remove the setting. Nothing else changes.

Google itself is the Marketing App's app/app_sign_in.py, through work_sign_in.py (shared with the Warehouse dashboard).
"""
from __future__ import annotations

import os
from urllib.parse import urlencode

from flask import Response, jsonify, redirect, request

import signin_look as look
import work_sign_in

work_sign_in.DAYS = 365
AUTH = ("/auth/start", "/auth/back", "/auth/sign-out")


def on() -> bool:
    return os.environ.get("REQUIRE_TABLET_SIGN_IN", "").strip() == "1"


def install(app, name: str, title: str, say: str, open_to=lambda path: False) -> None:
    """`open_to(path)`: addresses with their own lock (a token, the admin sign-in) or nothing to hide (the health check)."""
    door = work_sign_in.WorkSignIn(name, os.environ.get("DATABASE_URL", ""))

    def page(problem="", status=200, back="/"):
        card = look.bad(problem) + look.google("/auth/start?" + urlencode({"next": back}), "Sign this tablet in with Google")
        return Response(look.page(title, say, card, icon="/static/icons/apple-touch-icon.png?v=1"), status,
                        {"Cache-Control": "no-store"}, mimetype="text/html")

    @app.before_request
    def tablet_gate():
        p = request.path
        if not on() or p in AUTH or p.startswith("/static/") or open_to(p) or door.who(request.headers.get("Cookie", "")):
            return None
        if request.method == "GET" and "text/html" in request.headers.get("Accept", ""):
            return page(back=request.full_path.rstrip("?"))
        return jsonify(error="This tablet needs signing in. Refresh the page."), 401

    @app.get("/auth/start")
    def tablet_start():
        to, cookie = door.start(request.args.get("next"))
        r = redirect(to)
        r.headers.add("Set-Cookie", cookie)
        r.headers["Cache-Control"] = "no-store"
        return r

    @app.get("/auth/back")
    def tablet_back():
        email, back, problem = door.finish(request.args, request.headers.get("Cookie", ""))
        if not email:
            return page(problem, 400)
        r = redirect(back)
        r.headers["Cache-Control"] = "no-store"
        for c in door.session(email):
            r.headers.add("Set-Cookie", c)
        return r

    @app.get("/auth/sign-out")
    def tablet_sign_out():
        r = page()
        r.headers.add("Set-Cookie", door.sign_out())
        return r
