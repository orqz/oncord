import os
from pathlib import Path

NAME = "PlatformIndicators"
DESCRIPTION = "Show desktop/mobile/web/console icons next to names, coloured by status"

DEVICES = ("desktop", "mobile", "web", "embedded")
FILE = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "oncord" / "native-platforms.txt"

devices = {}     # user id -> {"desktop": "online", ...}, only the devices they're on
dm_users = {}    # DM channel id -> the other person's user id
_dirty = [False]   # devices or DMs changed since the last write


def _id_of(node):
    user = node.get("user")
    if isinstance(user, dict) and user.get("id"):
        return str(user["id"])
    return str(node["user_id"]) if node.get("user_id") else None


def remember(presence, uid):
    cs = presence.get("client_status")
    if not isinstance(cs, dict) or not uid:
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


def lines():
    def fmt(key, on):
        return f"{key}\t" + " ".join(f"{d}:{on[d]}" for d in DEVICES if d in on)
    out = [fmt(uid, on) for uid, on in devices.items() if on]
    out += [fmt(cid, devices[uid]) for cid, uid in dm_users.items() if devices.get(uid)]
    return out


def write():
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text("".join(l + "\n" for l in lines()))
    tmp.replace(FILE)


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        remember_dms(data.get("private_channels"))
    elif event == "CHANNEL_CREATE" and isinstance(data, dict):
        remember_dms([data])
    changed = walk(data) if isinstance(data, (dict, list)) else False
    if _dirty[0]:
        _dirty[0] = False
        try:
            write()
        except OSError:
            pass
    return changed   # True: a plain user got PLAIN_STYLE
