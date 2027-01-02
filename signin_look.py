"""The sign-in page every Ikigai app shares: dark, a soft mint glow, the app's own icon, one raised card.

The SAME file sits in each app (supply chain, marketing, returns portal, return logger, time clock, post-purchase,
engraving orders, forecast); the wholesale app holds CSS as signin.css. Change it in one, change it in all.
It only draws. Who may sign in, and how, stays in each app's own sign-in code. Standard library only.

    page("Returns", "Returns, exchanges and refunds", google("/cs/login?go=1"), icon="/static/icons/apple-touch-icon.png")

Every text and link handed in is escaped here; `card` and `head` are markup made by the helpers below.
"""
from __future__ import annotations

from html import escape as _e

CSS = """
.ik-si{--ink:#f1f8f7;--mute:#9db0b0;--ac:#74e0d5;--line:rgba(190,240,234,.13);box-sizing:border-box;margin:0;min-height:100vh;min-height:100dvh;display:flex;padding:32px 16px;color:var(--ink);font:500 16px/1.5 Inter,ui-sans-serif,-apple-system,"Segoe UI",sans-serif;text-align:left;-webkit-font-smoothing:antialiased;-webkit-text-size-adjust:100%;background:radial-gradient(900px 560px at 50% -120px,rgba(95,224,210,.3),rgba(95,224,210,.07) 55%,transparent 75%),linear-gradient(#0c1214,#070a0b);background-color:#070a0b}
.ik-si.ik-over{position:fixed;inset:0;z-index:1000;overflow:auto}
.ik-si *{box-sizing:border-box}
.ik-si .ik-in{width:100%;max-width:420px;margin:auto}
.ik-si .ik-top{position:relative;z-index:1;text-align:center;margin:0 0 28px}
.ik-si .ik-app{position:relative;display:inline-block;width:84px;height:84px;border-radius:19px;box-shadow:0 12px 24px rgba(0,0,0,.55),0 0 44px rgba(95,224,210,.26)}
.ik-si .ik-app img{display:block;width:100%;height:100%;border-radius:inherit}
.ik-si .ik-app:after{content:"";position:absolute;inset:0;border-radius:inherit;box-shadow:0 1px 0 rgba(255,255,255,.34) inset,0 0 0 1px rgba(255,255,255,.1) inset}
.ik-si h1{font:700 30px/1.15 Inter,ui-sans-serif,-apple-system,"Segoe UI",sans-serif;letter-spacing:-.025em;text-transform:none;color:var(--ink);margin:16px 0 6px;padding:0;border:0}
.ik-si .ik-say{margin:0;color:var(--mute);font-size:16px}
.ik-si .ik-card{padding:28px 24px;border-radius:20px;background:linear-gradient(180deg,#192124,#101618);border:1px solid var(--line);box-shadow:0 1px 0 rgba(255,255,255,.1) inset,0 2px 4px rgba(0,0,0,.5),0 28px 60px -18px rgba(0,0,0,.85),0 40px 90px -40px rgba(95,224,210,.3)}
.ik-si .ik-b{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;min-height:50px;padding:8px 16px;margin:0;border:0;border-radius:12px;font:600 16px/1.3 Inter,ui-sans-serif,-apple-system,"Segoe UI",sans-serif;letter-spacing:0;text-transform:none;text-decoration:none;text-align:center;cursor:pointer;transition:transform .12s,filter .12s}
.ik-si .ik-b:hover{filter:brightness(1.05);transform:translateY(-1px)}
.ik-si .ik-b:active{transform:translateY(1px)}
.ik-si .ik-b[disabled]{opacity:.6;cursor:default}
.ik-si .ik-google{background:linear-gradient(#fff,#eef2f2);color:#15191b;box-shadow:0 1px 0 #fff inset,0 2px 0 #aebcbc,0 10px 20px -8px rgba(0,0,0,.7)}
.ik-si .ik-google svg{width:19px;height:19px;flex:none}
.ik-si .ik-go{background:linear-gradient(#a6f2ea,#4fc6ba);color:#06211e;margin-top:20px;box-shadow:0 1px 0 rgba(255,255,255,.65) inset,0 2px 0 #23877d,0 14px 26px -10px rgba(95,224,210,.5)}
.ik-si .ik-quiet{background:linear-gradient(#222c2f,#192123);color:var(--ink);margin-top:12px;box-shadow:0 1px 0 rgba(255,255,255,.12) inset,0 0 0 1px var(--line) inset,0 2px 0 #06090a}
.ik-si .ik-or{display:flex;align-items:center;gap:12px;margin:22px 0 16px;color:var(--mute);font-size:14px}
.ik-si .ik-or:before,.ik-si .ik-or:after{content:"";flex:1;height:1px;background:var(--line)}
.ik-si form{margin:0}
.ik-si label{display:block;font:600 14px/1.5 Inter,ui-sans-serif,-apple-system,"Segoe UI",sans-serif;letter-spacing:0;text-transform:none;color:var(--ink);margin:14px 0 7px}
.ik-si label.ik-first{margin-top:0}
.ik-si input:not([type=hidden]){display:block;width:100%;max-width:none;height:48px;margin:0;border-radius:12px;border:1px solid rgba(190,240,234,.2);background:#0a0f11;color:var(--ink);padding:0 14px;font:500 16px Inter,ui-sans-serif,-apple-system,"Segoe UI",sans-serif;box-shadow:0 2px 5px rgba(0,0,0,.5) inset;outline:0;color-scheme:dark}
.ik-si input[hidden]{display:none!important}
.ik-si input::placeholder{color:#7b8e90;opacity:1}
.ik-si input:focus{border-color:var(--ac);box-shadow:0 0 0 3px rgba(116,224,213,.22)}
.ik-si input:-webkit-autofill{-webkit-text-fill-color:#f1f8f7;box-shadow:0 0 0 60px #122022 inset}
.ik-si a:focus-visible,.ik-si button:focus-visible{outline:3px solid var(--ac);outline-offset:3px}
.ik-si .ik-note,.ik-si .ik-bad{margin:0 0 18px;padding:12px 14px;border-radius:12px;font-size:15px;line-height:1.45;overflow-wrap:anywhere}
.ik-si .ik-note{background:rgba(116,224,213,.1);border:1px solid rgba(116,224,213,.28);color:#d5f5f1}
.ik-si .ik-bad{background:rgba(255,104,92,.13);border:1px solid rgba(255,128,118,.4);color:#ffd0ca}
.ik-si .ik-bad:empty{display:none}
.ik-si .ik-foot{margin:18px 0 0;text-align:center;font-size:14px;color:var(--mute)}
.ik-si .ik-foot a{color:var(--ac);font-weight:600;text-underline-offset:3px}
.ik-si .ik-brand{margin:30px 0 0;text-align:center;font-size:12px;letter-spacing:.2em;font-weight:600;color:var(--mute)}
@media(min-width:700px){.ik-si .ik-card{padding:32px}.ik-si h1{font-size:36px}.ik-si .ik-app{width:92px;height:92px;border-radius:21px}}
@media(prefers-reduced-motion:reduce){.ik-si .ik-b{transition:none}}
"""

