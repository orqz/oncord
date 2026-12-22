# SPDX-License-Identifier: GPL-3.0-or-later

import re
import time
from datetime import datetime

import oncord_guilds
from oncord_api import api, created_ms, define_settings, guild_names, ids_by_name, server_menu, user_menu, walk, who

NAME = "ShowHiddenThings"
DESCRIPTION = "Shows details that Discord keeps for moderators"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "showTimeouts": {
            "type": "bool",
            "label": "Timeouts",
            "description": "Marks members who are timed out",
            "default": True,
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
servers = {}
ID = re.compile(r"(\d+)")


def epoch(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def note_member(gid, m):
    u = m.get("user")
    if not gid or not isinstance(u, dict) or not u.get("id") or "communication_disabled_until" not in m:
        return
    key = (str(gid), str(u["id"]))
    until = epoch(m.get("communication_disabled_until"))
    if until and until > time.time():
        if key in timeouts or len(timeouts) < MAX_TIMEOUTS:
            timeouts[key] = (until, m.get("nick") or who(u))
    else:
        timeouts.pop(key, None)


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
    inc = g.get("incidents_data", props.get("incidents_data"))
    if "incidents_data" in g or "incidents_data" in props:
        inc = inc or {}
        rec["invites"] = epoch(inc.get("invites_disabled_until"))
        rec["dms"] = epoch(inc.get("dms_disabled_until"))


def scan(node, gid=None):
    def fn(d):
        if isinstance(d.get("user"), dict) and "communication_disabled_until" in d:
            note_member(d.get("guild_id") or gid, d)
        return False

    walk(node, fn)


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
    return False


def when(t):
    return f"<t:{int(t)}:f> (<t:{int(t)}:R>)"


def server_name(gid):
    return servers.get(gid, {}).get("name") or guild_names(ask=False).get(gid) or gid


def list_timeouts():
    now = time.time()
    live = sorted(((k, v) for k, v in timeouts.items() if v[0] > now), key=lambda kv: kv[1][0])
    if not live:
        return "No timed-out members seen."
    return "**Timeouts**\n" + "\n".join(
        f"{name} ({uid}) in {server_name(gid)}: until {when(until)}" for (gid, uid), (until, name) in live[:40]
    )


def learn_servers():
    if all("feature" in servers.get(gid, {}) for gid in oncord_guilds.guild_ids()):
        return
    status, mine = api("GET", "/users/@me/guilds")
    for g in mine if status == 200 and isinstance(mine, list) else []:
        if isinstance(g, dict) and "feature" not in servers.get(str(g.get("id")), {}):
            note_guild(g)


def list_servers():
    learn_servers()
    now = time.time()
    lines = []
    for gid, r in servers.items():
        bits = []
        if r.get("invites") and r["invites"] > now:
            bits.append("invites paused until " + when(r["invites"]))
        elif r.get("feature"):
            bits.append("invites paused")
        if r.get("dms") and r["dms"] > now:
            bits.append("DMs paused until " + when(r["dms"]))
        if bits:
            lines.append(f"{server_name(gid)}: " + ", ".join(bits))
    return "**Paused**\n" + "\n".join(lines) if lines else "No servers with paused invites or DMs seen."


def find_guild(text):
    if text.isdigit():
        return text
    names = {**{g: r.get("name") for g, r in servers.items()}, **guild_names()}
    hits = ids_by_name(names, text)
    return hits[0] if len(hits) == 1 else None


def member_view(rest):
    ids = ID.findall(rest)
    if not ids:
        return "Use: hiddenthings member <server> <user id>"
    uid = ids[-1]
    server_text = rest[: rest.rfind(uid)].replace("<@", "").replace("!", "").strip(" <>")
    gid = find_guild(server_text) if server_text else None
    if not gid:
        return "Which server?"
    return member_facts(gid, uid)


def member_facts(gid, uid):
    status, m = api("GET", f"/guilds/{gid}/members/{uid}")
    if status != 200 or not isinstance(m, dict):
        return f"Couldn't read that member ({status or 'no answer'})."
    note_member(gid, m)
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


def on_command(args):
    a = (args or "").strip()
    kind, _, rest = a.partition(" ")
    kind = kind.lower()
    if kind == "timeouts" and SETTINGS.store.showTimeouts:
        return list_timeouts()
    if kind == "servers" and SETTINGS.store.showInvitesPaused:
        return list_servers()
    if kind == "member" and SETTINGS.store.showModView:
        return member_view(rest)
    if not a:
        parts = [
            f()
            for f, on in (
                (list_timeouts, SETTINGS.store.showTimeouts),
                (list_servers, SETTINGS.store.showInvitesPaused),
            )
            if on
        ]
        return "\n\n".join(parts) or "Everything is switched off in the settings."
    return "Use: hiddenthings [timeouts|servers] · hiddenthings member <server> <user id>"


def menu_mod_view(uid, gid):
    if not SETTINGS.store.showModView:
        return "This is switched off: turn on Member details in Show Hidden Things' settings."
    if not gid:
        return "Open it on someone in a server (the member list or chat there)."
    return member_facts(gid, uid)


def menu_server(gid):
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


user_menu(NAME, "modview", "Show Mod View", menu_mod_view)
server_menu(NAME, "hidden", "Show Hidden Things", menu_server)
