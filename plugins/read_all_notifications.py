from oncord_api import api, send_event, walk
import oncord_dm

NAME = "ReadAllNotifications"
DESCRIPTION = "Mark everything as read with one command (`readall now`)"
ENABLED_BY_DEFAULT = False

newest = {}
read = {}


def sid(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return 0


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event in ("READY", "GUILD_CREATE", "CHANNEL_CREATE", "THREAD_CREATE", "READY_SUPPLEMENTAL"):
        def channel(d):
            if "type" in d and d.get("id") and d.get("last_message_id"):
                newest[d["id"]] = d["last_message_id"]
        walk(data.get("guilds", data) if event == "READY" else data, channel)
        for c in data.get("private_channels") or []:
            if isinstance(c, dict) and c.get("last_message_id"):
                newest[c["id"]] = c["last_message_id"]
        rs = data.get("read_state")
        entries = rs.get("entries") if isinstance(rs, dict) else rs
        for e in entries or []:
            if isinstance(e, dict) and e.get("id") and e.get("read_state_type", 0) == 0:
                read[e["id"]] = e.get("last_message_id") or "0"
    elif event == "MESSAGE_CREATE" and data.get("channel_id") and data.get("id"):
        newest[data["channel_id"]] = data["id"]
        if (data.get("author") or {}).get("id") == oncord_dm.me.get("id"):
            read[data["channel_id"]] = data["id"]
    elif event == "MESSAGE_ACK" and data.get("channel_id"):
        read[data["channel_id"]] = data.get("message_id") or "0"
    return False


def unread():
    return [(c, m) for c, m in newest.items()
            if c != oncord_dm.CHANNEL_ID and sid(m) > sid(read.get(c, "0"))]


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
