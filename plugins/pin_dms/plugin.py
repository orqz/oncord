# SPDX-License-Identifier: GPL-3.0-or-later

import json
import re
import threading

import oncord_guilds
import paths
from files import write_atomic
from oncord_api import config, data_dir, define_settings, id_number, menu_update, my_id, save_config, user_menu

NAME = "PinDMs"
LABEL = "Pin DMs"
DESCRIPTION = "Sorts DMs into groups with a title, at the top of the DM list"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False
NATIVE = True
EVENTS = ("READY", "CHANNEL_CREATE")

DM = 1
MAX_GROUPS = 8
NAME_LENGTH = 32
COLOUR = re.compile(r"\s*#([0-9a-fA-F]{6})$")
NATIVE_FILE = paths.config_dir() / "native-pin-dms.txt"
SEEN_FILE = data_dir() / "pin-dms.json"

lock = threading.RLock()
seen = {}  # account id -> {person's id: their DM's channel id}
named = []  # the groups' names at the last look, to notice a renamed one


def groups():
    """[(name, "rrggbb" or None)] from the setting: no empty names, each name once."""
    out = {}
    for part in str(SETTINGS.store.groups).split(","):
        text = " ".join(part.split())
        m = COLOUR.search(text)
        name = (text[: m.start()] if m else text).strip()[:NAME_LENGTH].strip()
        if name and name not in out:
            out[name] = m.group(1).lower() if m else None
    return list(out.items())[:MAX_GROUPS]


def members():
    got = (config(NAME).get("members") or {}).get(str(my_id()))
    if not isinstance(got, dict):
        return {}
    return {u: list(m) for u, m in got.items() if isinstance(m, list) and len(m) == 2}


def save_members(new):
    cfg = dict(config(NAME))
    cfg["members"] = {**(cfg.get("members") or {}), str(my_id()): new}
    save_config(NAME, cfg)


def group_of(uid):
    got = members().get(str(uid))
    return got[0] if got and got[0] in dict(groups()) else None


def dms():
    return seen.setdefault(str(my_id()), {})


def learn(channels):
    """Remember which channel is whose DM. Returns the people that are new."""
    known, new = dms(), []
    for c in channels:
        people = [r for r in c.get("recipients") or [] if isinstance(r, dict) and r.get("id")]
        if c.get("type") == DM and len(people) == 1 and id_number(c.get("id")):
            uid = str(people[0]["id"])
            if known.get(uid) != str(c["id"]):
                known[uid] = str(c["id"])
                new.append(uid)
    if new:
        try:
            write_atomic(SEEN_FILE, json.dumps(seen))
        except OSError:
            pass  # they come again with the next READY
    return new


def load_seen():
    try:
        data = json.loads(SEEN_FILE.read_text(encoding="utf-8"))
        seen.update({a: d for a, d in data.items() if isinstance(d, dict)})
    except (OSError, ValueError, AttributeError):
        pass


def write():
    if not my_id():
        return
    names = groups()
    number = {name: i for i, (name, _colour) in enumerate(names)}
    lines = [f"#{i}\t{colour or '-'}\t{name}\n" for i, (name, colour) in enumerate(names)]
    own_order = SETTINGS.store.sortBy == "added"
    for place, (group, cid) in enumerate(members().values(), 1):
        if group in number and id_number(cid):
            lines.append(f"{cid}\t{number[group]}\t{place if own_order else 0}\n")
    try:
        write_atomic(NATIVE_FILE, "".join(lines))
    except OSError:
        pass


def add(index):
    """The click on "Add to ..." of the group with this number."""

    def clicked(uid, _gid):
        with lock:
            names = groups()
            cid = dms().get(uid) if my_id() else None
            if index >= len(names) or not cid:
                return "oncord hasn't seen your DM with this person yet. Restart Discord and try again."
            now = members()
            now.pop(uid, None)  # to the end, for the order they were added in
            now[uid] = [names[index][0], cid]
            save_members(now)
            write()
        menu_update("user", uid)
        return None

    return clicked


def remove(uid, _gid):
    with lock:
        now = members()
        if now.pop(uid, None):
            save_members(now)
            write()
    menu_update("user", uid)


def can_add(index):
    def when(uid):
        names = groups()
        return bool(my_id()) and index < len(names) and uid in dms() and group_of(uid) != names[index][0]

    return when


entries = []


def show_entries():
    for i, (name, _colour) in enumerate(groups()):
        label = f"Add to {name}"
        if i < len(entries) and entries[i] == label:
            continue
        entries[i : i + 1] = [label]
        user_menu(NAME, f"add{i}", label, add(i), when=can_add(i))
    if my_id():
        menu_update("user", *dms(), *members())


def refresh(channels=()):
    with lock:
        named[:] = [name for name, _colour in groups()]
        if my_id():
            learn(channels)
        write()
    show_entries()


def groups_changed(_value):
    with lock:
        now = [name for name, _colour in groups()]
        renamed = [(a, b) for a, b in zip(named, now, strict=False) if a != b] if len(named) == len(now) else []
        if my_id() and len(renamed) == 1 and renamed[0][1] not in named:
            old, new = renamed[0]
            save_members({u: [new if g == old else g, c] for u, (g, c) in members().items()})
    refresh()


SETTINGS = define_settings(
    NAME,
    {
        "groups": {
            "type": "string",
            "label": "Groups",
            "description": "Names separated by commas, each with a colour if you like: Important #f23f43, Calm",
            "default": "Important, Calm",
            "on_change": groups_changed,
        },
        "sortBy": {
            "type": "select",
            "label": "Order in a group",
            "description": "Which DM comes first",
            "default": "recent",
            "options": [("recent", "Newest message"), ("added", "The order you added them")],
            "on_change": lambda _v: refresh(),
        },
    },
)


def on_dispatch(event, data):
    if event == "READY":
        # only this account's: the shared view may still know another one's DMs
        ids = {str(c.get("id")) for c in data.get("private_channels") or []}
        refresh([c for c in oncord_guilds.private_channels() if c["id"] in ids])
    elif event == "CHANNEL_CREATE" and data.get("type") == DM and my_id():
        with lock:
            new = learn([data])
        menu_update("user", *new)
    return False


def on_switch(on):
    if on:
        refresh(oncord_guilds.private_channels())


load_seen()
show_entries()
user_menu(NAME, "remove", "Remove from DM Group", remove, when=lambda uid: group_of(uid) is not None)
