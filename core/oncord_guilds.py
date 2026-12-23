# SPDX-License-Identifier: GPL-3.0-or-later
"""A shared view of your servers, channels, roles and voice states, built from gateway events.

READY is partial: Phoenix caches servers, so it only has `partial_updates` and `channel_updates`; the rest comes in
pieces. The functions under "reading" return copies and are safe from any thread. ask=True asks Discord for what is
unknown, at most once a minute per thing. That blocks: never use it on the gateway thread.
"""

import threading
import time

import oncord_api
from discord_data import OBFUSCATED

THREAD_TYPES = (10, 11, 12)
ADMINISTRATOR = 1 << 3
ASK_AGAIN = 60.0  # seconds before the same thing is asked for again

_lock = threading.RLock()
guilds = {}  # guild id -> {"id", "name", "owner_id", "default_notifications", "roles": {role id: role},
#                              "unavailable", "channels_known", "roles_known"}
channels = {}  # channel id -> {"id", "type", "name", "guild_id", "parent_id", "last_message_id",
#                                "owner_id", "archived", "hidden" (you can't open it), "recipients": [user]}
my_roles = {}  # guild id -> {role id}, from your own member entry
voice = {}  # user id -> (guild id, or None for a DM call, channel id)
voice_off = {}  # user id -> "deaf" or "muted", also after they left
me = {"id": None}
role_homes = {}  # role id -> guild id
gone = set()  # servers you left or lost: late events for them are ignored
_asked = {}  # what was asked for -> monotonic time


def reset():
    with _lock:
        guilds.clear()
        channels.clear()
        my_roles.clear()
        voice.clear()
        voice_off.clear()
        role_homes.clear()
        gone.clear()
        _asked.clear()
        me["id"] = None


def _id(x):
    return str(x) if x not in (None, "") else None


def _user(u):
    return {k: u.get(k) for k in ("id", "username", "global_name", "discriminator") if k in u}


def _guild_entry(gid):
    return guilds.setdefault(
        gid,
        {
            "id": gid,
            "name": None,
            "owner_id": None,
            "default_notifications": None,
            "features": None,
            "premium_tier": None,
            "roles": {},
            "unavailable": False,
            "channels_known": False,
            "roles_known": False,
        },
    )


def _channel(c, gid=None, users=None):
    if not isinstance(c, dict) or not _id(c.get("id")):
        return
    cid = _id(c["id"])
    old = channels.get(cid) or {
        "id": cid,
        "type": None,
        "name": None,
        "guild_id": None,
        "parent_id": None,
        "last_message_id": None,
        "owner_id": None,
        "archived": False,
        "hidden": False,
        "recipients": [],
    }
    new = dict(old)
    for key in ("type", "name", "parent_id", "last_message_id", "owner_id"):
        if c.get(key) is not None:
            new[key] = _id(c[key]) if key.endswith("_id") else c[key]
    new["guild_id"] = _id(c.get("guild_id")) or gid or old["guild_id"]
    if isinstance(c.get("flags"), int):
        new["hidden"] = bool(c["flags"] & OBFUSCATED)
    meta = c.get("thread_metadata")
    if isinstance(meta, dict) and "archived" in meta:
        new["archived"] = bool(meta["archived"])
    people = [_user(u) for u in c.get("recipients") or [] if isinstance(u, dict)]
    people += [_user(users[str(i)]) for i in c.get("recipient_ids") or [] if users and str(i) in users]
    if people:
        new["recipients"] = people
    channels[cid] = new


def _drop_channel(cid):
    channels.pop(_id(cid), None)


def _role(gid, r):
    if isinstance(r, dict) and _id(r.get("id")):
        _guild_entry(gid)["roles"][_id(r["id"])] = {
            k: r.get(k) for k in ("id", "name", "color", "position", "permissions", "icon", "unicode_emoji", "colors")
        }
        role_homes[_id(r["id"])] = gid


def _homes(gid, role_ids):
    """Note which server these roles belong to; nothing else about them is known."""
    gid = _id(gid)
    if gid and gid not in gone and isinstance(role_ids, list):
        for rid in role_ids[:250]:
            if _id(rid) and _id(rid) != gid:  # @everyone has the server's own id
                role_homes[_id(rid)] = gid


