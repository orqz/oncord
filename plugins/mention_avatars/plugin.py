# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts a small avatar before each @mention in a message.
native.c adds the pictures from native-mention-avatars.txt (docs/native-plugins.md, "Mentions")."""

import chat_rows
from oncord_api import CDN, default_avatar, messages_in

NAME = "MentionAvatars"
DESCRIPTION = "Shows the person's avatar next to every mention of them"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = False

FILE = chat_rows.ChatFile("mention-avatars")


def avatar_url(user, guild_member=None):
    """The user's picture, or None if not known. guild_member: (member, server id), for a server avatar.
    Always webp: Phoenix draws it as a still emoji."""
    uid = str(user.get("id") or "")
    if not uid.isdigit():
        return None
    member, gid = guild_member or (None, None)
    if member and member.get("avatar") and gid:
        h = member["avatar"]
        return f"{CDN}/guilds/{gid}/users/{uid}/avatars/{h}.webp?size=64"
    if "avatar" not in user:
        return None  # a partial user object: not the same as having none
    h = user.get("avatar")
    if h:
        return f"{CDN}/avatars/{uid}/{h}.webp?size=64"
    return default_avatar(uid)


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
    """Remember the pictures of everyone a message mentions. True if any changed."""
    changed = False
    gid = msg.get("guild_id")
    for u in msg.get("mentions") or []:
        if not isinstance(u, dict):
            continue
        member = u.get("member") if isinstance(u.get("member"), dict) else None
        url = avatar_url(u, (member, gid))
        if url:
            changed |= FILE.set(u["id"], url)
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