G = ('<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.5 0 6.7 1.2 9.2 3.6l6.9-6.9C35.9 2.4 '
     '30.5 0 24 0 14.6 0 6.5 5.4 2.6 13.2l8 6.2C12.4 13.7 17.7 9.5 24 9.5z"/><path fill="#4285F4" d="M47 24.5c0-1.6-.1-3.1-.4'
     '-4.5H24v9h12.9c-.6 3-2.2 5.5-4.8 7.2l7.7 6C44.4 38 47 31.8 47 24.5z"/><path fill="#FBBC05" d="M10.5 '
     '28.6a14.5 14.5 0 0 1 0-9.2l-8-6.2a24 24 0 0 0 0 21.6z"/><path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 '
     '15.9-5.8l-7.7-6c-2.2 1.5-4.9 2.3-8.2 2.3-6.3 0-11.6-4.2-13.5-9.9l-8 6.2C6.5 42.6 14.6 '
     '48 24 48z"/></svg>')
OR = '<div class="ik-or">or</div>'
FONT = "https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700&display=swap"


def google(href: str, text: str = "Continue with Google") -> str:
    return f'<a class="ik-b ik-google" href="{_e(href)}">{G}{_e(text)}</a>'


def note(text: str) -> str:
    return f'<p class="ik-note">{_e(text)}</p>' if text else ""


def bad(text: str) -> str:
    """Something went wrong: said in words, read out by a screen reader."""
    return f'<p class="ik-bad" role="alert">{_e(text)}</p>' if text else ""


def field(label: str, name: str, *, type: str = "text", auto: str = "", value: str = "", hint: str = "",
          least: int = 0, focus: bool = False, first: bool = False) -> str:
    return (f'<label for="ik-{_e(name)}"{" class=ik-first" if first else ""}>{_e(label)}</label>'
            f'<input id="ik-{_e(name)}" name="{_e(name)}" type="{_e(type)}" required'
            + (f' autocomplete="{_e(auto)}"' if auto else "") + (f' value="{_e(value)}"' if value else "")
            + (f' placeholder="{_e(hint)}"' if hint else "") + (f' minlength="{least}"' if least else "")
            + (" autofocus" if focus else "") + ">")


def form(action: str, *fields: str, button: str = "Sign in", hidden: dict | None = None, more: str = "") -> str:
    kept = "".join(f'<input type="hidden" name="{_e(k)}" value="{_e(v)}">' for k, v in (hidden or {}).items())
    return (f'<form method="post" action="{_e(action)}">{kept}{"".join(fields)}'
            f'<button class="ik-b ik-go" type="submit">{_e(button)}</button>{more}</form>')


def page(app: str, say: str, card: str, *, icon: str, head: str = "", title: str = "Sign in",
         foot: str = "Trouble signing in? Ask Tavish.", css: str = "") -> str:
    """The whole page. `css`: the address of CSS as a file, for an app whose pages refuse style written inline."""
    look = f'<link rel="stylesheet" href="{_e(css)}">' if css else f"<style>{CSS}</style>"
    return (f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0c1214">\n'
            f'<title>{_e(title)} · {_e(app)}</title>\n{head}\n<link rel="stylesheet" href="{_e(FONT)}">{look}</head>\n'
            f'<body class="ik-si"><div class="ik-in"><div class="ik-top"><span class="ik-app"><img src="{_e(icon)}" alt=""></span>'
            f'<h1>{_e(app)}</h1><p class="ik-say">{_e(say)}</p></div>\n<main class="ik-card">{card}'
            + (f'<p class="ik-foot">{_e(foot)}</p>' if foot else "")
            + '</main><p class="ik-brand">IKIGAI CASES</p></div></body></html>')
