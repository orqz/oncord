import random
import re
import time

from oncord_api import SEND_MESSAGE, define_settings, json_body, set_json_body

NAME = "AnonymiseFileNames"
DESCRIPTION = "Anonymise uploaded file names"
ENABLED_BY_DEFAULT = False

RANDOM, CONSISTENT, TIMESTAMP = 0, 1, 2
CHARS = "0123456789bdfhjkmnpqrstvwxz"
TAR_EXT = re.compile(r"\.tar\.\w+$")
UPLOAD_SLOTS = re.compile(r"^/channels/\d+/attachments$")
SPOILER = "SPOILER_"

SETTINGS = define_settings(NAME, {
    "anonymiseByDefault": {"type": "bool", "label": "Anonymise by default",
                           "description": "Whether to anonymise file names by default", "default": True},
    "method": {"type": "select", "label": "Method", "description": "Anonymising method", "default": RANDOM,
               "options": [(RANDOM, "Random Characters"), (CONSISTENT, "Consistent"), (TIMESTAMP, "Timestamp")]},
    "randomisedLength": {"type": "number", "label": "Randomised length",
                         "description": "Random characters length", "default": 7},
    "consistent": {"type": "string", "label": "Consistent",
                   "description": "Consistent filename", "default": "image"},
})

_names = {}


def extension(name):
    m = TAR_EXT.search(name)
    idx = m.start() if m else name.rfind(".")
    return name[idx:] if idx != -1 else ""


def new_name(name):
    s = SETTINGS.store
    ext = extension(name)
    method = s.method
    if method == CONSISTENT:
        return f"{s.consistent}{ext}"
    if method == TIMESTAMP:
        return f"{int(time.time() * 1000)}{ext}"
    try:
        length = max(1, int(s.randomisedLength))
    except (TypeError, ValueError):
        length = 7
    return "".join(random.choice(CHARS) for _ in range(length)) + ext


def anon(name):
    if name not in _names:
        spoiler = name.startswith(SPOILER)
        _names[name] = (SPOILER if spoiler else "") + new_name(name[len(SPOILER):] if spoiler else name)
        if len(_names) > 500:
            _names.pop(next(iter(_names)))
    return _names[name]


def rename(items, done=False):
    changed = False
    used = []
    for a in items or []:
        if isinstance(a, dict) and isinstance(a.get("filename"), str) and a["filename"] not in _names.values():
            old = a["filename"]
            a["filename"] = anon(old)
            changed = True
            if done:
                used.append(old)
    for old in used:
        _names.pop(old, None)
    return changed


def on_request(req):
    if req.method != "POST" or not SETTINGS.store.anonymiseByDefault:
        return
    if UPLOAD_SLOTS.match(req.oncord_path):
        body = json_body(req)
        if isinstance(body, dict) and rename(body.get("files")):
            set_json_body(req, body)
    elif SEND_MESSAGE.match(req.oncord_path):
        body = json_body(req)
        if isinstance(body, dict) and rename(body.get("attachments"), done=True):
            set_json_body(req, body)
