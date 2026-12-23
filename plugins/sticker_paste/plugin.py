# SPDX-License-Identifier: GPL-3.0-or-later
"""Holds a sticker you pick until your next message in that channel.
Phoenix's picker sends right away, so a send with only sticker_ids is answered here, with a note only you
see. Held stickers are forgotten after HOLD_FOR."""

import time

import settings_store
from oncord_api import SEND_MESSAGE, block, json_body, local_message, send_event, set_json_body

NAME = "StickerPaste"
DESCRIPTION = "Puts the sticker you pick in the chat bar instead of sending it"
CATEGORY = "Chat"
RESTART_NEEDED = False

MAX_STICKERS = 3
HOLD_FOR = 180  # seconds
held = {}  # channel id -> ([sticker ids], when they were picked)


@settings_store.on_change
def forget_when_off(data):
    if not data.get("plugins", {}).get(NAME):
        held.clear()


def sticker_only(body):
    return (
        isinstance(body.get("sticker_ids"), list)
        and body["sticker_ids"]
        and not (body.get("content") or "").strip()
        and not body.get("attachments")
        and body.get("poll") is None
    )


def on_request(req):
    m = SEND_MESSAGE.match(req.oncord_path)
    if req.method != "POST" or not m or getattr(req, "oncord_greet", False):
        return None
    cid = m.group(1)
    body = json_body(req)
    if not isinstance(body, dict):  # files sent as form data: left alone, the stickers stay held
        return None
    if sticker_only(body):
        held[cid] = [str(s) for s in body["sticker_ids"]][:MAX_STICKERS], time.monotonic()
        text = f"Sticker held: it will be sent with your next message here in the next {HOLD_FOR // 60} minutes."
        msg = local_message(cid, text, body.get("nonce"))
        send_event("MESSAGE_CREATE", msg)
        return block(200, msg)
    if cid in held and ((body.get("content") or "").strip() or body.get("attachments")):
        stickers = [str(s) for s in body.get("sticker_ids") or []]
        waiting, picked = held.pop(cid)
        if time.monotonic() - picked > HOLD_FOR:
            return None
        for s in waiting:
            if s not in stickers:
                stickers.append(s)
        body["sticker_ids"] = stickers[:MAX_STICKERS]
        set_json_body(req, body)
    return None
