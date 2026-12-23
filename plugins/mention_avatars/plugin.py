# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts a small round avatar before each @mention in a message, and the role's icon after a role's.

native.c adds the pictures from native-mention-avatars.txt (docs/native-plugins.md, "Mentions"). Phoenix draws them as
emojis, so they have to be round already: an avatar's address is one of ours, and on_cdn answers it with the round
picture. A role without an icon gets a drawn one: its address ends in "/", and native.c adds the mention's colour.
"""

import io
import re

import chat_rows
import role_info
from oncord_api import CDN, default_avatar, messages_in
from pictures import Pictures, fetch_from_cdn

NAME = "MentionAvatars"
DESCRIPTION = "Shows avatars and role icons in mentions"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = False

FILE = chat_rows.ChatFile("mention-avatars")
OURS = "/oncord/mention"
AVATAR = re.compile(OURS + r"(/(?:avatars/\d+|guilds/\d+/users/\d+/avatars|embed/avatars)/\w+\.(?:webp|png))")
ROLE = re.compile(OURS + r"/role/([0-9a-f]{6})\.png")
ROLE_MENTION = re.compile(r"<@&(\d{15,20})>")
SIZE = 64  # px, as Phoenix asks for an emoji's
MARGIN = 5  # empty px around the circle: an emoji is a little taller than the text

pictures = Pictures(keep=300)


def avatar_url(user, guild_member=None):
    """The user's round picture, or None if not known. guild_member: (member, server id), for a server avatar.
    Always webp: Phoenix draws it as a still emoji."""
    uid = str(user.get("id") or "")
    if not uid.isdigit():
        return None
    member, gid = guild_member or (None, None)
    if member and member.get("avatar") and gid:
        path = f"/guilds/{gid}/users/{uid}/avatars/{member['avatar']}.webp?size={SIZE}"
    elif "avatar" not in user:
        return None  # a partial user object: not the same as having none
    elif user.get("avatar"):
        path = f"/avatars/{uid}/{user['avatar']}.webp?size={SIZE}"
    else:
        path = default_avatar(uid).removeprefix(CDN)
    return CDN + OURS + path


def role_url(role_id):
    """The role's own icon. If it has none, or oncord hasn't seen the role, the drawn one."""
    role = role_info.known(role_id)
    return (role and role_info.icon_url(role, "webp", SIZE)) or f"{CDN}{OURS}/role/"


def round_picture(data):
    from PIL import Image, ImageChops, ImageDraw

    inner = SIZE - 2 * MARGIN
    with Image.open(io.BytesIO(data)) as im:
        face = im.convert("RGBA").resize((inner, inner), Image.Resampling.LANCZOS)
    circle = Image.new("L", (inner * 4, inner * 4), 0)  # drawn larger, for a smooth edge
    ImageDraw.Draw(circle).ellipse((0, 0, inner * 4 - 1, inner * 4 - 1), fill=255)
    face.putalpha(ImageChops.multiply(face.getchannel("A"), circle.resize(face.size, Image.Resampling.LANCZOS)))
    out = Image.new("RGBA", (SIZE, SIZE))
    out.paste(face, (MARGIN, MARGIN))
    return as_png(out)


def role_picture(colour):
    """Two people in this colour ("rrggbb")."""
    from PIL import Image, ImageDraw

    k = 4  # drawn larger, for smooth edges
    mask = Image.new("L", (SIZE * k, SIZE * k), 0)
    draw = ImageDraw.Draw(mask)

    def person(x, y, head, width, fill, grow=0):
        draw.ellipse([v * k for v in (x - head - grow, y - head - grow, x + head + grow, y + head + grow)], fill=fill)
        top = y + head + 4
        box = [v * k for v in (x - width - grow, top - grow, x + width + grow, top + 2 * (54 - top) + grow)]
        draw.pieslice(box, 180, 360, fill=fill)

    person(41, 22, 9, 16, 255)
    person(25, 23, 11, 19, 0, grow=3)  # a gap around the one in front
    person(25, 23, 11, 19, 255)
    out = Image.new("RGBA", mask.size, f"#{colour}")
    out.putalpha(mask)
    return as_png(out.resize((SIZE, SIZE), Image.Resampling.LANCZOS))


def as_png(im):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def on_cdn(req):
    path = req.path.split("?")[0]
    m = AVATAR.fullmatch(path)
    if m:
        return pictures.answer(m[1], lambda real: round_picture(fetch_from_cdn(f"{real}?size={SIZE}")))
    m = ROLE.fullmatch(path)
    return pictures.answer(m[1], role_picture) if m else None


def users_in(data, depth=0):
    """Every user object in an event or answer. Its avatar field may be null, "has none"."""
    if depth > 8:
        return
    if isinstance(data, dict):
        if "username" in data and "avatar" in data and str(data.get("id", "")).isdigit():
            yield data
        for v in data.values():
            if isinstance(v, (dict, list)):
                yield from users_in(v, depth + 1)
    elif isinstance(data, list):
        for v in data:
            if isinstance(v, (dict, list)):
                yield from users_in(v, depth + 1)


_me = {"id": None}


def note_users(data):
    """Remember the global picture of every user object; a server picture from a mention stays. Your own
    goes last, so the oldest-first trimming never drops it. True if any changed."""
    changed = False
    for u in users_in(data):
        old = FILE.lines.get(str(u["id"]), "")
        if "/guilds/" in old:
            continue
        url = avatar_url(u)
        if url:
            changed |= FILE.set(u["id"], url)
    me = _me["id"] and FILE.lines.get(_me["id"])
    if me:
        changed |= FILE.set(_me["id"], me)
    return changed


def note(msg):
    """Remember the pictures of everyone and every role a message mentions. True if any changed."""
    changed = False
    gid = msg.get("guild_id")
    for u in msg.get("mentions") or []:
        if not isinstance(u, dict):
            continue
        member = u.get("member") if isinstance(u.get("member"), dict) else None
        url = avatar_url(u, (member, gid))
        if url:
            changed |= FILE.set(u["id"], url)
    for rid in ROLE_MENTION.findall(str(msg.get("content") or "")):
        changed |= FILE.set(rid, role_url(rid))
    return changed


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict) and isinstance(data.get("user"), dict):
        _me["id"] = str(data["user"].get("id") or "") or None
    changed = note_users(data)
    if any([note(m) for m in messages_in(event, data)]) or changed:
        FILE.write()
    return False


def on_response(req, data):
    changed = note_users(data)
    if any([note(m) for m in messages_in(data=data, path=req.oncord_path)]) or changed:
        FILE.write()
    return False
