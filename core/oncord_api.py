# SPDX-License-Identifier: GPL-3.0-or-later

import itertools
import json
import re
from datetime import UTC, datetime

from mitmproxy import http

import desktop
import discord_api
import discord_data
import discord_users
import facade
import host
import local_only
import menus
import plugin_settings
import plugin_tools
from data_shapes import fits  # noqa: F401
from desktop import copy_text  # noqa: F401
from discord_api import (  # noqa: F401
    api,
    guild_names,
    remember_headers,
    user_action,
    user_context,
    user_triggered,
)
from discord_data import (  # noqa: F401
    APART_LISTS,
    CDN,
    EPHEMERAL,
    IS_VOICE_MESSAGE,
    MESSAGE_LISTS,
    SUPPRESS_NOTIFICATIONS,
    OpenedChannel,
    created_ms,
    default_avatar,
    fetch_message,
    id_number,
    is_message,
    new_id,
    server_name,
    top_messages,
)
from discord_users import fetch_profile, find_user, known_user  # noqa: F401
from host import api_hooks as hooks  # noqa: F401
from menus import (  # noqa: F401
    Ask,
    ask_menu,
    group_menu,
    menu_click,
    menu_entries,
    menu_update,
    menu_when_lines,
    message_menu,
    message_menu_click,
    message_menu_entries,
    remove_entries,
    role_guild,
    role_menu,
    server_menu,
    user_menu,
)
from open_channel import MessageCopies, OpenLookups  # noqa: F401
from paths import cache_dir, data_dir  # noqa: F401
from plugin_settings import PluginSettings, define_settings  # noqa: F401
from plugin_tools import Lookups, Recent, download, hold  # noqa: F401

facade.join(__name__, discord_api, discord_data, discord_users, plugin_tools, menus, plugin_settings, desktop, host)

DROP = object()

SEND_MESSAGE = re.compile(r"^/channels/(\d+)/messages$")
EDIT_MESSAGE = re.compile(r"^/channels/(\d+)/messages/(\d+)$")

PLAYING, STREAMING, LISTENING, WATCHING, CUSTOM, COMPETING = 0, 1, 2, 3, 4, 5


palette_layers = {}


# requests


def block(status=204, body=None):
    """Return this from on_request to answer the request; it never reaches Discord."""
    if body is None:
        return http.Response.make(status, b"")
    return http.Response.make(status, json.dumps(body).encode(), {"content-type": "application/json"})


def json_body(req):
    if "json" not in req.headers.get("content-type", ""):
        return None
    try:
        return json.loads(req.content or b"null")
    except ValueError:
        return None


def set_json_body(req, body):
    req.content = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode()


def outgoing_message(req):
    """The body of a message being sent or edited, or None."""
    if req.method == "POST" and SEND_MESSAGE.match(req.oncord_path):
        return json_body(req)
    if req.method == "PATCH" and EDIT_MESSAGE.match(req.oncord_path):
        return json_body(req)
    return None


TYPED_COMMAND = re.compile(r"^\s*[./]([\w-]+)(?:\s+(.*?))?\s*$", re.S)


def typed_command(content, is_word):
    m = TYPED_COMMAND.match(content) if isinstance(content, str) else None
    if not m or not is_word(m.group(1)):
        return None
    return m.group(1), m.group(2) or ""


class Later:

    def __init__(self, work):
        self.work = work


def later(work):
    return Later(work)


# events and presence


def send_event(event, data):
    hooks["send_event"](event, data)


def presence_of(op, d):
    if op == 3 and isinstance(d, dict):
        return d
    if op == 2 and isinstance(d, dict) and isinstance(d.get("presence"), dict):
        return d["presence"]
    return None


def resend_presence():
    hooks["resend_presence"]()


# telling you something


def notice(title, body=""):
    return bool(hooks["notice"](title, body))


ONCORD_USER = {
    "id": host.ONCORD_USER_ID,
    "username": "oncord",
    "global_name": "oncord",
    "discriminator": "0000",
    "avatar": host.ONCORD_AVATAR,
    "bot": True,
    "public_flags": 0,
}
_counter = itertools.count()


