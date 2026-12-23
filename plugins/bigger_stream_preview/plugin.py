# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens the preview picture of someone's stream in Discord's picture viewer. Where that viewer can't be opened, your browser does it.
Who streams comes from the gateway's voice states, so a stream from before the plugin was on isn't known."""

from oncord_api import api, download, menu_update, open_link, user_menu, who

NAME = "BiggerStreamPreview"
DESCRIPTION = "Opens a stream's preview picture at full size"
CATEGORY = "Voice"
HOW = "Right-click someone who is streaming"
RESTART_NEEDED = False

LIMIT = 10 * 1024 * 1024  # bytes

streams = {}  # user id -> stream key ("guild:g:c:u" or "call:c:u")
names = {}  # user id -> name


def note(vs, guild_id=None):
    if not isinstance(vs, dict) or not vs.get("user_id"):
        return
    uid = str(vs["user_id"])
    gid = vs.get("guild_id") or guild_id
    member = vs.get("member") or {}
    if isinstance(member.get("user"), dict):
        names[uid] = member.get("nick") or who(member["user"])
    was = uid in streams
    if vs.get("self_stream") and vs.get("channel_id"):
        cid = vs["channel_id"]
        streams[uid] = f"guild:{gid}:{cid}:{uid}" if gid else f"call:{cid}:{uid}"
    else:
        streams.pop(uid, None)
    if was != (uid in streams):
        menu_update("user", uid)


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "VOICE_STATE_UPDATE":
        note(data)
    elif event in ("GUILD_CREATE", "CALL_CREATE", "CALL_UPDATE"):
        gid = data.get("id") if event == "GUILD_CREATE" else None
        for vs in data.get("voice_states") or []:
            note(vs, gid)
    elif event == "READY":
        for g in data.get("guilds") or []:
            if isinstance(g, dict):
                for vs in g.get("voice_states") or []:
                    note(vs, g.get("id"))
    elif event == "READY_SUPPLEMENTAL":  # where Phoenix gets a server's voice states
        for g in data.get("guilds") or []:
            for vs in (g.get("voice_states") or []) if isinstance(g, dict) else []:
                note(vs, g.get("id"))
    return False


def find(uid):
    """(the picture's address or None, what to say then)"""
    name, key = names.get(uid, uid), streams.get(uid)
    if not key:
        return None, f"{name} isn't streaming (as far as oncord has seen)."
    status, data = api("GET", f"/streams/{key}/preview")
    url = data.get("url") if status == 200 and isinstance(data, dict) else None
    if not url:
        return None, f"No preview for that stream yet (Discord said {status or 'nothing'})."
    return url, None


def menu_picture(uid, _gid):
    url, problem = find(uid)
    if problem:
        return problem
    try:
        return download(url, limit=LIMIT)
    except OSError:
        return "Couldn't load that stream's preview."


def menu_preview(uid, _gid):
    url, problem = find(uid)
    if problem:
        return problem
    return None if open_link(url) else f"Stream preview of {names.get(uid, uid)}:\n{url}"


user_menu(
    NAME,
    "preview",
    "Open Stream Picture",
    menu_preview,
    when=lambda uid: uid in streams,
    picture=menu_picture,
    top=True,
)
