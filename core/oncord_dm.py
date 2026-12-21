import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from mitmproxy import http

ENABLED = os.environ.get("ONCORD_DM") == "1"

BOT_ID = "1000000000000000001"
CHANNEL_ID = "1000000000000000003"
DISCORD_EPOCH_MS = 1420070400000

BOT_USER = {
    "id": BOT_ID,
    "username": "oncord",
    "global_name": "oncord",
    "discriminator": "0",
    "avatar": None,
    "bot": True,
    "public_flags": 0,
}

_counter = itertools.count()
history = []
me = {"id": "0", "username": "you", "discriminator": "0", "avatar": None}

hooks = {
    "plugins": lambda: [],            # -> [(name, description, on)]
    "native_page": lambda: False,     # -> True while Phoenix draws the native oncord page
    "set_plugin": lambda name, on: None,
    "send_event": lambda event, data: None,
    "command": lambda name, args: None,
    "ui": lambda: {},
    "set_ui": lambda key, value: None,
}


ASSETS = Path(__file__).resolve().parent.parent / "assets"
LOGO_HASH = "6f6e636f7264706c7567000000000001"
LOGO_FILES = {
    (False, "png"): "plug-256.png", (False, "webp"): "plug-256.webp", (False, "gif"): "plug-256.png",
    (False, "jpg"): "plug-256.png", (True, "gif"): "plug-loop-128.gif", (True, "webp"): "plug-loop-128.webp",
    (True, "png"): "plug-256.png", (True, "jpg"): "plug-256.png",
}
TYPES = {"png": "image/png", "webp": "image/webp", "gif": "image/gif"}
AVATAR_RE = re.compile(r"^/avatars/" + BOT_ID + r"/(a_)?" + LOGO_HASH + r"\.(png|webp|gif|jpg|jpeg)$")


def animated_logo():
    return bool(hooks["ui"]().get("animated_logo", True))


def set_logo():
    BOT_USER["avatar"] = ("a_" if animated_logo() else "") + LOGO_HASH


def on_cdn_request(req):
    m = AVATAR_RE.match(req.path.split("?")[0])
    if not m:
        return None
    animated = bool(m.group(1)) and "animated=false" not in req.path
    ext = m.group(2).replace("jpeg", "jpg")
    name = LOGO_FILES[(animated, ext)]
    kind = TYPES[name.rsplit(".", 1)[1]]
    return http.Response.make(200, (ASSETS / name).read_bytes(),
                              {"content-type": kind, "cache-control": "public, max-age=86400"})


def push_logo():
    if not ENABLED:
        return
    set_logo()
    hooks["send_event"]("PRESENCE_UPDATE", {"user": BOT_USER, "status": "online",
                                            "client_status": {}, "activities": []})


def logo_command(want_animated):
    hooks["set_ui"]("animated_logo", want_animated)
    push_logo()
    return "Logo is now **{}**.".format("animated" if want_animated else "static")


def snowflake():
    ms = int(time.time() * 1000) - DISCORD_EPOCH_MS
    return str((ms << 22) | (next(_counter) & 0xFFF))


def message(author, content, nonce=None):
    msg = {
        "id": snowflake(),
        "channel_id": CHANNEL_ID,
        "type": 0,
        "content": content,
        "author": author,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "edited_timestamp": None,
        "tts": False,
        "mention_everyone": False,
        "mentions": [],
        "mention_roles": [],
        "attachments": [],
        "embeds": [],
        "pinned": False,
        "flags": 0,
        "components": [],
    }
    if nonce is not None:
        msg["nonce"] = nonce
    history.append(msg)
    return msg


def status_text():
    lines = ["**oncord plugins**"]
    for name, desc, on in hooks["plugins"]():
        lines.append(f"{'🟢' if on else '🔴'} **{name}**: {desc}")
    lines.append("")
    lines.append("Type a plugin's name to switch it on or off. `help` shows all commands.")
    return "\n".join(lines)


