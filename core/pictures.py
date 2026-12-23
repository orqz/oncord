# SPDX-License-Identifier: GPL-3.0-or-later
"""Pictures from elsewhere that a plugin's on_cdn answers with: `return Pictures(keep=32).answer(url)`. The
download runs in a thread, so only that request waits. After a failure it isn't tried again for RETRY
seconds."""

import threading
import time

from mitmproxy import http

import plugin_loader
from logs import log, what
from oncord_api import CDN, Later, later
from plugin_tools import Recent, download

LIMIT = 10 * 1024 * 1024  # bytes
RETRY = 300
TIMEOUT = 8


def image_type(data):
    """A picture's content type, or None if Phoenix doesn't show it."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    return None


def fetch(url, agent="oncord"):
    if not url.startswith(("https://", "http://")):
        raise ValueError("not a web address")  # urllib would open file:// too
    return download(url, timeout=TIMEOUT, agent=agent, limit=LIMIT + 1)


def fetch_from_cdn(path):
    """A picture of Discord's as Phoenix would get it: if a plugin's on_cdn answers for this address, that one."""
    req = http.Request.make("GET", CDN + path)
    for plugin in plugin_loader.active().with_hook("on_cdn"):
        res = plugin_loader.call(plugin, "on_cdn", req)
        if isinstance(res, Later):
            res = res.work()
        if res is not None:
            return res.content if res.status_code == 200 else b""
    return fetch(CDN + path)


class Pictures:
    def __init__(self, keep):
        self.kept = Recent(keep)  # key -> bytes
        self.failed = Recent(500)  # key -> when it may be tried again
        self._loading = {}  # key -> lock
        self._lock = threading.Lock()

    def answer(self, key, load=fetch):
        """What on_cdn returns for this picture. load(key) gives its bytes; it may be slow or raise."""
        done, res = self._known(key)
        return res if done else later(lambda: self._get(key, load))

    def _known(self, key):
        """(True, the response, None after a failure), or (False, None) if it has to be loaded."""
        with self._lock:
            data = self.kept.get(key)
            if data is None:
                return self.failed.get(key, 0) > time.monotonic(), None
            self.kept.move_to_end(key)
        headers = {"content-type": image_type(data), "cache-control": "public, max-age=86400"}
        return True, http.Response.make(200, data, headers)

    def _get(self, key, load):
        with self._lock:
            turn = self._loading.setdefault(key, threading.Lock())
        with turn:  # Phoenix asks for several sizes at once: one download does
            done, res = self._known(key)
            if not done:
                self._load(key, load)
                res = self._known(key)[1]
        with self._lock:
            self._loading.pop(key, None)
        return res

    def _load(self, key, load):
        try:
            data = load(key)
        except Exception as error:
            log.info("a picture wasn't loaded: %s", what(error))
            data = b""
        good = data and len(data) <= LIMIT and image_type(data)
        with self._lock:
            if good:
                self.kept[key] = data
            else:
                self.failed[key] = time.monotonic() + RETRY
