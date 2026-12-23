# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows what Discord keeps from non-moderators, in notices.

Timeouts are communication_disabled_until in any member object; paused invites are a server's incidents_data and its
INVITES_DISABLED feature. Nothing is changed on the way. native.c marks who is timed out in the member list, native.chat.c
in chat.
"""

import threading
import time
from datetime import datetime

import chat_rows
from oncord_api import api, created_ms, define_settings, guild_names, server_menu, user_menu, walk, who

NAME = "ShowHiddenThings"
DESCRIPTION = "Shows details that Discord keeps for moderators"
CATEGORY = "Servers & Members"
HOW = None
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

FILE = chat_rows.ChatFile("hidden-timeouts")  # user id -> the servers they're timed out in


def _marks(_value):
    write_marks()
    mark_chat()


SETTINGS = define_settings(
    NAME,
    {
        "showTimeouts": {
            "type": "bool",
            "label": "Timeouts",
            "description": "Marks members who are timed out",
            "default": True,
            "on_change": _marks,
        },
        "showInvitesPaused": {
            "type": "bool",
            "label": "Paused invites",
            "description": "Tells you when a server has paused its invites",
            "default": True,
        },
        "showModView": {
            "type": "bool",
            "label": "Member details",
            "description": "Shows what moderators see about a member",
            "default": True,
        },
    },
)

MAX_TIMEOUTS = 5000
timeouts = {}  # (guild id, user id) -> (until epoch seconds, name)
# guild id -> {"name", "feature": invites paused for good, "invites", "dms": paused until (epoch seconds)}
servers = {}


def epoch(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


marks_lock = threading.Lock()
marks = {"was": None, "timer": None, "dirty": False}


def write_marks():
    """native.c's file, rewritten only when it changes, and again when the next timeout ends."""
    with marks_lock:
        marks["dirty"] = False
        now, by_user, ends = time.time(), {}, []
        if SETTINGS.store.showTimeouts:
            for (gid, uid), (until, _name) in list(timeouts.items()):
                if until > now:
                    by_user.setdefault(uid, []).append(gid)
                    ends.append(until)
        if marks["timer"]:
            marks["timer"].cancel()
            marks["timer"] = None
        if ends:
            # a wait of at most a day: Discord's longest timeout is four weeks
            marks["timer"] = threading.Timer(min(min(ends) - now + 0.5, 86400), write_marks)
            marks["timer"].daemon = True
            marks["timer"].start()
        lines = {uid: " ".join(gids) for uid, gids in by_user.items()}
        if lines == marks["was"]:
            return
        marks["was"] = lines
        FILE.clear()
        for uid, gids in lines.items():
            FILE.set(uid, gids)
        FILE.write()


def note_member(gid, m):
    u = m.get("user")
    if not gid or not isinstance(u, dict) or not u.get("id") or "communication_disabled_until" not in m:
        return
    key = (str(gid), str(u["id"]))
    until = epoch(m.get("communication_disabled_until"))
    if until and until > time.time():
        if key in timeouts or len(timeouts) < MAX_TIMEOUTS:
            timeouts[key] = (until, m.get("nick") or who(u))
            marks["dirty"] = True
    elif timeouts.pop(key, None):
        marks["dirty"] = True


def note_guild(g):
    gid = g.get("id")
    if not gid:
        return
    props = g.get("properties") if isinstance(g.get("properties"), dict) else g
    rec = servers.setdefault(str(gid), {})
    if props.get("name"):
        rec["name"] = props["name"]
    if "features" in props:
        rec["feature"] = "INVITES_DISABLED" in (props.get("features") or [])
    if "incidents_data" in g or "incidents_data" in props:
        inc = g.get("incidents_data", props.get("incidents_data")) or {}
        rec["invites"] = epoch(inc.get("invites_disabled_until"))
        rec["dms"] = epoch(inc.get("dms_disabled_until"))


def scan(node, gid=None):
    def fn(d):
        if isinstance(d.get("user"), dict) and "communication_disabled_until" in d:
            note_member(d.get("guild_id") or gid, d)
        return False

    walk(node, fn)


CHAT_EVENTS = chat_rows.MESSAGES + ("GUILD_MEMBER_UPDATE", "GUILD_MEMBERS_CHUNK", "GUILD_MEMBER_LIST_UPDATE")


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event in ("GUILD_CREATE", "GUILD_UPDATE"):
        note_guild(data)
        scan(data, data.get("id"))
    elif event == "READY":
        for g in data.get("guilds") or []:
            if isinstance(g, dict):
                note_guild(g)
                scan(g, g.get("id"))
    elif event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        m = data.get("member")
        if isinstance(m, dict) and isinstance(data.get("author"), dict):
            note_member(data.get("guild_id"), dict(m, user=data["author"]))
    elif event in ("GUILD_MEMBER_ADD", "GUILD_MEMBER_UPDATE", "GUILD_MEMBERS_CHUNK", "GUILD_MEMBER_LIST_UPDATE"):
        scan(data, data.get("guild_id"))
    if marks["dirty"]:
        write_marks()
    chat_rows.MODEL.on_dispatch(event, data)
    if event in CHAT_EVENTS:
        mark_chat()
    return False


