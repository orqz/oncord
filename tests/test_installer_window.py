# SPDX-License-Identifier: GPL-3.0-or-later
"""The installer window's version check: a failed one is explained, never locks Install, and Refresh asks again."""

import hashlib
import io
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "installer"))
import oncord_installer as oi
import windows_processes

REAL_RUN_WEBVIEW = oi.run_webview  # a test replaces it


class Now:
    def __init__(self, target, daemon=None):
        self.start = target


def test_installer_window():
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

    for error, word in (
        (urllib.error.HTTPError("u", 429, "", {}, None), "429"),
        (urllib.error.URLError(ssl.SSLCertVerificationError("x")), "secure connection"),
        (urllib.error.URLError(socket.gaierror(1, "x")), "no connection"),
        (TimeoutError(), "too long"),
    ):
        assert word in oi.why_offline(error), error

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
    api.refresh()
    assert not answers and states[-1]["latest"] == "1.2.3"

    e = OSError("x")
    for e.winerror in (4551, 4556, 4581):
        assert oi.blocked_by_windows(e)
    assert not oi.blocked_by_windows(OSError("x"))
    print("installer window tests passed")


def test_checksums():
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


def test_window_without_a_page():
    """No WebView2, or one that never shows the page: the simple window. One that works stays."""

    class Event(list):
        def __iadd__(self, handler):
            self.append(handler)
            return self

        def set(self, *args):
            return [handler(*args) for handler in self]

    def opened(renderer, page_after=None, closed_after=None):
        """What happened: "simple" for the simple window, "closed" for a window that oncord closed."""
        happened, gone = [], threading.Event()
        window = SimpleNamespace(
            events=SimpleNamespace(loaded=Event(), initialized=Event(), shown=Event()),
            destroy=lambda: (happened.append("closed"), gone.set()),
            evaluate_js=lambda js: happened.append("used"),
        )

        def start():
            if False in window.events.initialized.set(renderer):
                return
            window.events.shown.set()
            if page_after is not None:
                gone.wait(page_after)
                window.events.loaded.set()
                window.api.run("nothing we know")
            gone.wait(closed_after)

        def create_window(title, js_api, **kw):
            window.api = js_api
            return window

        sys.modules["webview"] = SimpleNamespace(create_window=create_window, start=start)
        oi.run_app()
        return happened

    simple = []
    kept = oi.run_webview, oi.run_tk, oi.WINDOWS, oi.PAGE_SECONDS, oi.Api._show, oi.Api._check_latest
    oi.run_webview, oi.run_tk, oi.WINDOWS, oi.PAGE_SECONDS = REAL_RUN_WEBVIEW, lambda: simple.append(1), True, 0.3
    oi.Api._show = oi.Api._check_latest = lambda self: None
    try:
        assert opened("mshtml") == [] and len(simple) == 1, "no window opened before the simple one"
        assert opened("edgechromium") == ["closed"] and len(simple) == 2
        assert opened("edgechromium", page_after=0, closed_after=0.8) == [] and len(simple) == 2, "it works: it stays"
        assert opened("edgechromium", closed_after=0.05) == [] and len(simple) == 2, "the user closed it"
        time.sleep(0.5)
        assert len(simple) == 2

        # a page that comes after we gave up can't start anything beside the simple window
        api = oi.Api()
        ran = []
        api._backend = SimpleNamespace(install=lambda *a: ran.append(1))
        assert api._belongs_to("simple") and not api._belongs_to("page")
        api.run("install")
        api.get_phoenix()
        assert not api._busy and not ran
    finally:
        oi.run_webview, oi.run_tk, oi.WINDOWS, oi.PAGE_SECONDS, oi.Api._show, oi.Api._check_latest = kept
        del sys.modules["webview"]


def test_simple_window_asks_before_uninstalling():
    asked, started = [], []
    answer = False

    def askokcancel(title, message, detail="", parent=None):
        asked.append((message, detail))
        return answer

    window = SimpleNamespace(root=None, backend=SimpleNamespace(uninstall=1), start=lambda *a: started.append(a))
    box = SimpleNamespace(askokcancel=askokcancel)
    with mock.patch.dict(sys.modules, {"tkinter": SimpleNamespace(messagebox=box), "tkinter.messagebox": box}):
        oi.TkWindow.uninstall(window)
        assert len(asked) == 1 and not started, "Cancel: nothing happens"
        answer = True
        oi.TkWindow.uninstall(window)
        assert started == [("Uninstall", 1)]
    page = (ROOT / "installer" / "ui.html").read_text(encoding="utf-8")
    assert all(f'"{words}"' in page for words in asked[0]), "both windows ask the same"


def test_closing_discord():
    """A button closes Discord, by exact names."""
    closed = []
    oi.Backend.close_discord, real = lambda self: closed.append(1), oi.Backend.close_discord
    oi.run_webview = lambda: None
    sys.modules["webview"] = sys  # so it takes the window we just replaced
    oi.run_app()
    oi.Backend.close_discord = real
    assert not closed

    ran, open_ = [], {"Discord.exe": 1, "DiscordCanary.exe": 2, "oncord-proxy.exe": 3}

    def called(name):
        ran.append([name])
        return [open_[name]] if name in open_ else []

    ended = []
    oi.windows_processes = SimpleNamespace(called=called, end=lambda pid: bool(ended.append(pid)))

    class Nothing:
        returncode = 1

    oi.subprocess.run, kept = lambda cmd, **kw: ran.append(cmd) or Nothing, oi.subprocess.run
    oi.phoenix_download.phoenix_pids = lambda others: [7]
    # a Mac looks for Discord with a command of its own
    asks_macos = mock.patch.object(oi.discord_installs, "_launch_services", return_value=[])
    asks_macos.start()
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
            assert all(oi.WINDOWS or "-x" in cmd or "oncord" in cmd[-1] or cmd[0] == "kill" for cmd in ran), ran
        assert ended == [1, 3], ended
    finally:
        asks_macos.stop()
        oi.subprocess.run = kept
        oi.WINDOWS, oi.MAC = sys.platform == "win32", sys.platform == "darwin"


def test_windows_processes():
    """Windows' own answers about a Python that this starts."""
    if sys.platform != "win32":
        return
    p = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        about = windows_processes._path(p.pid)
        assert p.pid in windows_processes.called(Path(about).name.upper())
        assert p.pid in windows_processes.in_folder(Path(about).parent)
        assert p.pid not in windows_processes.in_folder(Path(about).parent / "none")
        windows_processes.ask_to_close(p.pid)  # it has no window
        assert p.poll() is None and windows_processes.end(p.pid) and p.wait(10) == 1
    finally:
        p.kill()
    assert not windows_processes.called("nobody-has-this.exe")


if __name__ == "__main__":
    test_windows_processes()
    test_checksums()
    test_window_without_a_page()
    test_simple_window_asks_before_uninstalling()
    test_closing_discord()
    test_installer_window()
