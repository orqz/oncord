# SPDX-License-Identifier: GPL-3.0-or-later
"""What oncord's plugins import. docs/writing-plugins.md explains the hooks and helpers."""

import copy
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
    WithFile,
    api,
    guild_names,
    my_permissions,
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
    avatar_url,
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
    emoji_menu,
    group_menu,
    menu_click,
    menu_entries,
    menu_update,
    menu_when_lines,
    message_button,
    message_hover,
    message_menu,
    message_menu_click,
    message_menu_entries,
    picture_menu,
    remove_entries,
    role_guild,
    role_menu,
    server_menu,
    text_menu,
    user_menu,
)
from message_notes import button_name, message_note  # noqa: F401
from open_channel import MessageCopies, OpenLookups  # noqa: F401
from paths import cache_dir, data_dir  # noqa: F401
from plugin_settings import PluginSettings, define_settings  # noqa: F401
from plugin_tools import (  # noqa: F401
    Lookups,
    Recent,
    Send,
    SlashCommand,
    download,
    hold,
    slash_option,
    upload,
)

facade.join(__name__, discord_api, discord_data, discord_users, plugin_tools, menus, plugin_settings, desktop, host)

DROP = object()  # from on_dispatch: hide the event from Phoenix; from on_send: keep it from Discord

SEND_MESSAGE = re.compile(r"^/channels/(\d+)/messages$")
EDIT_MESSAGE = re.compile(r"^/channels/(\d+)/messages/(\d+)$")

PLAYING, STREAMING, LISTENING, WATCHING, CUSTOM, COMPETING = 0, 1, 2, 3, 4, 5


# plugin name -> a function returning {phoenix token: 0xRRGGBBAA}; QuickCSS merges them, also while it is off
palette_layers = {}


def block(status=204, body=None):
    """For on_request: answers the request, so it never reaches Discord."""
    if body is None:
        return http.Response.make(status, b"")
    return http.Response.make(status, json.dumps(body).encode(), {"content-type": "application/json"})


def json_body(req):
    """None if empty, multipart or broken."""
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
    """(word as typed, rest or "") for `.word rest`, else None. "/" works too, but opens Discord's own command picker,
    so tell people to type the dot."""
    m = TYPED_COMMAND.match(content) if isinstance(content, str) else None
    if not m or not is_word(m.group(1)):
        return None
    return m.group(1), m.group(2) or ""


class Later:
    def __init__(self, work):
        self.work = work


def later(work):
    """work() runs in a thread while only this request, answer or event waits.

    From on_request or on_cdn it may return an http.Response. From on_response it changes the data and returns True if
    it did, 1.5 s at most. From on_dispatch 2 s at most; the channel's later events wait behind it.
    """
    return Later(work)


def send_event(event, data):
    hooks["send_event"](event, data)


NO_SERVER = "1"  # a server that can't exist


def introduce(users):
    """Makes Phoenix know these users, for their name and avatar on a profile card."""
    for event, data in member_events(users):
        send_event(event, data)


def member_events(users):
    """[(event, data)]. Nothing shows: they come as members of a server that doesn't exist and goes away again."""
    members = [{"user": dict(u), "roles": [], "nick": None, "flags": 0} for u in users]
    if not members:
        return []
    chunk = {"guild_id": NO_SERVER, "members": members, "chunk_index": 0, "chunk_count": 1, "not_found": []}
    return [("GUILD_MEMBERS_CHUNK", chunk), ("GUILD_DELETE", {"id": NO_SERVER})]


def presence_of(op, d):
    """Op 3 updates the presence, op 2 (identify) has the first one."""
    if op == 3 and isinstance(d, dict):
        return d
    if op == 2 and isinstance(d, dict) and isinstance(d.get("presence"), dict):
        return d["presence"]
    return None


def resend_presence():
    hooks["resend_presence"]()


def notice(title, body=""):
    """A banner in Discord, else a desktop notification. True if shown."""
    return bool(hooks["notice"](title, body))


# Webhooks have discriminator 0000, so Phoenix doesn't take it for a real user.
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
    """A message from oncord that only the user sees; send_event() shows it."""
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


def local_file(msg, name, text):
    """Phoenix shows it in its viewer and loads it from oncord."""
    fid = new_id(next(_counter) & 0xFFF)
    body = text.encode()
    url = f"{CDN}/attachments/{msg['channel_id']}/{fid}/{name}"
    local_only.keep_file(fid, body)
    msg["attachments"].append(
        {
            "id": fid,
            "filename": name,
            "size": len(body),
            "url": url,
            "proxy_url": url.replace(CDN, "https://media.discordapp.net"),
            "content_type": "text/plain; charset=utf-8",
        }
    )


def open_link(url):
    """http(s) only. True if it was handed over."""
    if not re.match(r"^https?://[^\s]+$", str(url or "")):
        return False
    return bool(hooks["open_link"](url))


def my_id():
    return hooks["my_id"]()


def someone_else(uid):
    """False also while your own id isn't known. Check it before changing a user, member or message in a way an edit
    screen would show and save."""
    me = my_id()
    return bool(me and uid) and str(uid) != str(me)


def drop_ours(req, ours):
    """Takes values a plugin only showed out of a change Phoenix is about to save: a form sends back whatever it was
    filled with. ours: {field: the values shown}."""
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
    """fn(d) on every dict inside node; it returns True if it changed d. True if any did."""
    changed = False
    stack = [node]
    while stack:  # READY has 50,000 dicts, so no function call for each value
        n = stack.pop()
        if isinstance(n, dict):
            if fn(n):
                changed = True
            stack += [v for v in n.values() if v and isinstance(v, (dict, list))]
        elif isinstance(n, list):
            stack += [v for v in n if v and isinstance(v, (dict, list))]
    return changed


def clear_keys(node, keys, empty=None):
    me = my_id()

    def fn(d):
        if me is not None and d.get("id") == me:
            return False
        hit = False
        for k in keys:
            if d.get(k) is not None and d[k] != empty:
                d[k] = copy.deepcopy(empty)
                hit = True
        if empty and "username" in d and "id" in d and d.get(keys[0]) is None:
            d[keys[0]] = copy.deepcopy(empty)
            hit = True
        return hit

    return walk(node, fn)


def users_in(node):
    """Every dict with an id and a username."""
    found = []
    walk(node, lambda d: found.append(d) if "username" in d and "id" in d else None)
    return found


_MESSAGES_PATH = re.compile(r"^/channels/\d+/(?:messages(?:/\d+)?|pins|messages/pins)$")


def messages_in(event=None, data=None, path=None):
    """In a gateway event (event, data) or an API answer (path, data)."""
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
    """EVENTS, on_dispatch, on_response = watch_messages(note)"""

    def on_dispatch(event, data):
        for msg in messages_in(event, data):
            note(msg)

    def on_response(req, data):
        for msg in messages_in(data=data, path=req.oncord_path):
            note(msg)

    return ("MESSAGE_CREATE", "MESSAGE_UPDATE"), on_dispatch, on_response


def hide_fields(*keys, empty=None):
    """on_dispatch, on_response = hide_fields("clan"). empty: a value that shows nothing, for fields where None leaves
    Phoenix's cached one."""
    return lambda event, data: clear_keys(data, keys, empty), lambda req, data: clear_keys(data, keys, empty)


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
    """The ids in a setting, with commas or spaces between them."""
    return {p for p in re.split(r"[\s,]+", text or "") if p}
