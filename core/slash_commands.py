# SPDX-License-Identifier: GPL-3.0-or-later
"""Real "/" commands from plugins. They are added to the list Phoenix asks Discord for, as those of a made-up app with
oncord's id, and using one is answered here: Discord hears of neither."""

import json
import re
import threading
import zlib

import discord_data
import host
import local_only
import oncord_api
import plugin_loader
import settings_store
from discord_api import api, user_context
from logs import log, what
from plugin_tools import Send

INDEX = "/users/@me/application-command-index"  # your own apps' commands, for every channel
VERSION = "1"
CONTEXTS = [0, 1, 2]  # servers, the DM with the app, other DMs
NAME = re.compile(r"[\w-]{1,32}( [\w-]{1,32}){0,2}")

_given = {"commands": None}  # what Phoenix has: None until it asked
_change = threading.Lock()  # Phoenix is told once, and not about a list it just got


def commands():
    """{id: (plugin, Command)}. A name keeps its id, which Phoenix sorts by use with."""
    found = {}
    for plugin in plugin_loader.active().with_hook("slash_commands"):
        for c in plugin_loader.call(plugin, "slash_commands") or ():
            if len(found) == len(host.ONCORD_COMMAND_IDS):
                break
            if not NAME.fullmatch(c.name):
                continue
            slot = zlib.crc32(c.name.encode()) % len(host.ONCORD_COMMAND_IDS)
            while host.ONCORD_COMMAND_IDS[slot] in found:
                slot = (slot + 1) % len(host.ONCORD_COMMAND_IDS)
            found[host.ONCORD_COMMAND_IDS[slot]] = (plugin, c)
    return found


def _described(cid, command):
    return {
        "id": cid,
        "application_id": host.ONCORD_USER_ID,
        "version": VERSION,
        "type": 1,
        "name": command.name,
        "description": command.description[:100],
        # Discord's own order: what has to be filled in comes first
        "options": sorted(command.options, key=lambda o: not o["required"])[:25],
        "dm_permission": True,
        "contexts": CONTEXTS,
        "integration_types": [1],
        "nsfw": False,
        "default_member_permissions": None,
    }


def _now():
    return [_described(cid, c) for cid, (_, c) in commands().items()]


def on_answer(path, data):
    """True if any were added."""
    if path != INDEX or not isinstance(data, dict) or not isinstance(data.get("application_commands"), list):
        return False
    with _change:
        _given["commands"] = ours = _now()
    if not ours:
        return False
    app = {
        "id": host.ONCORD_USER_ID,
        "name": "oncord",
        "description": "",
        "icon": host.ONCORD_AVATAR,
        "bot_id": None,
        "flags": "0",
    }
    data["applications"] = [*(data.get("applications") or []), app]
    data["application_commands"] = [*data["application_commands"], *ours]
    return True


@settings_store.on_change
def _settings_changed(_data):
    if _given["commands"] is not None:  # in a thread: the new settings aren't there to be read yet
        threading.Thread(target=changed, daemon=True, name="oncord-slash").start()


def changed():
    """Phoenix asks again if its list is no longer right."""
    with _change:
        if _given["commands"] is None or _given["commands"] == _now():
            return
        _given["commands"] = None
        host.api_hooks["send_event"]("USER_APPLICATION_UPDATE", {"application_id": host.ONCORD_USER_ID})


def on_request(req):
    """The answer to one of our commands being used, or None if it isn't ours."""
    if req.method != "POST" or req.oncord_path != "/interactions":
        return None
    try:
        body = json.loads(req.content)
    except (TypeError, ValueError):  # with files it's a form, and ours take none
        return None
    if not isinstance(body, dict) or str(body.get("application_id")) != host.ONCORD_USER_ID:
        return None
    threading.Thread(target=_use, args=(body,), daemon=True, name="oncord-slash").start()
    return local_only.answer("POST", "/interactions")


def _use(body):
    data = body.get("data") if isinstance(body.get("data"), dict) else {}
    channel, nonce = str(body.get("channel_id")), body.get("nonce")
    plugin, command = commands().get(str(data.get("id")), (None, None))
    said = "This command is gone. Its plugin may be off."
    if command:
        values = {o.get("name"): o.get("value") for o in data.get("options") or [] if isinstance(o, dict)}
        with user_context():
            try:
                said = command.run(channel, values)
                if isinstance(said, Send):
                    said = _send(channel, said)
            except Exception as e:
                log.exception("the command of %s crashed", plugin.NAME)
                said = f"That didn't work ({what(e)})."
    # replaces Phoenix's "Sending command..." by its nonce, and without one that line has to go too
    answer = oncord_api.local_message(channel, said or "", nonce)
    host.api_hooks["send_event"]("MESSAGE_CREATE", answer)
    if not said:
        host.api_hooks["send_event"]("MESSAGE_DELETE", {"id": answer["id"], "channel_id": channel})


def _send(channel, text):
    """None, or why it didn't go out, with the text."""
    message = {"content": str(text), "nonce": discord_data.new_id(), "tts": False, "flags": 0}
    status, answer = api("POST", f"/channels/{channel}/messages", message)
    if 200 <= status < 300:
        return None
    why = answer.get("message") if isinstance(answer, dict) else None
    return f"Your message wasn't sent: {why or status or 'no answer'}\n{text}"
