# SPDX-License-Identifier: GPL-3.0-or-later
"""The installer window's version check: a failed one is explained, never locks Install, and Refresh asks
again."""

import hashlib
import io
import socket
import ssl
import sys
import tempfile
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "installer"))
import oncord_installer as oi


class Now:
    """A thread that runs its work right away."""

    def __init__(self, target, daemon=None):
        self.start = target


def test_installer_window():
    # the version is where the release page leads
    asked = []

    class Page(io.BytesIO):
        url = "https://github.com/orqz/oncord/releases/tag/v1.2.3"

        def geturl(self):
            return self.url

    def fake_open(req, timeout=0):
        asked.append(req.full_url)
        return Page()

    oi.urllib.request.urlopen = fake_open
    assert oi.Backend().latest_release() == "1.2.3" and asked == ["https://github.com/orqz/oncord/releases/latest"]
    Page.url = "https://github.com/orqz/oncord/releases"
    try:
        oi.Backend().latest_release()
        raise SystemExit("no release, but a version")
    except ValueError:
        pass

    # why it failed, in words
    for error, word in (
        (urllib.error.HTTPError("u", 429, "", {}, None), "429"),
        (urllib.error.URLError(ssl.SSLCertVerificationError("x")), "secure connection"),
        (urllib.error.URLError(socket.gaierror(1, "x")), "no connection"),
        (TimeoutError(), "too long"),
    ):
        assert word in oi.why_offline(error), error

    # the window: failed, then Refresh works
    oi.threading.Thread = Now
    api = oi.Api()
    states = []
    api._js = lambda fn, *a: states.append(a[0]) if fn == "state" else None
    answers = [urllib.error.URLError(socket.gaierror(1, "x")), "1.2.3"]

    def latest():
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    api._backend.latest_release = latest
    api.refresh()
    assert states[-1]["latest"] is None and "no connection" in states[-1]["offline"]
    api.refresh()
    assert states[-1]["latest"] == "1.2.3"
    api.refresh()  # known now: not asked again
    assert not answers and states[-1]["latest"] == "1.2.3"

    # the page doesn't lock the buttons for it
    page = (ROOT / "installer" / "ui.html").read_text(encoding="utf-8")
    assert "s.offline" in page and "s.latest === null" not in page

    # Windows refusing the setup
    e = OSError("x")
    e.winerror = 4551
    assert oi.blocked_by_windows(e) and not oi.blocked_by_windows(OSError("x"))
    print("installer window tests passed")


def test_checksums():
    """A download must be the file in the release's SHA256SUMS."""
    name = "oncord-update-linux.tar.gz"
    good = hashlib.sha256(b"release").hexdigest()
    answers = {}

    def fake_open(req, timeout=0):
        what = answers[req.full_url.rsplit("/", 1)[1]]
        if isinstance(what, int):
            raise urllib.error.HTTPError(req.full_url, what, "", {}, None)
        page = io.BytesIO(what)
        page.headers = {}
        page.geturl = lambda: f"https://github.com/orqz/oncord/releases/tag/v{answers['version']}"
        return page

    def fetch(sums, version="0.3.0", served=b"release"):
        answers.update({name: served, "SHA256SUMS": sums, "latest": b"", "version": version})
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            try:
                return oi.Backend(log=lambda line: None).fetch([name], folder).name
            except (RuntimeError, urllib.error.HTTPError) as e:
                return e

    kept, oi.urllib.request.urlopen = oi.urllib.request.urlopen, fake_open
    try:
        listed = f"{'0' * 64}  other.exe\n{good}  {name}\n".encode()
        assert fetch(listed) == name
        assert "isn't the file" in str(fetch(listed, served=b"changed"))
        assert "isn't the file" in str(fetch(f"{good}  other.exe\n".encode()))
        assert "isn't the file" in str(fetch(b""))
        assert fetch(404, "0.2.1") == name  # from before there was one
        assert "can't be checked" in str(fetch(404, "0.2.2"))
        assert fetch(500, "0.2.1").code == 500
    finally:
        oi.urllib.request.urlopen = kept


def test_closing_discord():
    """Looking at the installer closes nothing. A button does, by exact names."""
    closed = []
    oi.Backend.close_discord, real = lambda self: closed.append(1), oi.Backend.close_discord
    oi.run_webview = lambda: None
    sys.modules["webview"] = sys  # so it takes the window we just replaced
    oi.run_app()
    oi.Backend.close_discord = real
    assert not closed

    ran = []

    class Nothing:
        returncode = 1

    oi.subprocess.run, kept = lambda cmd, **kw: ran.append(cmd) or Nothing, oi.subprocess.run
    oi.phoenix_download.phoenix_pids = lambda others: [7]
    try:
        for oi.WINDOWS, oi.MAC, names in (
            (
                True,
                False,
                ["Discord.exe", "oncord.exe", "oncord-proxy.exe", "oncord-inject.exe", "oncord-inject-arm64.exe"],
            ),
            (False, True, ["Discord", "oncord.app/Contents/MacOS/"]),
            (False, False, ["7", "Discord"]),
        ):
            ran.clear()
            assert not oi.Backend(log=print).close_discord()
            assert [cmd[-1] for cmd in ran] == names
            assert all("/IM" in cmd or "-x" in cmd or "oncord" in cmd[-1] or cmd[0] == "kill" for cmd in ran), ran
    finally:
        oi.subprocess.run = kept
        oi.WINDOWS, oi.MAC = sys.platform == "win32", sys.platform == "darwin"


if __name__ == "__main__":
    test_checksums()
    test_closing_discord()
    test_installer_window()
