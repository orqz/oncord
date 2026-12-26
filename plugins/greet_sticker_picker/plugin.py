# SPDX-License-Identifier: GPL-3.0-or-later
"""Greets someone with the sticker you pick in the menu of their welcome message. A greeting (POST
/channels/{id}/greet) can only have one sticker, so several go as a normal reply."""

import oncord_guilds
from oncord_api import (
    Recent,
    api,
    define_settings,
    json_body,
    menu_update,
    message_menu,
    messages_in,
    set_json_body,
    someone_else,
)

NAME = "GreetStickerPicker"
DESCRIPTION = "Lets you pick the sticker that welcomes someone"
CATEGORY = "Chat"
HOW = "Right-click a welcome message, then Greet"
RESTART_NEEDED = False

STICKERS = [
    ("wumpus", "749054660769218631", "Wumpus, waving"),
    ("nelly", "751606379340365864", "Nelly, peeking out"),
    ("clyde", "754108890559283200", "Clyde, waving"),
    ("choco", "781291131828699156", "Choco waves in greeting"),
    ("doggo", "816087792291282944", "Doggo spins and greets you"),
    ("peach", "819128604311027752", "Peach raising her arms in distress"),
]
IDS = {n: i for n, i, _ in STICKERS}

SETTINGS = define_settings(
    NAME,
    {
        "sticker": {
            "type": "select",
            "label": "Sticker",
            "description": "Which one the wave button under a welcome message sends",
            "default": "client",
            "options": [("client", "Client's pick")] + [(n, d) for n, _, d in STICKERS],
        },
        "unholyMultiGreetEnabled": {
            "type": "bool",
            "label": "Send several stickers",
            "description": "Sends up to three welcome stickers in one message",
            "default": False,
        },
        "multiGreetChoices": {
            "type": "string",
            "label": "Several stickers",
            "description": "The names of up to three stickers, separated by commas",
            "default": "",
        },
    },
)


def multi_choices():
    names = [p.strip().lower() for p in SETTINGS.store.multiGreetChoices.split(",")]
    return [IDS[n] for n in names if n in IDS][:3]


def channel_of(req):
    parts = req.oncord_path.strip("/").split("/")
    if (
        req.method == "POST"
        and len(parts) == 3
        and parts[0] == "channels"
        and parts[2] == "greet"
        and parts[1].isdigit()
    ):
        return parts[1]
    return None


def on_request(req):
    cid = channel_of(req)
    if not cid:
        return None
    body = json_body(req)
    if not isinstance(body, dict) or not body.get("sticker_ids"):
        return None
    stickers = list(body["sticker_ids"])
    chosen = SETTINGS.store.sticker
    if chosen in IDS:
        stickers = [IDS[chosen]]
    multi = multi_choices() if SETTINGS.store.unholyMultiGreetEnabled else []
    if multi:
        stickers = multi
    if len(stickers) > 1:
        msg = {"content": "", "tts": False, "sticker_ids": stickers}
        for k in ("message_reference", "allowed_mentions", "nonce"):
            if body.get(k) is not None:
                msg[k] = body[k]
        req.path = req.path.replace(f"/channels/{cid}/greet", f"/channels/{cid}/messages", 1)
        req.oncord_path = f"/channels/{cid}/messages"
        set_json_body(req, msg)
        return None
    if stickers != body["sticker_ids"]:
        body["sticker_ids"] = stickers
        set_json_body(req, body)
    return None


JOINED = 7  # message type
NO_GREETINGS = 1 << 3  # system_channel_flags: no wave button
welcomes = Recent(2000)  # message id -> server id
quiet = set()  # servers without the button


def note_server(g):
    props = g.get("properties") if isinstance(g.get("properties"), dict) else g
    if g.get("id") and isinstance(props.get("system_channel_flags"), int):
        (quiet.add if props["system_channel_flags"] & NO_GREETINGS else quiet.discard)(str(g["id"]))


def note_messages(messages):
    for m in messages:
        if m.get("type") == JOINED and someone_else((m.get("author") or {}).get("id")):
            gid = m.get("guild_id") or (oncord_guilds.channel(str(m["channel_id"])) or {}).get("guild_id")
            welcomes[str(m["id"])] = str(gid or "")
            menu_update("message", m["id"])


EVENTS = ("READY", "GUILD_CREATE", "GUILD_UPDATE", "MESSAGE_CREATE")


def on_dispatch(event, data):
    if event not in EVENTS or not isinstance(data, dict):
        return False
    if event == "MESSAGE_CREATE":
        note_messages([data])
    else:
        for g in (data.get("guilds") or []) if event == "READY" else [data]:
            if isinstance(g, dict):
                note_server(g)
    return False


def on_response(req, data):
    note_messages(messages_in(data=data, path=req.oncord_path))
    return False


def can_greet(mid):
    return mid in welcomes and welcomes[mid] not in quiet


def greeter(sticker):
    def greet(cid, mid):
        ref = {"channel_id": cid, "message_id": mid}
        if welcomes.get(mid):
            ref["guild_id"] = welcomes[mid]
        status, data = api("POST", f"/channels/{cid}/greet", {"sticker_ids": [sticker], "message_reference": ref})
        if status in (200, 201, 204):
            return None
        why = data.get("message") if isinstance(data, dict) else None
        return f"Couldn't greet them: {why or f'Discord said {status}' if status else 'no answer from Discord'}."

    return greet


for name, sticker, label in STICKERS:
    message_menu(NAME, name, label, greeter(sticker), icon="Sticker", when=can_greet, submenu="Greet")
