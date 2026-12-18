import json
import re
import urllib.error
import urllib.request

from mitmproxy import http

DROP = object()

SEND_MESSAGE = re.compile(r"^/channels/(\d+)/messages$")
EDIT_MESSAGE = re.compile(r"^/channels/(\d+)/messages/(\d+)$")

hooks = {
    "send_event": lambda event, data: None,   # push a gateway event to Phoenix
    "notify": lambda text: None,
    "settings": lambda: {},                   # current settings.json
    "save_config": lambda name, cfg: None,    # store a plugin's config
    "my_id": lambda: None,                    # your user id (from READY)
    "resend_presence": lambda: None,          # send Discord your presence again
    "log": lambda text: None,
}


def log_line(text):
    hooks["log"](text)

PLAYING, STREAMING, LISTENING, WATCHING, CUSTOM, COMPETING = 0, 1, 2, 3, 4, 5


def presence_of(op, d):
    if op == 3 and isinstance(d, dict):
        return d
    if op == 2 and isinstance(d, dict) and isinstance(d.get("presence"), dict):
        return d["presence"]
    return None


def resend_presence():
    hooks["resend_presence"]()


def block(status=204, body=None):
    if body is None:
        return http.Response.make(status, b"")
    return http.Response.make(status, json.dumps(body).encode(), {"content-type": "application/json"})


def json_body(req):
    if "json" not in req.headers.get("content-type", ""):
        return None
    try:
        return json.loads(req.content or b"null")
    except Exception:
        return None


def set_json_body(req, body):
    req.content = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode()


def outgoing_message(req):
    if req.method == "POST" and SEND_MESSAGE.match(req.oncord_path):
        return json_body(req)
    if req.method == "PATCH" and EDIT_MESSAGE.match(req.oncord_path):
        return json_body(req)
    return None


def walk(node, fn):
    changed = False
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            changed |= bool(fn(n))
            stack.extend(v for v in n.values() if isinstance(v, (dict, list)))
        elif isinstance(n, list):
            stack.extend(v for v in n if isinstance(v, (dict, list)))
    return changed


def my_id():
    return hooks["my_id"]()


def clear_keys(node, keys):
    me = my_id()

    def fn(d):
        if me is not None and d.get("id") == me:
            return False
        hit = False
        for k in keys:
            if d.get(k) is not None:
                d[k] = None
                hit = True
        return hit
    return walk(node, fn)


def config(name, default=None):
    cfg = hooks["settings"]().get("config", {}).get(name)
    return cfg if isinstance(cfg, dict) else dict(default or {})


def save_config(name, cfg):
    hooks["save_config"](name, cfg)


def notify(text):
    hooks["notify"](text)


def send_event(event, data):
    hooks["send_event"](event, data)


def message_link(msg):
    return "https://discord.com/channels/{}/{}/{}".format(
        msg.get("guild_id") or "@me", msg.get("channel_id"), msg.get("id"))


def who(user):
    if not isinstance(user, dict):
        return "someone"
    return user.get("global_name") or user.get("username") or user.get("id") or "someone"


API_HEADERS = {}
_COPIED = ("authorization", "user-agent", "x-super-properties", "x-discord-locale",
           "x-discord-timezone", "accept-language")


def remember_headers(req):
    if req.headers.get("authorization"):
        for k in _COPIED:
            if k in req.headers:
                API_HEADERS[k] = req.headers[k]


def api(method, path, body=None, timeout=10):
    if "authorization" not in API_HEADERS:
        return 0, None
    data = None if body is None else json.dumps(body).encode()
    headers = dict(API_HEADERS)
    if data is not None:
        headers["content-type"] = "application/json"
    r = urllib.request.Request("https://discord.com/api/v9" + path, data=data,
                               headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as res:
            raw = res.read()
            return res.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except Exception:
            return e.code, None
    except Exception:
        return 0, None


def users_in(node):
    found = []
    walk(node, lambda d: found.append(d) if "username" in d and "id" in d else None)
    return found
