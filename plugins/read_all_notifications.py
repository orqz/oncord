from oncord_api import api, define_settings, send_event
import oncord_dm

NAME = "ReadAllNotifications"
DESCRIPTION = "Read all server notifications with a single button click!"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(NAME, {
    "includeDMs": {"type": "bool", "label": "Include DMs",
                   "description": "Also mark DMs and group DMs as read (oncord extra)", "default": False},
})

THREAD_TYPES = (10, 11, 12)
CATEGORY = 4

newest = {}
read = {}
kind = {}
guild_of = {}  # channel id -> guild id


def sid(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return 0


def note_channel(c, k, g=None):
    if not isinstance(c, dict) or not c.get("id"):
        return
    if c.get("type") == CATEGORY:
        return
    if c.get("type") in THREAD_TYPES:
        meta = c.get("thread_metadata") or {}
        if meta.get("archived"):
            forget(c["id"])
            return
        k = "thread"
    kind[c["id"]] = k
    if g or c.get("guild_id"):
        guild_of[c["id"]] = g or c.get("guild_id")
    if c.get("last_message_id"):
        newest[c["id"]] = c["last_message_id"]


def forget(cid):
    for d in (newest, read, kind, guild_of):
        d.pop(cid, None)


def joined(thread):
    """Is this a thread you're in? (READY's guild threads are only yours.)"""
    me = oncord_dm.me.get("id")
    return bool(thread.get("member")) or (me is not None and thread.get("owner_id") == me)


def note_guild(guild, from_ready=False):
    if not isinstance(guild, dict) or not guild.get("id"):
        return
    g = guild["id"]
    for c in guild.get("channels") or []:
        note_channel(c, "guild", g)
    for t in guild.get("threads") or []:
        if from_ready or joined(t):
            note_channel(t, "thread", g)


def note_read_states(rs):
    entries = rs.get("entries") if isinstance(rs, dict) else rs
    for e in entries or []:
        if isinstance(e, dict) and e.get("id") and e.get("read_state_type", 0) == 0:
            read[e["id"]] = e.get("last_message_id") or "0"


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        for guild in data.get("guilds") or []:
            note_guild(guild, from_ready=True)
        for c in data.get("private_channels") or []:
            note_channel(c, "dm")
        note_read_states(data.get("read_state"))
    elif event == "READY_SUPPLEMENTAL":
        note_read_states(data.get("read_state"))
    elif event == "GUILD_CREATE":
        note_guild(data)
    elif event == "GUILD_DELETE" and data.get("id"):
        for c in [c for c, g in guild_of.items() if g == data["id"]]:
            forget(c)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE"):
        note_channel(data, "guild" if data.get("guild_id") else "dm")
    elif event == "CHANNEL_DELETE" and data.get("id"):
        forget(data["id"])
    elif event in ("THREAD_CREATE", "THREAD_UPDATE"):
        if data.get("id") in kind or joined(data):
            note_channel(data, "thread")
    elif event == "THREAD_DELETE" and data.get("id"):
        forget(data["id"])
    elif event == "THREAD_LIST_SYNC":
        mine = {m.get("id") for m in data.get("members") or [] if isinstance(m, dict)}
        for t in data.get("threads") or []:
            if isinstance(t, dict) and (t.get("id") in mine or joined(t)):
                note_channel(t, "thread", data.get("guild_id"))
    elif event == "THREAD_MEMBER_UPDATE" and data.get("id"):
        if data["id"] not in kind:
            kind[data["id"]] = "thread"
            if data.get("guild_id"):
                guild_of[data["id"]] = data["guild_id"]
    elif event == "THREAD_MEMBERS_UPDATE" and data.get("id"):
        if oncord_dm.me.get("id") in (data.get("removed_member_ids") or []):
            forget(data["id"])
    elif event == "MESSAGE_CREATE" and data.get("channel_id") and data.get("id"):
        c = data["channel_id"]
        newest[c] = data["id"]
        if c not in kind and not data.get("guild_id"):
            kind[c] = "dm"
        if (data.get("author") or {}).get("id") == oncord_dm.me.get("id"):
            read[c] = data["id"]
    elif event == "MESSAGE_ACK" and data.get("channel_id"):
        read[data["channel_id"]] = data.get("message_id") or "0"
    return False


def unread():
    kinds = ("guild", "thread", "dm") if SETTINGS.store.includeDMs else ("guild", "thread")
    return [(c, m) for c, m in newest.items()
            if c != oncord_dm.CHANNEL_ID and kind.get(c) in kinds and sid(m) > sid(read.get(c, "0"))]


def on_command(args):
    if args.strip().lower() not in ("now", "all"):
        return None
    todo = unread()
    if not todo:
        return "Nothing unread."
    done = 0
    for i in range(0, len(todo), 100):
        batch = todo[i:i + 100]
        status, _ = api("POST", "/read-states/ack-bulk", {"read_states": [
            {"channel_id": c, "message_id": m, "read_state_type": 0} for c, m in batch]})
        if not 200 <= status < 300:
            return "Discord said no ({}) after {} channels.".format(status or "no answer", done)
        for c, m in batch:
            read[c] = m
            send_event("MESSAGE_ACK", {"channel_id": c, "message_id": m, "version": 0,
                                       "mention_count": 0, "flags": 0})
        done += len(batch)
    return "Marked {} channel{} as read.".format(done, "" if done == 1 else "s")
