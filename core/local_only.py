# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps what oncord made up on this PC: its own messages and the user "oncord".

Discord must never hear of them: a report or block about them would come from the user's account. keep_home()
answers every request that names one of those ids. Only requests about other things as well are sent, and only if
all our ids could be taken out.
"""

import base64
import json
import re
from urllib.parse import parse_qsl, unquote, urlencode

from mitmproxy import http

import settings_proto
from host import OLD_CHAT_ID, ONCORD_USER_ID
from logs import log, where

KEEP_FILES = 20
GONE = object()
KEEP = 20000
MAX_UPLOAD = 1 << 20
_files = {}  # id -> the bytes of a file on one of our messages, newest last
_messages = {}  # ids of oncord's messages and their files, newest last

_NUMBER = re.compile(rb"(?<!\d)\d{17,20}(?!\d)")
_SETTINGS = re.compile(r"/users/@me/settings-proto/\d+")
# about many things: our ids are taken out and the rest is sent
BATCHES = re.compile(
    r"/science|/metrics(/.*)?|/read-states/ack-bulk|/channels/preload-messages"
    r"|/users/@me/guilds/(@me/|\d+/)?settings|/users/@me/message-requests/supplemental-data"
)
# paging: here an id is only a point in time
_PAGE = re.compile(r"/channels/\d+/messages")
_PAGE_FROM = ("before", "after", "around")
_FILE = re.compile(r"/attachments/\d+/(\d+)/")
# requests that create something: Phoenix waits for the result, so these fail
_MAKES = re.compile(r"/channels/\d+/messages|/users/@me/channels|/channels/\d+/(messages/\d+/)?threads")


def ours(message_id):
    _messages[str(message_id)] = True
    while len(_messages) > KEEP:
        _messages.pop(next(iter(_messages)), None)


def keep_file(file_id, data):
    ours(file_id)
    _files[str(file_id)] = data
    while len(_files) > KEEP_FILES:
        _files.pop(next(iter(_files)), None)


def file_answer(path):
    """The answer to a request for one of our files; None if it isn't one we still have."""
    m = _FILE.match(path)
    data = _files.get(m.group(1)) if m else None
    return data if data is None else http.Response.make(200, data, {"content-type": "text/plain; charset=utf-8"})


def is_ours(value):
    text = str(value)
    return text in (ONCORD_USER_ID, OLD_CHAT_ID) or text in _messages


def beside(value, step):
    """The nearest id in that direction (step 1 or -1) that isn't ours."""
    number = int(value) + step
    while is_ours(number):
        number += step
    return str(number)


def names_ours(*parts):
    """Is one of our ids in any of these texts (str or bytes)?"""
    for part in parts:
        raw = part.encode("utf-8", "replace") if isinstance(part, str) else part or b""
        if any(is_ours(m.group().decode()) for m in _NUMBER.finditer(raw)):
            return True
    return False


# requests


def keep_home(req):
    """The answer to a request that names one of our ids, or None if it may be sent."""
    _clean_headers(req)
    body = _body(req)
    if not names_ours(unquote(req.path), body) and not _in_settings(req, body):
        return None
    path = getattr(req, "oncord_path", None) or req.path.split("?")[0]
    if _without_ours(req, path, body):
        return None
    log.info("kept on this PC: %s %s", req.method, where(path))
    return answer(req.method, path)


def _body(req):
    """Empty for a big upload to a file server."""
    body = req.get_content(strict=False) or b""
    return body if len(body) < MAX_UPLOAD or req.host.endswith("discord.com") else b""


def _clean_headers(req):
    """Drop headers that name our ids: Phoenix adds where the user was to unrelated requests."""
    for name in ("referer", "x-context-properties"):
        value = req.headers.get(name)
        if not value:
            continue
        try:
            decoded = base64.b64decode(value) if name.startswith("x-") else b""
        except ValueError:
            decoded = b""
        if names_ours(unquote(value), decoded):
            del req.headers[name]


def _in_settings(req, body):
    """There they are numbers in a packed protobuf."""
    if not _SETTINGS.fullmatch(getattr(req, "oncord_path", "")) or not body:
        return False
    packed = _packed(body)
    return packed is not None and settings_proto.has(packed, _all_ids())


def _packed(body):
    try:
        return base64.b64decode(json.loads(body)["settings"], validate=True)
    except (ValueError, KeyError, TypeError):
        return None


