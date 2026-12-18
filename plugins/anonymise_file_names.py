import os
import random
import re
import string

from oncord_api import SEND_MESSAGE, json_body, set_json_body

NAME = "AnonymiseFileNames"
DESCRIPTION = "Give files you upload a random name"
ENABLED_BY_DEFAULT = False

UPLOAD_SLOTS = re.compile(r"^/channels/\d+/attachments$")
_names = {}


def anon(name):
    if name not in _names:
        stem, ext = os.path.splitext(name)
        spoiler = "SPOILER_" if stem.startswith("SPOILER_") else ""
        rnd = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
        _names[name] = spoiler + rnd + ext.lower()
        if len(_names) > 500:
            _names.pop(next(iter(_names)))
    return _names[name]


def rename(items):
    changed = False
    for a in items or []:
        if isinstance(a, dict) and isinstance(a.get("filename"), str) and a["filename"] not in _names.values():
            a["filename"] = anon(a["filename"])
            changed = True
    return changed


def on_request(req):
    if req.method != "POST":
        return
    if UPLOAD_SLOTS.match(req.oncord_path):
        body = json_body(req)
        if isinstance(body, dict) and rename(body.get("files")):
            set_json_body(req, body)
    elif SEND_MESSAGE.match(req.oncord_path):
        body = json_body(req)
        if isinstance(body, dict) and rename(body.get("attachments")):
            set_json_body(req, body)
