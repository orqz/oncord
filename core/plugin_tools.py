# SPDX-License-Identifier: GPL-3.0-or-later
"""Small tools for plugins: a bounded dict, a download, an upload, and a lookup queue."""

import collections
import http.client
import os
import threading
import time
import urllib.parse
import urllib.request

from logs import log


class Recent(collections.OrderedDict):
    """Keeps the newest `keep` keys. Setting a key makes it the newest."""

    def __init__(self, keep):
        super().__init__()
        self.keep = keep

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        self.move_to_end(key)
        while len(self) > self.keep:
            del self[next(iter(self))]


def download(url, timeout=10, agent="oncord", limit=None):
    """At most `limit` bytes. OSError if it fails. Not for Discord's API, use api() for that."""
    req = urllib.request.Request(url, headers={"user-agent": agent})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read() if limit is None else r.read(limit)
    except http.client.HTTPException as error:  # broken off halfway, for example
        raise OSError(str(error)) from error


def upload(url, path, size):
    """To the address Discord gave for it, which is a storage server's: it gets no login. OSError if it fails."""
    where = urllib.parse.urlsplit(str(url))
    host = where.hostname or ""
    if where.scheme != "https" or f".{host}".endswith(".discord.com"):
        raise OSError("not an upload address")
    with open(path, "rb") as f:
        if os.fstat(f.fileno()).st_size != size:
            raise OSError("the file changed")
        headers = {"content-type": "application/octet-stream", "content-length": str(size)}
        req = urllib.request.Request(url, data=f, method="PUT", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                r.read()
        except (http.client.HTTPException, ValueError) as error:
            raise OSError(type(error).__name__) from error


class Lookups:
    """A queue of keys for a plugin's background thread. lock: the plugin's own, held when calling add()."""

    def __init__(self, lock, per_minute=None):
        self._lock = lock
        self._per_minute = per_minute
        self._keys = collections.deque()
        self._asked = collections.deque()  # times of the last minute's lookups
        self._some = threading.Event()
        self._thread = None

    def add(self, key, first=False):
        if first:
            self._keys.appendleft(key)
        else:
            self._keys.append(key)
        self._some.set()

    def start(self, look, name, pause=0.3):
        """look(key) for every key in one background thread, pause seconds apart. Only the first call counts (lock
        held)."""
        if self._thread:
            return

        def run():
            while True:
                key = self.next()
                try:
                    look(key)
                except Exception:
                    log.exception("%s: a lookup failed", name)
                time.sleep(pause)

        self._thread = threading.Thread(target=run, daemon=True, name=name)
        self._thread.start()

    def next(self):
        """Waits for a key, and until per_minute allows looking it up."""
        while True:
            self._some.wait()
            with self._lock:
                self._some.clear()
                key = self._take()
                if key is not None:
                    self._some.set()
                    break
        while self._per_minute:
            with self._lock:
                wait = self._wait()
                if wait <= 0:
                    self._asked.append(time.monotonic())
                    break
            time.sleep(max(0.1, wait))
        return key

    def _take(self):
        """None if there is none (lock held)."""
        return self._keys.popleft() if self._keys else None

    def _wait(self):
        """Seconds until per_minute allows another lookup (lock held)."""
        now = time.monotonic()
        while self._asked and now - self._asked[0] > 60:
            self._asked.popleft()
        return 60 - (now - self._asked[0]) if len(self._asked) >= self._per_minute else 0

    def forget(self, keys):
        """Takes keys that nobody is looking up yet off the queue and returns them (lock held)."""
        left = [k for k in keys if k in self._keys]
        for key in left:
            self._keys.remove(key)
        return left

    def claim(self, key):
        """Takes key off the queue to look it up now. False: not queued. None: over per_minute, so it stays for the
        worker. Don't hold the lock."""
        with self._lock:
            if key not in self._keys:
                return False
            if self._per_minute and self._wait() > 0:
                return None
            self._keys.remove(key)
            if self._per_minute:
                self._asked.append(time.monotonic())
            return True


HOLD_SECONDS = 1.5  # the longest an answer waits for its lookups
HOLD_AT_ONCE = 3  # lookups


def hold(lookups, keys, look, ready, seconds=HOLD_SECONDS, at_once=HOLD_AT_ONCE):
    """For answers a MESSAGE_UPDATE can't fix afterwards (APART_LISTS), from later()'s work. ready(key) says whether
    it's known. Leaves the rest to the worker after `seconds`. True if every key is ready."""
    keys = list(dict.fromkeys(keys))
    end = time.monotonic() + seconds
    todo = collections.deque(k for k in keys if not ready(k))
    waiting_for = set(todo)
    lock = threading.Lock()

    def run():
        while time.monotonic() < end:
            with lock:
                if not todo:
                    return
                key = todo.popleft()
            mine = lookups.claim(key)
            if mine:
                look(key)
            elif mine is None:
                with lock:
                    waiting_for.discard(key)  # over the limit, won't be there in time

    for _ in range(min(at_once, len(todo))):
        threading.Thread(target=run, daemon=True, name="oncord-hold").start()
    while True:
        with lock:
            left = [k for k in waiting_for if not ready(k)]
        if not left:
            return all(ready(k) for k in keys)
        if time.monotonic() >= end:
            return False
        time.sleep(min(0.02, max(0.0, end - time.monotonic())))


class Send(str):
    """What a command's run() returns to send a message as you. A plain text is shown to you only."""


# Discord's option types (core/slash_commands.py)
COMMAND_VALUES = {"text": 3, "whole": 4, "switch": 5, "person": 6, "number": 10}


class SlashCommand:
    """run(channel_id, values): values has the options that were filled in, by name. It runs in a thread, as your own
    click."""

    def __init__(self, name, description, run, options=()):
        self.name, self.description, self.run, self.options = name, description, run, list(options)


def slash_option(name, description, kind="text", required=False):
    return {"type": COMMAND_VALUES[kind], "name": name, "description": description[:100], "required": required}
