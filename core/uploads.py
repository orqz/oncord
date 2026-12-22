# SPDX-License-Identifier: GPL-3.0-or-later

import re
import shlex
import urllib.request
from pathlib import Path

import oncord_api

LINK = re.compile(
    r"\bhttps?://(?:www\.|ptb\.|canary\.)?discord(?:app)?\.com/channels/(@me|[0-9]+)/([0-9]+)(?:/([0-9]+))?"
)
TIMEOUT = 120


class UploadError(Exception):
    pass


def api(method, path, body=None):
    return oncord_api.api(method, path, body, timeout=30)


def put(url, data):
    r = urllib.request.Request(url, data=data, method="PUT", headers={"content-type": "application/octet-stream"})
    with urllib.request.urlopen(r, timeout=TIMEOUT) as res:
        return res.status


def split_args(text):
    try:
        words = shlex.split(text, posix=False)
    except ValueError:
        words = text.split()
    return [w[1:-1] if len(w) > 1 and w[0] == w[-1] and w[0] in "\"'" else w for w in words]


def read_file(path):
    p = Path(path).expanduser()
    if not p.is_file():
        raise UploadError(f"No file at {path}.")
    return p.name, p.read_bytes()


def upload(channel_id, files):
    status, data = api(
        "POST",
        f"/channels/{channel_id}/attachments",
        {
            "files": [
                {"filename": name, "file_size": len(body), "id": str(i), "is_clip": False}
                for i, (name, body) in enumerate(files)
            ]
        },
    )
    slots = (data or {}).get("attachments") if isinstance(data, dict) else None
    if status != 200 or not isinstance(slots, list) or len(slots) != len(files):
        msg = data.get("message") if isinstance(data, dict) else None
        raise UploadError("Discord refused the upload ({}{}).".format(status or "no answer", ": " + msg if msg else ""))
    out = []
    for slot, (name, body) in zip(slots, files, strict=False):
        try:
            code = put(slot["upload_url"], body)
        except Exception as e:
            raise UploadError(f"Uploading {name} failed ({e}).") from e
        if code not in (200, 201, 204):
            raise UploadError(f"Uploading {name} failed ({code}).")
        out.append({"id": str(slot.get("id")), "filename": name, "uploaded_filename": slot["upload_filename"]})
    return out