HELP = """**oncord commands**
`<plugin>`: switch a plugin on/off (part of the name is enough, e.g. `logger`)
`on <plugin>` / `off <plugin>`: set it
`list`: show all plugins
`<plugin> <command>`: a plugin's own commands, e.g. `keywordnotify add phoenix`, `textreplace add brb => be right back`
`<plugin> settings`: a plugin's settings; `<plugin> set <setting> <value>` changes one, e.g. `messagelogger set ignoreBots off`
`animated` / `static`: animated or still oncord logo
Changes apply right away."""


def find_plugin(text):
    names = [p[0] for p in hooks["plugins"]()]
    t = text.lower().replace(" ", "")
    exact = [n for n in names if n.lower() == t]
    if exact:
        return exact[0], []
    matches = [n for n in names if t and t in n.lower()]
    return (matches[0], []) if len(matches) == 1 else (None, matches)


def run_command(text):
    words = text.strip().split(maxsplit=1)
    if not words or words[0].lower() in ("list", "status", "plugins"):
        return status_text()
    if words[0].lower() in ("help", "?", "commands"):
        return HELP
    if text.strip().lower() in ("logo animated", "animated", "animated logo"):
        return logo_command(True)
    if text.strip().lower() in ("logo static", "static", "static logo"):
        return logo_command(False)

    want = None
    target = text.strip()
    if words[0].lower() in ("on", "off", "enable", "disable", "toggle") and len(words) == 2:
        want = {"on": True, "enable": True, "off": False, "disable": False}.get(words[0].lower())
        target = words[1]

    if want is None and len(words) == 2:
        name, _m = find_plugin(words[0])
        if name is not None:
            answer = hooks["command"](name, words[1])
            if answer is not None:
                return answer

    name, matches = find_plugin(target)
    if name is None:
        if matches:
            return f"`{target}` matches more than one plugin: {', '.join(matches)}. Type more of the name."
        return f"I don't know a plugin called `{target}`. Type `list` to see them."

    current = {n: on for n, _d, on in hooks["plugins"]()}[name]
    new = (not current) if want is None else want
    hooks["set_plugin"](name, new)
    return f"{'🟢' if new else '🔴'} **{name}** is now **{'on' if new else 'off'}**."


