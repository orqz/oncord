# SPDX-License-Identifier: GPL-3.0-or-later
"""Changes the sticker the wave button sends.
A greeting (POST /channels/{id}/greet) can only have one sticker, so several go as a normal reply instead."""

from oncord_api import define_settings, json_body, set_json_body

NAME = "GreetStickerPicker"
DESCRIPTION = "Sends the welcome sticker you chose instead of a random one"
SETUP = "pick a sticker in its settings"
CATEGORY = "Chat"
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
            "description": "Which welcome sticker is sent",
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
        req.oncord_greet = True  # StickerPaste leaves it alone
        set_json_body(req, msg)
        return None
    if stickers != body["sticker_ids"]:
        body["sticker_ids"] = stickers
        set_json_body(req, body)
    return None