def _all_ids():
    return [int(ONCORD_USER_ID), int(OLD_CHAT_ID)] + [int(i) for i in list(_messages)[-200:] if i.isdigit()]


def _without_ours(req, path, body):
    """Take our ids out of a request about many things. True if the rest may be sent."""
    before = req.path, req.content
    if _SETTINGS.fullmatch(path):
        left = settings_proto.without(_packed(body) or b"", _all_ids())
        if not left:
            return False
        req.content = _json_bytes(dict(json.loads(body), settings=base64.b64encode(left).decode()))
    elif req.method == "GET" and _PAGE.fullmatch(path):
        if is_ours(path.split("/")[2]):
            return False
        _set_query(req, [(k, beside(v, 1) if k in _PAGE_FROM and is_ours(v) else v) for k, v in _query(req)])
    elif BATCHES.fullmatch(path):
        _set_query(req, [(k, v) for k, v in _query(req) if not names_ours(v)])
        if body:
            try:
                left = strip(json.loads(body))
            except ValueError:
                return False
            if left is GONE:
                return False
            req.content = _json_bytes(left)
        elif "?" in before[0] and "?" not in req.path:
            return False  # it was only about our ids
    if names_ours(unquote(req.path), _body(req)) or _in_settings(req, _body(req)):
        req.path, req.content = before
        return False
    return (req.path, req.content) != before


def _query(req):
    return parse_qsl(req.path.partition("?")[2], keep_blank_values=True)


def _set_query(req, pairs):
    path, mark, query = req.path.partition("?")
    if mark and pairs != parse_qsl(query, keep_blank_values=True):
        req.path = path + ("?" + urlencode(pairs) if pairs else "")


def _json_bytes(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def strip(value, keep_empty=False):
    """value without the parts about us, or GONE if nothing else is in it. An object with one of our ids in
    a field is about us as a whole; lists and tables by id only lose the entry."""
    if isinstance(value, list):
        left = [item for item in (strip(i, keep_empty) for i in value) if item is not GONE]
        return left if left or not value or keep_empty else GONE
    if not isinstance(value, dict):
        return GONE if names_ours(str(value)) else value
    by_id = all(key.isdigit() or key == "@me" for key in value)
    out = {}
    for key, item in value.items():
        left = GONE if is_ours(key) else strip(item, keep_empty)
        if left is not GONE:
            out[key] = left
        elif not by_id:
            return GONE
    return out if out or not value or keep_empty else GONE


# answers


def _reply(status, body=None):
    if body is None:
        return http.Response.make(status, b"")
    return http.Response.make(status, json.dumps(body).encode(), {"content-type": "application/json"})


def answer(method, path):
    """What Discord would answer on success. Requests that create something get a 404."""
    if path.startswith("/reporting/") and method == "POST":
        return _reply(200, {"report_id": ONCORD_USER_ID})
    if method == "POST" and _MAKES.fullmatch(path):
        return _reply(404, {"message": "This message is only on your PC", "code": 10008})
    if re.fullmatch(r"/channels/\d+/messages/\d+/ack", path):
        return _reply(200, {"token": None})
    if method != "GET":
        return _reply(204)
    if path.endswith("/messages/search"):
        return _reply(
            200, {"messages": [], "total_results": 0, "analytics_id": "", "doing_deep_historical_index": False}
        )
    if path.endswith("/call"):
        return _reply(200, {"ringable": False})
    if path.startswith("/channels/") or path.endswith("/relationships"):
        return _reply(200, [])
    return _reply(404, {"message": "Not found", "code": 0})


# the gateway

IDENTIFY, RESUME, ASK_MEMBERS = 2, 6, 8


def may_send(payload):
    """Check a message Phoenix sends over the gateway: (True, changed) with our ids taken out, or (False,
    False) if it is only about us and must not be sent."""
    if not names_ours(json.dumps(payload)):
        return True, False
    data = payload.get("d")
    if payload.get("op") in (IDENTIFY, RESUME):  # login: must go out, but its newest message may be ours
        payload["d"] = _moved(data)
        return True, True
    left = strip(data, keep_empty=True)
    if left is GONE or not left or (payload["op"] == ASK_MEMBERS and not left.get("user_ids") and "query" not in left):
        return False, False
    payload["d"] = left
    return True, True


def _moved(value):
    if isinstance(value, dict):
        return {key: _moved(item) for key, item in value.items() if not is_ours(key)}
    if isinstance(value, list):
        return [_moved(item) for item in value]
    return type(value)(beside(value, -1)) if is_ours(value) else value