def notify(text):
    if ENABLED:
        hooks["send_event"]("MESSAGE_CREATE", message(BOT_USER, text))
        return
    plain = re.sub(r"[*`]", "", text)
    if shutil.which("notify-send"):
        subprocess.Popen(["notify-send", "-a", "oncord", "oncord", plain],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif shutil.which("osascript"):          # macOS
        subprocess.Popen(["osascript", "-e", "on run argv",
                          "-e", 'display notification (item 1 of argv) with title "oncord"',
                          "-e", "end run", plain],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def channel_object(with_recipients=True):
    last = history[-1]["id"] if history else snowflake()
    ch = {"id": CHANNEL_ID, "type": 1, "flags": 0, "last_message_id": last}
    if with_recipients:
        ch["recipients"] = [BOT_USER]
    else:
        ch["recipient_ids"] = [BOT_ID]
    return ch


def on_ready(d):
    if not isinstance(d, dict):
        return False
    set_logo()
    if isinstance(d.get("user"), dict):
        me.update({k: d["user"].get(k) for k in ("id", "username", "global_name", "discriminator", "avatar")})
    if not history:
        message(BOT_USER, "Hi! I'm oncord. " + status_text())

    if isinstance(d.get("connected_accounts"), list):
        on_connections_response(d["connected_accounts"])

    channels = d.setdefault("private_channels", [])
    channels[:] = [c for c in channels if c.get("id") != CHANNEL_ID]
    if not ENABLED:
        return True
    uses_ids = any("recipient_ids" in c for c in channels) or (not channels and "users" in d)
    channels.insert(0, channel_object(with_recipients=not uses_ids))
    if uses_ids and isinstance(d.get("users"), list):
        d["users"] = [u for u in d["users"] if u.get("id") != BOT_ID] + [BOT_USER]
    return True


def _json(status, body):
    return http.Response.make(status, json.dumps(body).encode(), {"content-type": "application/json"})


def on_request(req):
    path = req.oncord_path

    res = on_connection_request(req)
    if res is not None or not ENABLED:
        return res

    if req.method == "POST" and path == "/users/@me/channels":
        try:
            body = req.json()
        except Exception:
            return None
        if body.get("recipients") == [BOT_ID] or body.get("recipient_id") == BOT_ID:
            return _json(200, channel_object())
        return None

    if path == f"/users/{BOT_ID}" or path.startswith(f"/users/{BOT_ID}/"):
        if path.endswith("/profile"):
            return _json(200, {"user": BOT_USER, "user_profile": {"bio": "oncord settings"},
                               "badges": [], "mutual_guilds": [], "connected_accounts": []})
        return _json(200, BOT_USER)

    if not (path == f"/channels/{CHANNEL_ID}" or path.startswith(f"/channels/{CHANNEL_ID}/")):
        return None
    sub = path[len(f"/channels/{CHANNEL_ID}"):]

    if sub == "":
        return _json(200, channel_object())

    if sub == "/messages" and req.method == "GET":
        q = parse_qs(urlparse(req.path).query)
        if "before" in q:
            return _json(200, [])
        if not history:
            message(BOT_USER, "Hi! I'm oncord. " + status_text())
        limit = int((q.get("limit") or ["50"])[0])
        return _json(200, list(reversed(history))[:limit])

    if sub == "/messages" and req.method == "POST":
        try:
            body = req.json()
        except Exception:
            body = {}
        mine = message(me, body.get("content", ""), body.get("nonce"))
        reply = message(BOT_USER, run_command(mine["content"]))
        hooks["send_event"]("MESSAGE_CREATE", mine)
        hooks["send_event"]("MESSAGE_CREATE", reply)
        return _json(200, mine)

    if re.fullmatch(r"/messages/\d+/ack", sub):
        return _json(200, {"token": None})

    if req.method == "GET":
        return _json(200, [])
    return http.Response.make(204, b"")


CONN_TYPE = "domain"          # domain connections have no brand logo
CONN_SUFFIX = ".oncord"
CONNECTIONS_FALLBACK = sys.platform.startswith("linux")


def connection_id(name):
    return name.lower() + CONN_SUFFIX


def fake_connections():
    return [{
        "type": CONN_TYPE,
        "id": connection_id(name),
        "name": f"{name} · {desc}",
        "visibility": 1 if on else 0,
        "friend_sync": False,
        "show_activity": False,
        "verified": True,
        "revoked": False,
        "two_way_link": False,
        "metadata_visibility": 0,
        "integrations": [],
    } for name, desc, on in hooks["plugins"]()]


def on_connections_response(conns, only_plugins=False):
    if not isinstance(conns, list) or not CONNECTIONS_FALLBACK:
        return False
    if hooks["native_page"]():
        return False
    if only_plugins:
        conns.clear()
    conns[:] = [c for c in conns if not str(c.get("id", "")).endswith(CONN_SUFFIX)]
    conns[:0] = fake_connections()
    return True


CONN_RE = re.compile(r"^/users/@me/connections/([^/]+)/([^/]+)$")


def on_connection_request(req):
    m = CONN_RE.match(req.oncord_path)
    if not m or not m.group(2).endswith(CONN_SUFFIX):
        return None
    names = {connection_id(n): n for n, _d, _on in hooks["plugins"]()}
    name = names.get(m.group(2))
    if name is None:
        return http.Response.make(404, b"")
    if req.method == "PATCH":
        try:
            body = req.json()
        except Exception:
            body = {}
        if "visibility" in body:
            hooks["set_plugin"](name, bool(body["visibility"]))
    if req.method == "DELETE":
        hooks["set_plugin"](name, False)
    if req.method in ("PATCH", "DELETE"):
        hooks["send_event"]("USER_CONNECTIONS_UPDATE", {"user_id": me.get("id")})
    if req.method == "DELETE":
        return http.Response.make(204, b"")
    conn = next(c for c in fake_connections() if c["id"] == m.group(2))
    return _json(200, conn)
