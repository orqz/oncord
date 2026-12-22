# SPDX-License-Identifier: GPL-3.0-or-later

from datetime import UTC, datetime

from account import me
from oncord_api import EPHEMERAL, OpenedChannel, new_id, send_event

NAME = "PreviewMessage"
DESCRIPTION = "Shows you how a message will look before you send it"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
WAITING = True
RESTART_NEEDED = False

opened = OpenedChannel(typing=True)
guild_of = {}
seq = {"n": 0}


def on_request(req):
    opened.note(req)


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "MESSAGE_CREATE" and data.get("guild_id") and data.get("channel_id"):
        guild_of[str(data["channel_id"])] = str(data["guild_id"])
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE") and data.get("guild_id") and data.get("id"):
        guild_of[str(data["id"])] = str(data["guild_id"])
    elif event == "GUILD_CREATE":
        for c in data.get("channels") or []:
            if isinstance(c, dict) and c.get("id"):
                guild_of[str(c["id"])] = str(data.get("id"))
    return False


def snowflake():
    seq["n"] = (seq["n"] + 1) % 4096
    return new_id(seq["n"])


def on_command(args):
    text = (args or "").strip()
    if not text:
        return "Use: preview <message>. It shows in the channel you opened last; nothing is sent."
    cid = opened.id
    if not cid:
        return "Open the channel you want to preview in first."
    msg = {
        "id": snowflake(),
        "channel_id": cid,
        "type": 0,
        "flags": EPHEMERAL,
        "content": text,
        "author": dict(me),
        "tts": False,
        "pinned": False,
        "mention_everyone": False,
        "mentions": [],
        "mention_roles": [],
        "attachments": [],
        "embeds": [],
        "components": [],
        "timestamp": datetime.now(UTC).isoformat(),
        "edited_timestamp": None,
        "nonce": None,
    }
    if guild_of.get(cid):
        msg["guild_id"] = guild_of[cid]
    send_event("MESSAGE_CREATE", msg)
    return f"Preview shown in <#{cid}> (only you see it, nothing was sent)."
