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


TYPES = ("bool", "select", "string", "number")


class _Store:
    def __init__(self, owner):
        object.__setattr__(self, "_owner", owner)

    def __getattr__(self, key):
        return self._owner.get(key)

    def __setattr__(self, key, value):
        self._owner.set(key, value)


class PluginSettings:
    def __init__(self, name, defs):
        for key, d in defs.items():
            assert d.get("type") in TYPES, f"{name}.{key}: type must be one of {TYPES}"
            if d["type"] == "select":
                d["options"] = [tuple(o) for o in d["options"]]
        self.name = name
        self.defs = defs
        self.store = _Store(self)

    def get(self, key):
        d = self.defs[key]
        value = config(self.name).get(key, d.get("default"))
        try:
            return self.parse(key, value)
        except ValueError:
            return d.get("default")

    def parse(self, key, value):
        d = self.defs[key]
        t = d["type"]
        if t == "bool":
            if isinstance(value, bool):
                return value
            s = str(value).strip().lower()
            if s in ("1", "on", "true", "yes", "enable", "enabled"):
                return True
            if s in ("0", "off", "false", "no", "disable", "disabled"):
                return False
            raise ValueError("on or off")
        if t == "select":
            s = str(value).strip()
            for v, label in d["options"]:
                if s.lower() in (str(v).lower(), label.lower()):
                    return v
            raise ValueError(" or ".join(str(v) for v, _l in d["options"]))
        if t == "number":
            try:
                n = float(value)
            except (TypeError, ValueError):
                raise ValueError("a number")
            return int(n) if n == int(n) else n
        return "" if value is None else str(value)

    def set(self, key, value):
        value = self.parse(key, value)
        cfg = config(self.name)
        cfg[key] = value
        save_config(self.name, cfg)
        change = self.defs[key].get("on_change")
        if change:
            change(value)
        return value

    def items(self):
        """[(key, definition, current value)] in declaration order."""
        return [(k, d, self.get(k)) for k, d in self.defs.items()]


def define_settings(name, defs):
    return PluginSettings(name, defs)


def id_list(text):
    return {p for p in re.split(r"[\s,]+", text or "") if p}