def _guild(g):
    """A server object, full or partial (only what changed since Phoenix's copy)."""
    if not isinstance(g, dict) or not _id(g.get("id")):
        return
    gid = _id(g["id"])
    gone.discard(gid)
    info = _guild_entry(gid)
    info["unavailable"] = bool(g.get("unavailable"))
    props = g.get("properties") if isinstance(g.get("properties"), dict) else g
    if props.get("name"):
        info["name"] = props["name"]
    if "icon" in props:
        info["icon"] = props["icon"]
    if g.get("joined_at"):
        info["joined_at"] = g["joined_at"]
    if _id(props.get("owner_id")):
        info["owner_id"] = _id(props["owner_id"])
    if props.get("default_message_notifications") is not None:
        info["default_notifications"] = props["default_message_notifications"]
    if isinstance(props.get("features"), list):
        info["features"] = props["features"]
    if props.get("premium_tier") is not None:
        info["premium_tier"] = props["premium_tier"]
    if isinstance(g.get("channels"), list):  # the full list: forget what's not in it
        for cid in [c for c, ch in channels.items() if ch["guild_id"] == gid and ch["type"] not in THREAD_TYPES]:
            del channels[cid]
        info["channels_known"] = True
        for c in g["channels"]:
            _channel(c, gid)
    if isinstance(g.get("roles"), list):
        info["roles"] = {}
        info["roles_known"] = True
        for r in g["roles"]:
            _role(gid, r)
    for t in g.get("threads") or []:
        _channel(t, gid)
    changes = g.get("partial_updates") if isinstance(g.get("partial_updates"), dict) else {}
    for c in changes.get("channels") or []:
        _channel(c, gid)
    for cid in changes.get("deleted_channel_ids") or []:
        _drop_channel(cid)
    for r in changes.get("roles") or []:
        _role(gid, r)
    for rid in changes.get("deleted_role_ids") or []:
        info["roles"].pop(_id(rid), None)
    # [{"id", "last_message_id", ...}]
    updates = g.get("channel_updates")
    for c in updates if isinstance(updates, list) else []:
        _channel(c, gid)
    if isinstance(g.get("voice_states"), list):  # the full list
        _voice_list(gid, g["voice_states"])


def _voice(vs, gid=None):
    if not isinstance(vs, dict) or not _id(vs.get("user_id")):
        return
    uid = _id(vs["user_id"])
    if vs.get("channel_id"):
        voice[uid] = (_id(vs.get("guild_id")) or gid, _id(vs["channel_id"]))
        voice_off.pop(uid, None)
        if vs.get("deaf") or vs.get("self_deaf"):
            voice_off[uid] = "deaf"
        elif vs.get("mute") or vs.get("self_mute"):
            voice_off[uid] = "muted"
    else:
        voice.pop(uid, None)


def _voice_list(gid, states):
    for uid in [u for u, (g, _c) in voice.items() if g == gid]:
        del voice[uid]
    for vs in states:
        _voice(vs, gid)


def _members(gs, merged):
    """merged_members of READY / READY_SUPPLEMENTAL: one list per server, in the order of gs."""
    for g, members in zip(gs or [], merged or [], strict=False):
        for m in members or []:
            if isinstance(m, dict) and isinstance(g, dict) and _id(m.get("user_id")) == me["id"]:
                my_roles[_id(g.get("id"))] = {str(r) for r in m.get("roles") or []}


def on_dispatch(event, d):
    """Called by core/gateway.py for every event from Discord. Never changes d."""
    if not isinstance(d, dict):
        return
    with _lock:
        _on_dispatch(event, d)


def on_send(op, d):
    """Op 37 names the channels you open and their servers, which READY leaves out when nothing changed
    there."""
    servers = d.get("subscriptions") if op == 37 else None
    if not isinstance(servers, dict):
        return
    with _lock:
        for gid, what in servers.items():
            opened = what.get("channels") if isinstance(what, dict) else None
            if gid not in gone and isinstance(opened, dict):
                for cid in opened:
                    _channel({"id": cid}, _id(gid))


