# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts DMs into named groups at the top of the DM list. docs/native-ipc.md has the format of native-pin-dms.txt. A
person's menu only knows the person, and READY can leave out DMs, so pin-dms.json keeps their channels."""

import json
import re
import threading

import oncord_guilds
import paths
from files import write_atomic
from oncord_api import (
    config,
    data_dir,
    define_settings,
    group_menu,
    id_number,
    menu_update,
    my_id,
    remove_entries,
    save_config,
    user_menu,
)

NAME = "PinDMs"
LABEL = "Pin DMs"
DESCRIPTION = "Sorts DMs into groups with a title, at the top of the DM list"
CATEGORY = "Chat"
HOW = "Right-click a DM or group chat, then oncord"
RESTART_NEEDED = False
NATIVE = True
EVENTS = ("READY", "CHANNEL_CREATE")

DM = 1
MAX_GROUPS = 8  # menu_entries.h draws at most ME_MAX of all plugins' entries together
NAME_LENGTH = 32
OTHERS, OTHERS_NUMBER = "", 16  # the DMs in no group: the name in the settings and the number in the file (native.c)
COLOUR = re.compile(r"\s*#([0-9a-fA-F]{6})$")
NATIVE_FILE = paths.config_dir() / "native-pin-dms.txt"
SEEN_FILE = data_dir() / "pin-dms.json"
UNKNOWN = {
    "user": "oncord hasn't seen your DM with this person yet. Restart Discord and try again.",
    "group": "oncord doesn't know your account yet. Restart Discord and try again.",
}

lock = threading.RLock()
seen = {}  # account id -> {person's id: their DM's channel id}
named = []  # at the last look, to notice a renamed group
shown = []  # in the menu entries


def groups():
    """[(name, "rrggbb" or None)]: no empty names, each name once."""
    out = {}
    for part in str(SETTINGS.store.groups).split(","):
        text = " ".join(part.split())
        m = COLOUR.search(text)
        name = (text[: m.start()] if m else text).strip()[:NAME_LENGTH].strip()
        if name and name not in out:
            out[name] = m.group(1).lower() if m else None
    return list(out.items())[:MAX_GROUPS]


def members():
    """{person's id, or a group chat's channel id: [group's name, channel id]} of this account, in the order added."""
    got = (config(NAME).get("members") or {}).get(str(my_id()))
    if not isinstance(got, dict):
        return {}
    return {u: list(m) for u, m in got.items() if isinstance(m, list) and len(m) == 2}


def save_members(new):
    cfg = dict(config(NAME))
    cfg["members"] = {**(cfg.get("members") or {}), str(my_id()): new}
    save_config(NAME, cfg)


def group_of(key):
    """None also when that group isn't in the setting any more."""
    got = members().get(str(key))
    return got[0] if got and got[0] in dict(groups()) else None


def dms():
    return seen.setdefault(str(my_id()), {})


def learn(channels):
    """Returns the people that are new."""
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
    """Not before the account is known: the last file stays till then."""
    if not my_id():
        return
    names = groups()
    number = {name: i for i, (name, _colour) in enumerate(names)}
    folded = config(NAME).get("folded") or []
    lines = [
        f"{'>' if name in folded else '#'}{i}\t{colour or '-'}\t{name}\n" for i, (name, colour) in enumerate(names)
    ]
    if SETTINGS.store.canCollapseDmSection:
        lines.append(f"{'>' if OTHERS in folded else '#'}{OTHERS_NUMBER}\t-\tOther\n")
    own_order = SETTINGS.store.sortBy == "added"
    for place, (group, cid) in enumerate(members().values(), 1):
        if group in number and id_number(cid):
            lines.append(f"{cid}\t{number[group]}\t{place if own_order else 0}\n")
    try:
        write_atomic(NATIVE_FILE, "".join(lines))
    except OSError:
        pass


def on_command(args):
    """ "fold Calm" or "open Calm", without a name for the DMs in no group."""
    what, _, name = args.partition(" ")
    with lock:
        titles = [OTHERS, *dict(groups())]
        if what not in ("fold", "open") or name not in titles:
            return
        cfg = dict(config(NAME))
        # those of groups taken out of the setting are forgotten here
        folded = [n for n in cfg.get("folded") or [] if n in titles and n != name]
        cfg["folded"] = folded + [name] * (what == "fold")
        save_config(NAME, cfg)
        write()


