import os
from pathlib import Path

from oncord_api import define_settings, my_id

NAME = "PlatformIndicators"
DESCRIPTION = "Adds platform indicators (Desktop, Mobile, Web...) to users"


def _changed(_value):
    _dirty[0] = True
    _flush()


SETTINGS = define_settings(NAME, {
    "list": {"type": "bool", "label": "Member list", "description": "Show indicators in the member list",
             "default": True, "on_change": _changed},
    "badges": {"type": "bool", "label": "Profile badges", "description": "Show indicators in user profiles, as badges",
               "default": True, "on_change": _changed},
    "messages": {"type": "bool", "label": "Messages", "description": "Show indicators inside messages",
                 "default": True, "on_change": _changed},
    "colorMobileIndicator": {"type": "bool", "label": "Color mobile indicator",
                             "description": "Whether to make the mobile indicator match the color of the user status.",
                             "default": True},
})

DEVICES = ("desktop", "mobile", "web", "embedded")
FILE = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "oncord" / "native-platforms.txt"

devices = {}     # user id -> {"desktop": "online", ...}, only the devices they're on
dm_users = {}    # DM channel id -> the other person's user id
bots = set()
me = [None]
_dirty = [False]   # devices or DMs changed since the last write


def _id_of(node):
    user = node.get("user")
    if isinstance(user, dict) and user.get("id"):
        return str(user["id"])
    return str(node["user_id"]) if node.get("user_id") else None


def _me():
    return me[0] or my_id()


def remember(presence, uid):
    cs = presence.get("client_status")
    if not isinstance(cs, dict) or not uid or uid == _me():
        return
    on = {d: s for d, s in cs.items() if d in DEVICES and s and s != "offline"}
    if devices.get(uid) != on:
        devices[uid] = on
        _dirty[0] = True


PLAIN_STYLE = {"font_id": 11, "effect_id": 1, "colors": []}


def walk(node, uid=None):
    changed = False
    if isinstance(node, dict):
        uid = _id_of(node) or uid
        if node.get("bot") and node.get("id") and "username" in node and str(node["id"]) not in bots:
            bots.add(str(node["id"]))
            _dirty[0] = True
        if "client_status" in node:
            remember(node, uid)
        if "username" in node and "display_name_styles" in node and not node["display_name_styles"]:
            node["display_name_styles"] = dict(PLAIN_STYLE, colors=[])
            changed = True
        for v in node.values():
            if isinstance(v, (dict, list)):
                changed |= walk(v, uid)
    elif isinstance(node, list):
        for v in node:
            if isinstance(v, (dict, list)):
                changed |= walk(v)
    return changed


def remember_dms(channels):
    for ch in channels or []:
        if not isinstance(ch, dict) or ch.get("type") != 1:   # type 1: a DM with one person
            continue
        ids = ch.get("recipient_ids") or [r.get("id") for r in ch.get("recipients") or [] if isinstance(r, dict)]
        if ids and ids[0]:
            dm_users[str(ch["id"])] = str(ids[0])
            _dirty[0] = True


_RANK = {"online": 2, "idle": 1}


def remember_sessions(sessions):
    uid = _me()
    if not isinstance(sessions, list) or not uid:
        return
    ordered = sorted((s for s in sessions if isinstance(s, dict)), key=lambda s: _RANK.get(s.get("status"), 0))
    on = {}
    for sess in ordered:
        client = (sess.get("client_info") or {}).get("client")
        if client and client != "unknown" and client in DEVICES and sess.get("status"):
            on[client] = sess["status"]
    if devices.get(uid) != on:
        devices[uid] = on
        _dirty[0] = True


def lines():
    if not (SETTINGS.store.list or SETTINGS.store.badges or SETTINGS.store.messages):
        return []

    def fmt(key, on):
        return f"{key}\t" + " ".join(f"{d}:{on[d]}" for d in DEVICES if d in on)
    out = [fmt(uid, on) for uid, on in devices.items() if on and uid not in bots]
    out += [fmt(cid, devices[uid]) for cid, uid in dm_users.items() if devices.get(uid) and uid not in bots]
    return out


def write():
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text("".join(l + "\n" for l in lines()), encoding="utf-8", newline="\n")
    tmp.replace(FILE)


def _flush():
    if _dirty[0]:
        _dirty[0] = False
        try:
            write()
        except OSError:
            pass


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        if isinstance(data.get("user"), dict) and data["user"].get("id"):
            me[0] = str(data["user"]["id"])
        remember_dms(data.get("private_channels"))
        remember_sessions(data.get("sessions"))
    elif event == "SESSIONS_REPLACE":
        remember_sessions(data)
    elif event == "CHANNEL_CREATE" and isinstance(data, dict):
        remember_dms([data])
    changed = walk(data) if isinstance(data, (dict, list)) else False
    _flush()
    return changed   # True: a plain user got PLAIN_STYLE
