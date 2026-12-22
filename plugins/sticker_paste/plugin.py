# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import SEND_MESSAGE, block, json_body, local_message, send_event, set_json_body

NAME = "StickerPaste"
DESCRIPTION = "Puts the sticker you pick in the chat bar instead of sending it"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

MAX_STICKERS = 3
held = {}


def sticker_only(body):
    return (
        isinstance(body.get("sticker_ids"), list)
        and body["sticker_ids"]
        and not (body.get("content") or "").strip()
        and not body.get("attachments")
        and body.get("poll") is None
    )


def on_request(req):
    m = SEND_MESSAGE.match(getattr(req, "oncord_path", "") or "")
    if req.method != "POST" or not m or getattr(req, "oncord_greet", False):
        return None
    cid = m.group(1)
    body = json_body(req)
    if not isinstance(body, dict):  # files sent as form data: left alone, the stickers stay held
        return None
    if sticker_only(body):
        held[cid] = [str(s) for s in body["sticker_ids"]][:MAX_STICKERS]
        msg = local_message(cid, "Sticker held: it will be sent with your next message here.", body.get("nonce"))
        send_event("MESSAGE_CREATE", msg)
        return block(200, msg)
    if cid in held and ((body.get("content") or "").strip() or body.get("attachments")):
        stickers = [str(s) for s in body.get("sticker_ids") or []]
        for s in held.pop(cid):
            if s not in stickers:
                stickers.append(s)
        body["sticker_ids"] = stickers[:MAX_STICKERS]
        set_json_body(req, body)
    return None


def on_command(args):
    if args.strip().lower() == "clear":
        n = len(held)
        held.clear()
        return "Dropped the held stickers ({} channel{}).".format(n, "" if n == 1 else "s")
    if not args.strip():
        if not held:
            return "No stickers held."
        return "\n".join("<#{}>: {} sticker{}".format(c, len(s), "" if len(s) == 1 else "s") for c, s in held.items())
    return None