def channel_of(menu, key):
    """None if it isn't known."""
    if not my_id():
        return None
    return key if menu == "group" else dms().get(key)


def put(key, cid, group):
    """None takes the chat out of its group."""
    now = members()
    now.pop(key, None)  # to the end, for the order they were added in
    if group:
        now[key] = [group, cid]
    save_members(now)
    write()


def add(menu, index):
    def clicked(key, *_server):
        with lock:
            names, cid = groups(), channel_of(menu, key)
            if index >= len(names) or not cid:
                return UNKNOWN[menu]
            put(key, cid, names[index][0])
        menu_update(menu, key)
        return None

    return clicked


def every_member():
    """[(key, group's name, channel id)] of every account."""
    accounts = (config(NAME).get("members") or {}).values()
    return [
        (key, *m)
        for a in accounts
        if isinstance(a, dict)
        for key, m in a.items()
        if isinstance(m, list) and len(m) == 2
    ]


def new_name():
    """A group taken out of the setting still has its DMs, so its name isn't free."""
    taken = {name for name, _colour in groups()} | {group for _key, group, _cid in every_member()}
    n = 1
    while f"Group {n}" in taken:
        n += 1
    return f"Group {n}"


def add_to_new(menu):
    def clicked(key, *_server):
        with lock:
            cid = channel_of(menu, key)
            if not cid:
                return UNKNOWN[menu]
            if len(groups()) >= MAX_GROUPS:
                return f"There can't be more than {MAX_GROUPS} groups."
            name = new_name()
            before = SETTINGS.store.groups.strip(" ,")
            SETTINGS.set("groups", f"{before}, {name}" if before else name)
            put(key, cid, name)
        menu_update(menu, key)
        return f"Added to {name}. You can rename it in the settings of Pin DMs."

    return clicked


def remove(menu):
    def clicked(key, *_server):
        with lock:
            if key in members():
                put(key, None, None)
        menu_update(menu, key)

    return clicked


def can_add(menu, index):
    def when(key):
        names = groups()
        return index < len(names) and bool(channel_of(menu, key)) and group_of(key) != names[index][0]

    return when


def make_entries():
    """All are made again when the groups change, so they stay in this order."""
    shown[:] = [name for name, _colour in groups()]
    for menu, entry in (("user", user_menu), ("group", group_menu)):
        chat = menu == "group"  # oncord needn't have seen it: only what's known to be wrong is hidden
        remove_entries(menu, NAME)
        for i, name in enumerate(shown):
            entry(NAME, f"add{i}", f"Add to {name}", add(menu, i), when=can_add(menu, i), shown_unknown=chat)
        if len(shown) < MAX_GROUPS:
            has_dm = None if chat else lambda uid: bool(channel_of("user", uid))
            entry(NAME, "new", "Add to New DM Group", add_to_new(menu), when=has_dm)
        entry(NAME, "remove", "Remove from DM Group", remove(menu), when=lambda key: group_of(key) is not None)


def show_entries():
    """For the chats of every account: another one's answers may still be there."""
    with lock:
        if shown != [name for name, _colour in groups()]:
            make_entries()
        if not my_id():
            return
        chats = {key for key, _group, cid in every_member() if key == cid}
        people = {uid for known in seen.values() for uid in known} | {key for key, _g, _c in every_member()}
    menu_update("user", *(people - chats))
    menu_update("group", *chats)


def refresh(channels=()):
    with lock:
        named[:] = [name for name, _colour in groups()]
        if my_id():
            learn(channels)
        write()
    show_entries()


def groups_changed(_value):
    """Keeps a group's DMs when only its name changed, and those of a name taken out, for when it is back."""
    with lock:
        now = [name for name, _colour in groups()]
        renamed = [(a, b) for a, b in zip(named, now, strict=False) if a != b] if len(named) == len(now) else []
        if my_id() and len(renamed) == 1 and renamed[0][1] not in named:
            old, new = renamed[0]
            save_members({u: [new if g == old else g, c] for u, (g, c) in members().items()})
            cfg = dict(config(NAME))
            cfg["folded"] = [new if name == old else name for name in cfg.get("folded") or []]
            save_config(NAME, cfg)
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
        "canCollapseDmSection": {
            "type": "bool",
            "label": "Fold the other DMs too",
            "description": "Makes the title over the DMs in no group one you can click",
            "default": False,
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
make_entries()
