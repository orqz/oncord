# SPDX-License-Identifier: GPL-3.0-or-later

import copy
import os
import tempfile
import time
from pathlib import Path

# record= choices for FakeApi besides the default (method, path, body)
PATH = lambda method, path, body: path  # noqa: E731
METHOD_PATH = lambda method, path, body: (method, path)  # noqa: E731


class FakeApi:

    def __init__(self, routes=None, calls=None, record=None, fallback=None, miss=(404, None), fresh=False):
        self.routes = dict(routes or {})
        self.calls = [] if calls is None else calls
        self.record = record or (lambda method, path, body: (method, path, body))
        self.fallback = fallback
        self.miss = miss
        self.fresh = fresh

    def __call__(self, method, path, body=None, timeout=10):
        self.calls.append(self.record(method, path, body))
        for key, res in self.routes.items():
            m, p = key if isinstance(key, tuple) else (None, key)
            if (m is None or m == method) and (p == path or (p.endswith("*") and path.startswith(p[:-1]))):
                return res(method, path, body) if callable(res) else self._out(res)
        if self.fallback:
            return self.fallback(method, path, body)
        return self._out(self.miss)

    def _out(self, res):
        return copy.deepcopy(res) if self.fresh else res


def message(mid="1", channel_id="5", content="hi", author="7", username=None, **fields):
    if not isinstance(author, dict):
        author = {"id": author} if username is None else {"id": author, "username": username}
    m = {"id": mid, "channel_id": channel_id, "content": content, "author": author}
    m.update(fields)
    return m


def presence(status="online", activities=(), **fields):
    """A presence dict as Phoenix sends it in PRESENCE_UPDATE / op 3."""
    return dict({"status": status, "since": 0, "afk": False, "activities": list(activities)}, **fields)


def wait_for(cond, timeout=3.0):
    """Wait until cond() is true or timeout seconds pass; returns cond() (use with assert)."""
    end = time.time() + timeout
    while time.time() < end and not cond():
        time.sleep(0.02)
    return cond()


def wait_until(cond, tries=150):
    """Poll cond() every 20 ms, up to `tries` times; AssertionError if it never got true."""
    for _ in range(tries):
        if cond():
            return
        time.sleep(0.02)
    raise AssertionError("timed out")


def temp_xdg(*kinds):
    """Point XDG_<KIND>_HOME (default: CONFIG) at a fresh temp folder each; returns the first."""
    dirs = []
    for kind in kinds or ("CONFIG",):
        d = tempfile.mkdtemp()
        os.environ[f"XDG_{kind.upper()}_HOME"] = d
        dirs.append(Path(d))
    return dirs[0]


def temp_home(prefix="oncord-test-"):
    """A fresh temp HOME with XDG_DATA_HOME / XDG_BIN_HOME under ~/.local and
    XDG_DATA_DIRS at ~/usr/share (folders are not created); returns it."""
    home = Path(tempfile.mkdtemp(prefix=prefix))
    os.environ.update(
        HOME=str(home),
        XDG_DATA_HOME=str(home / ".local/share"),
        XDG_BIN_HOME=str(home / ".local/bin"),
        XDG_DATA_DIRS=str(home / "usr/share"),
    )
    return home