def local_message(channel_id, content, nonce=None):
    msg = {
        "id": new_id(next(_counter) & 0xFFF),
        "channel_id": channel_id,
        "type": 0,
        "content": content,
        "author": dict(ONCORD_USER),
        "timestamp": datetime.now(UTC).isoformat(),
        "edited_timestamp": None,
        "tts": False,
        "mention_everyone": False,
        "mentions": [],
        "mention_roles": [],
        "attachments": [],
        "embeds": [],
        "pinned": False,
        "flags": EPHEMERAL,
        "components": [],
    }
    if nonce is not None:
        msg["nonce"] = nonce
    local_only.ours(msg["id"])
    return msg


def open_link(url):
    if not re.match(r"^https?://[^\s]+$", str(url or "")):
        return False
    return bool(hooks["open_link"](url))


# reading what Discord sends


def my_id():
    return hooks["my_id"]()


def someone_else(uid):
    me = my_id()
    return bool(me and uid) and str(uid) != str(me)


def drop_ours(req, ours):
    body = json_body(req)
    if not isinstance(body, dict):
        return
    gone = [k for k, values in ours.items() if k in body and body[k] in values]
    for k in gone:
        del body[k]
    if gone:
        set_json_body(req, body)


MEMBER_PATH = re.compile(r"^/guilds/\d+/members/(\d+)$")  # a PATCH of it changes a nickname


def walk(node, fn):
    """Call fn(d) on every dict inside node; fn returns True if it changed d. True if any did."""
    changed = False
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            changed |= bool(fn(n))
            stack.extend(v for v in n.values() if isinstance(v, (dict, list)))
        elif isinstance(n, list):
            stack.extend(v for v in n if isinstance(v, (dict, list)))
    return changed


def clear_keys(node, keys):
    me = my_id()

    def fn(d):
        if me is not None and d.get("id") == me:
            return False
        hit = False
        for k in keys:
            if d.get(k) is not None:
                d[k] = None
                hit = True
        return hit

    return walk(node, fn)


def users_in(node):
    """Every dict inside node with an id and a username."""
    found = []
    walk(node, lambda d: found.append(d) if "username" in d and "id" in d else None)
    return found


_MESSAGES_PATH = re.compile(r"^/channels/\d+/(?:messages(?:/\d+)?|pins|messages/pins)$")


def messages_in(event=None, data=None, path=None):
    found = []

    def add(m):
        if isinstance(m, dict) and isinstance(m.get("message"), dict) and "id" not in m:
            m = m["message"]  # the newer pins list wraps each one
        if isinstance(m, dict) and str(m.get("id", "")).isdigit() and m.get("channel_id"):
            found.append(m)

    if event is not None:
        if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE") and isinstance(data, dict) and "content" in data:
            add(data)
        return found
    path = path or ""
    if _MESSAGES_PATH.match(path):
        items = data.get("items") if isinstance(data, dict) and "items" in data else data
        for m in items if isinstance(items, list) else [items]:
            add(m)
    elif path.endswith("/messages/search") and isinstance(data, dict):
        for group in data.get("messages") or []:
            for m in group if isinstance(group, list) else [group]:
                add(m)
    return found


def watch_messages(note):

    def on_dispatch(event, data):
        for msg in messages_in(event, data):
            note(msg)

    def on_response(req, data):
        for msg in messages_in(data=data, path=req.oncord_path):
            note(msg)

    return ("MESSAGE_CREATE", "MESSAGE_UPDATE"), on_dispatch, on_response


def hide_fields(*keys):
    """Hooks that empty these fields in everything Discord sends: on_dispatch, on_response = hide_fields("clan")"""
    return lambda event, data: clear_keys(data, keys), lambda req, data: clear_keys(data, keys)


def spotify_in(activities):
    for a in activities or []:
        if isinstance(a, dict) and a.get("type") == LISTENING:
            if str((a.get("party") or {}).get("id") or "").startswith("spotify:") or a.get("name") == "Spotify":
                return a
    return None


def who(user):
    if not isinstance(user, dict):
        return "someone"
    return user.get("global_name") or user.get("username") or user.get("id") or "someone"


def id_list(text):
    return {p for p in re.split(r"[\s,]+", text or "") if p}
