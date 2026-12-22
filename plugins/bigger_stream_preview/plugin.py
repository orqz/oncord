# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import api, menu_update, open_link, user_menu, who

NAME = "BiggerStreamPreview"
DESCRIPTION = "Opens a stream's preview picture at full size"
CATEGORY = "Voice"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

streams = {}  # user id -> stream key ("guild:g:c:u" or "call:c:u")
names = {}  # user id -> name
ID = re.compile(r"(\d+)")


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
    return False


def on_command(args):
    m = ID.search(args or "")
    if not m:
        streaming = ", ".join(f"{names.get(u, u)} ({u})" for u in streams) or "nobody I know of"
        return "Use: streampreview <user id>. Streaming now: " + streaming
    return preview(m.group(1))


def preview(uid):
    key = streams.get(uid)
    if not key:
        return f"{names.get(uid, uid)} isn't streaming (as far as oncord has seen)."
    status, data = api("GET", f"/streams/{key}/preview")
    if status != 200 or not isinstance(data, dict) or not data.get("url"):
        return f"No preview for that stream yet (Discord said {status or 'nothing'})."
    return f"Stream preview of {names.get(uid, uid)}:\n{data['url']}"


def menu_preview(uid, gid):
    answer = preview(uid)
    link = answer.rsplit("\n", 1)[-1]
    if link.startswith("http") and open_link(link):
        return None
    return answer


user_menu(NAME, "preview", "Open Stream Picture", menu_preview, when=lambda uid: uid in streams)