CHAT = chat_rows.ChatFile("hidden-chat")  # message id -> when its author's timeout ends


def mark_chat():
    """native.chat.c's file, for the messages on screen and before Phoenix draws them."""
    now, changed = time.time(), False
    show = SETTINGS.store.showTimeouts
    with chat_rows.lock:
        for m in chat_rows.MODEL.messages.values():
            until = timeouts.get((m.guild, m.author), (0,))[0] if show else 0
            changed |= CHAT.set(m.id, int(until) if until > now else None)
    if changed:
        CHAT.write()


def on_response(req, data):
    if chat_rows.MODEL.on_response(req, data):
        for msg in data:
            if isinstance(msg.get("member"), dict) and isinstance(msg.get("author"), dict):
                m = chat_rows.MODEL.get(msg.get("id"))
                note_member(m and m.guild, dict(msg["member"], user=msg["author"]))
        if marks["dirty"]:
            write_marks()
        mark_chat()
    return False


def when(t):
    return f"<t:{int(t)}:f> (<t:{int(t)}:R>)"


def server_name(gid):
    return servers.get(gid, {}).get("name") or guild_names(ask=False).get(gid) or gid


def member_facts(gid, uid):
    status, m = api("GET", f"/guilds/{gid}/members/{uid}")
    if status != 200 or not isinstance(m, dict):
        return f"Couldn't read that member ({status or 'no answer'})."
    note_member(gid, m)
    if marks["dirty"]:
        write_marks()
    lines = [f"**{m.get('nick') or who(m.get('user'))}** in {server_name(gid)}"]
    joined = epoch(m.get("joined_at"))
    if joined:
        lines.append("Joined: " + when(joined))
    made = created_ms(uid) / 1000
    lines.append("Account created: " + when(made))
    if m.get("premium_since"):
        lines.append("Boosting since: " + when(epoch(m["premium_since"])))
    until = epoch(m.get("communication_disabled_until"))
    lines.append("Timed out until " + when(until) if until and until > time.time() else "No timeout")
    if m.get("pending"):
        lines.append("Hasn't passed membership screening")
    flags = m.get("flags") or 0
    for bit, label in (
        (1, "Rejoined"),
        (2, "Completed onboarding"),
        (8, "Started onboarding"),
        (1 << 4, "Guest"),
        (1 << 6, "Flagged by AutoMod (username)"),
        (1 << 7, "Bypasses verification"),
    ):
        if flags & bit:
            lines.append(label)
    lines.append("Roles: " + (" ".join(f"<@&{r}>" for r in m.get("roles") or []) or "none"))
    return "\n".join(lines)


def menu_mod_view(uid, gid):
    if not SETTINGS.store.showModView:
        return "This is switched off: turn on Member details in Show Hidden Things' settings."
    if not gid:
        return "Open it on someone in a server (the member list or chat there)."
    return member_facts(gid, uid)


def menu_server(gid):
    # READY leaves out servers that didn't change since Phoenix's cached copy
    if SETTINGS.store.showInvitesPaused and "feature" not in servers.get(gid, {}):
        status, g = api("GET", f"/guilds/{gid}")
        if status == 200 and isinstance(g, dict):
            note_guild(g)
    now = time.time()
    lines = [f"**{server_name(gid)}**"]
    r = servers.get(gid, {})
    if SETTINGS.store.showInvitesPaused:
        if r.get("invites") and r["invites"] > now:
            lines.append("Invites paused until " + when(r["invites"]))
        elif r.get("feature"):
            lines.append("Invites paused")
        if r.get("dms") and r["dms"] > now:
            lines.append("DMs paused until " + when(r["dms"]))
    if SETTINGS.store.showTimeouts:
        live = sorted(((u, v) for (g, u), v in timeouts.items() if g == gid and v[0] > now), key=lambda kv: kv[1][0])
        lines += [f"{name} ({uid}) timed out until {when(until)}" for uid, (until, name) in live[:30]]
    return "\n".join(lines) if len(lines) > 1 else f"Nothing hidden seen in {server_name(gid)}."


write_marks()
user_menu(NAME, "modview", "Show Mod View", menu_mod_view)
server_menu(NAME, "hidden", "Show Hidden Things", menu_server)