def _on_dispatch(event, d):
    if event == "READY":
        if isinstance(d.get("user"), dict) and d["user"].get("id"):
            me["id"] = str(d["user"]["id"])
        users = {str(u.get("id")): u for u in d.get("users") or [] if isinstance(u, dict)}
        gs = [g for g in d.get("guilds") or [] if isinstance(g, dict) and g.get("id")]
        listed = {str(g["id"]) for g in gs}
        for gid in [g for g in guilds if g not in listed]:  # servers you left while away
            _forget_guild(gid)
        for g in gs:
            _guild(g)
        for c in d.get("private_channels") or []:
            _channel(c, users=users)
        _members(gs, d.get("merged_members"))
    elif event == "READY_SUPPLEMENTAL":
        gs = [g for g in d.get("guilds") or [] if isinstance(g, dict)]
        for g in gs:
            if g.get("id") and isinstance(g.get("voice_states"), list):
                _voice_list(str(g["id"]), g["voice_states"])
        _members(gs, d.get("merged_members"))
    elif event in ("GUILD_CREATE", "GUILD_UPDATE"):
        _guild(d)
    elif event == "GUILD_DELETE" and d.get("id"):
        if d.get("unavailable"):
            _guild_entry(str(d["id"]))["unavailable"] = True  # an outage, not a leave
        else:
            _forget_guild(str(d["id"]))
    elif event in ("GUILD_ROLE_CREATE", "GUILD_ROLE_UPDATE") and d.get("guild_id"):
        _role(str(d["guild_id"]), d.get("role"))
    elif event == "GUILD_ROLE_DELETE" and d.get("guild_id"):
        _guild_entry(str(d["guild_id"]))["roles"].pop(_id(d.get("role_id")), None)
    elif event in ("GUILD_MEMBER_ADD", "GUILD_MEMBER_UPDATE") and d.get("guild_id"):
        _homes(d["guild_id"], d.get("roles"))
        if event == "GUILD_MEMBER_UPDATE" and _id((d.get("user") or {}).get("id")) == me["id"] and me["id"]:
            my_roles[str(d["guild_id"])] = {str(r) for r in d.get("roles") or []}
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE"):
        _channel(d)
    elif event in ("CHANNEL_DELETE", "THREAD_DELETE"):
        _drop_channel(d.get("id"))
    elif event == "THREAD_LIST_SYNC":
        for t in d.get("threads") or []:
            _channel(t, _id(d.get("guild_id")))
    elif event == "CHANNEL_UNREAD_UPDATE":
        for c in d.get("channel_unread_updates") or []:
            _channel(c, _id(d.get("guild_id")))
    elif event in ("PASSIVE_UPDATE_V1", "PASSIVE_UPDATE_V2"):
        gid = _id(d.get("guild_id"))
        for c in (d.get("channels") or []) + (d.get("updated_channels") or []):
            _channel(c, gid)
        if isinstance(d.get("voice_states"), list) and gid:  # V1 sends the full list
            _voice_list(gid, d["voice_states"])
        for vs in d.get("updated_voice_states") or []:
            _voice(vs, gid)
        for uid in d.get("removed_voice_states") or []:
            uid = _id(uid.get("user_id") if isinstance(uid, dict) else uid)
            if uid in voice and voice[uid][0] == gid:
                del voice[uid]
    elif event == "VOICE_STATE_UPDATE":
        _voice(d)
    elif event in ("CALL_CREATE", "CALL_UPDATE"):
        for vs in d.get("voice_states") or []:
            _voice(vs)
    elif event == "CALL_DELETE":
        cid = _id(d.get("channel_id"))
        for uid in [u for u, (g, c) in voice.items() if g is None and c == cid]:
            del voice[uid]
    elif event == "MESSAGE_CREATE" and d.get("channel_id") and d.get("id") and _id(d.get("guild_id")) not in gone:
        _channel({"id": d["channel_id"], "last_message_id": d["id"], "guild_id": d.get("guild_id")})
        if d.get("guild_id"):
            _homes(d["guild_id"], (d.get("member") or {}).get("roles"))
            _homes(d["guild_id"], d.get("mention_roles"))
    elif event == "GUILD_MEMBERS_CHUNK" and d.get("guild_id"):
        for m in (d.get("members") or [])[:1000]:
            if isinstance(m, dict):
                _homes(d["guild_id"], m.get("roles"))


def _forget_guild(gid):
    gone.add(gid)
    guilds.pop(gid, None)
    my_roles.pop(gid, None)
    for cid in [c for c, ch in channels.items() if ch["guild_id"] == gid]:
        del channels[cid]
    for uid in [u for u, (g, _c) in voice.items() if g == gid]:
        del voice[uid]


# asking Discord (only with ask=True)


def _may_ask(key):
    with _lock:
        now = time.monotonic()
        if now - _asked.get(key, -1e9) < ASK_AGAIN:
            return False
        _asked[key] = now
        return True


def _fetch_guild(gid):
    if _may_ask("guild " + gid):
        status, data = oncord_api.api("GET", f"/guilds/{gid}")
        if status == 200 and isinstance(data, dict):
            with _lock:
                _guild(data)


def _fetch_channels(gid):
    if _may_ask("channels " + gid):
        status, data = oncord_api.api("GET", f"/guilds/{gid}/channels")
        if status == 200 and isinstance(data, list):
            with _lock:
                _guild({"id": gid, "channels": data})


def _fetch_channel(cid):
    if _may_ask("channel " + cid):
        status, data = oncord_api.api("GET", f"/channels/{cid}")
        if status == 200 and isinstance(data, dict):
            with _lock:
                _channel(data)


# reading


def _copy_guild(g):
    return dict(g, roles={k: dict(v) for k, v in g["roles"].items()}) if g else None


def guild_ids():
    with _lock:
        return list(guilds)


def guild(gid, ask=False):
    """{"id", "name", "default_notifications", "roles", ...} or None. ask: GET /guilds/<id>."""
    gid = _id(gid)
    if gid is None:
        return None
    with _lock:
        g = guilds.get(gid)
        missing = g is None or not g["name"] or not g["roles_known"]
    if ask and missing:
        _fetch_guild(gid)
    with _lock:
        return _copy_guild(guilds.get(gid))


def guild_name(gid, ask=False):
    """ask: one request for the names of all your servers."""
    gid = _id(gid)
    with _lock:
        name = (guilds.get(gid) or {}).get("name")
    if name:
        return name
    name = oncord_api.guild_names(ask=ask).get(gid)
    if name and name != gid:
        with _lock:
            if gid in guilds and not guilds[gid]["name"]:
                guilds[gid]["name"] = name
        return name
    return None


def roles(gid, ask=False):
    """{role id: {"id", "name", "color", "position", "permissions", "icon", "unicode_emoji", "colors"}}"""
    g = guild(gid, ask=ask)
    return g["roles"] if g else {}


def role_guild(role_id):
    """The id of the server a role belongs to, or None if not seen. Never asks Discord."""
    rid = _id(role_id)
    with _lock:
        if rid in role_homes:
            return role_homes[rid]
        for gid, g in guilds.items():
            if rid in g["roles"]:
                return gid
    return None


def note_roles(gid, role_ids):
    """For a plugin that learned it elsewhere (the member roles in a profile answer)."""
    with _lock:
        _homes(gid, list(role_ids or []))


def member_roles(gid):
    """The ids of your own roles in a server, as a set."""
    with _lock:
        return set(my_roles.get(_id(gid)) or ())


def may(gid, permission):
    """Whether you have a permission (its bit) in the whole server. None: not known, as READY leaves out the roles
    of a server that didn't change."""
    gid = _id(gid)
    with _lock:
        g = guilds.get(gid)
        if g is None or not me["id"]:
            return None
        if g["owner_id"] == me["id"]:
            return True
        mine = my_roles.get(gid)
        known = [g["roles"].get(r) for r in {gid} | (mine or set())]
        for r in known:
            if r and int(r.get("permissions") or 0) & (permission | ADMINISTRATOR):
                return True
        return None if mine is None or g["owner_id"] is None or None in known else False


def channel(cid, ask=False):
    """{"id", "type", "name", "guild_id", "parent_id", "last_message_id", "recipients", ...} or None. ask:
    GET /channels/<id>, also for a server channel without a name so far."""
    cid = _id(cid)
    if cid is None:
        return None
    with _lock:
        c = channels.get(cid)
        missing = c is None or (c["name"] is None and (c["guild_id"] or c["type"] is None))
    if ask and missing:
        _fetch_channel(cid)
    with _lock:
        c = channels.get(cid)
        return dict(c, recipients=list(c["recipients"])) if c else None


def channel_name(cid, ask=False):
    return (channel(cid, ask=ask) or {}).get("name")


def channels_in(gid, ask=False):
    """The channels and threads oncord knows. ask: GET /guilds/<id>/channels if the list hasn't been seen."""
    gid = _id(gid)
    with _lock:
        known = (guilds.get(gid) or {}).get("channels_known")
    if ask and not known:
        _fetch_channels(gid)
    with _lock:
        return [dict(c, recipients=list(c["recipients"])) for c in channels.values() if c["guild_id"] == gid]


def all_channels():
    with _lock:
        return [dict(c, recipients=list(c["recipients"])) for c in channels.values()]


def private_channels():
    """DMs and group DMs (types 1 and 3)."""
    with _lock:
        return [
            dict(c, recipients=list(c["recipients"]))
            for c in channels.values()
            if not c["guild_id"] and c["type"] in (1, 3)
        ]


def voice_of(uid):
    """(server id, or None for a DM call, channel id), or None."""
    with _lock:
        return voice.get(_id(uid))


def voice_marks():
    """{user id: "on", "muted" or "deaf"}: everyone in a voice channel that you can open, or in a DM call"""
    with _lock:
        return {
            uid: voice_off.get(uid, "on")
            for uid, (_gid, cid) in voice.items()
            if not (channels.get(cid) or {}).get("hidden")
        }


def voice_counts():
    """{server id: people in the voice channels that you can open}"""
    counts = {}
    with _lock:
        for gid, cid in voice.values():
            if gid and not (channels.get(cid) or {}).get("hidden"):
                counts[gid] = counts.get(gid, 0) + 1
    return counts


def voice_servers():
    """{user id: server id} of everyone in a server's voice channels."""
    with _lock:
        return {uid: gid for uid, (gid, _channel_id) in voice.items() if gid}
