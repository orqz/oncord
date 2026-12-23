# SPDX-License-Identifier: GPL-3.0-or-later
"""The message about a new Phoenix (tools/ci/discord_update.py), without the internet."""

import contextlib
import io
import json
import os
import sys
import tarfile
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import brotli

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "ci"))
import discord_update as du


def result(system, **more):
    r = {"system": system, "was": "2.0.9", "now": "2.0.10", "failed": False}
    return r | {"found": 3, "all": 3, "look": [], "hand": [], "page": True} | more


def quiet(do, *args):
    """(what it printed, the error it stopped with)"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            do(*args)
        except SystemExit as e:
            return out.getvalue(), str(e)
    return out.getvalue(), None


def test_answers():
    good = {
        "host_version": [2, 0, 10],
        "package_sha256": "a" * 64,
        "url": "https://stable.dl2.discordapp.net/x/2.0.10/full.distro",
    }
    assert du.parsed(good) == ("2.0.10", good["url"], "a" * 64)
    for bad in (
        {"host_version": "2.0.10"},
        {"host_version": [2, 0, "10\nnew=true"]},
        {"host_version": []},
        {"host_version": None},
        {"package_sha256": "../x"},
        {"package_sha256": None},
        {"url": "https://stable.dl2.discordapp.net/x/2.0.9/full.distro"},
        {"url": "http://stable.dl2.discordapp.net/x/2.0.10/full.distro"},
        {"url": "https://discordapp.net.example.com/x/2.0.10/full.distro"},
    ):
        try:
            du.parsed(good | bad)
        except (ValueError, TypeError):
            continue
        raise AssertionError(f"took {bad}")


def test_versions():
    assert all(du.order(du.known(s)) >= [2, 0, 101989] for s in du.SYSTEMS)
    now = {s: (du.known(s), "", "") for s in du.SYSTEMS}

    def latest(system):
        if now[system] is None:
            raise OSError("no answer")
        return now[system]

    du.latest = latest
    with tempfile.TemporaryDirectory() as tmp:
        assert quiet(du.versions, tmp)[0] == "check=\nunread=\n" and not os.listdir(tmp)
        # one system first, another one can't be read
        win = du.known("win") + ".1"
        now["win"], now["osx"] = (win, "", ""), None
        assert quiet(du.versions, tmp)[0] == "check=win\nunread=osx\n"
        placeholder = json.loads(Path(tmp, "win.json").read_text(encoding="utf-8"))
        assert placeholder["failed"] and "The check failed" in du.message([placeholder])
        # posted: quiet, also when Discord goes back to the build before. Then the next system
        Path(tmp, "told.json").write_text(json.dumps({"win": win}), encoding="utf-8")
        assert quiet(du.versions, tmp)[0] == "check=\nunread=osx\n"
        now["win"], now["osx"] = (du.known("win"), "", ""), (du.known("osx") + ".1", "", "")
        assert quiet(du.versions, tmp)[0] == "check=osx\nunread=\n"


def test_package():
    big = os.urandom(3_000_000)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, data in (("files/share/Discord", b"small"), ("files/a", big[:9]), ("files/x/MacOS/Discord", big)):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    du.SMALLEST = 1000
    with tempfile.TemporaryDirectory() as tmp:
        package = Path(tmp, "package")
        package.write_bytes(brotli.compress(buf.getvalue(), quality=1))
        assert Path(du.program(package, "Discord", f"{tmp}/out")).read_bytes() == big
        try:
            du.program(package, "Discord.exe", f"{tmp}/none")
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("found a program that isn't there")


def test_check():
    def stop(*_):
        raise SystemExit("OLD is no build that oncord's table knows")

    got = []

    def download(url, to, sha256):
        got.append((url, sha256))
        Path(to).touch()
        return to

    start = result("linux", failed=True, url="https://x/2.0.10/full.distro", sha256="new")
    du.download, du.program = download, lambda _package, _name, to: to
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp, "linux.json")
        for compare, failed in ((stop, True), (lambda *_: {"found": 1, "all": 2}, False)):
            du.compare = compare
            file.write_text(json.dumps(start), encoding="utf-8")
            error = quiet(du.check, "linux", tmp)[1]
            r = json.loads(file.read_text(encoding="utf-8"))
            assert r["failed"] == failed == bool(error)
            assert os.listdir(tmp) == ["linux.json"]
        assert r["found"] == 1
    assert got[:2] == [("https://x/2.0.9/full.distro", None), ("https://x/2.0.10/full.distro", "new")]


def test_message():
    text = du.message(
        [
            result("linux", found=1, look=["PinDMs"], hand=["BetterRoleDot"]),
            result("win", now="2.0.11", page=False, hand=["oncord"]),
            result("osx", failed=True),
        ]
    )
    assert text.startswith("**Discord updated: 2.0.10 / 2.0.11**")
    assert "1 of 3 parts found again\nNeeds a look: PinDMs\nNeeds to be fixed by hand: BetterRoleDot\n" in text
    assert text.count("oncord's own part changed") == 1 and text.count("by hand") == 1
    assert text.count("The check failed") == 1 and "**Mac** (2.0.9 → 2.0.10)\nThe check failed" in text
    assert " and 25 more" in du.message([result("win", hand=["a"] * 40)])
    long = [f"AVeryLongPluginName{n}" * 2 for n in range(40)]
    many = du.message([result(s, look=long, hand=long) for s in du.SYSTEMS])
    assert len(many) <= 2000 and many.count(" more") == 6 and many.endswith("weren't checked.")


def test_post():
    """With a webhook on this computer."""
    seen, answer = [], [200]

    class Hook(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.command, self.path, self.rfile.read(int(self.headers.get("Content-Length", 0)))))
            self.send_response(answer[0])
            self.send_header("Location", "/elsewhere")
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_POST = do_GET

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Hook)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    good = f"http://127.0.0.1:{server.server_port}/SECRET"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            told = Path(tmp, "told.json")
            told.write_text('{"osx": "2.0.8"}', encoding="utf-8")
            assert quiet(du.post, tmp)[1] == "nothing to post"
            Path(tmp, "win.json").write_text(json.dumps(result("win")), encoding="utf-8")

            os.environ.pop("WEBHOOK", None)
            assert "Windows" in quiet(du.post, tmp)[0]
            for hook, status in (
                *((good, s) for s in (302, 400, 404, 429, 500)),
                ("", 200),
                ("SECRET", 200),
                ("http://127.0.0.1:1/SECRET", 200),
                (good + " x", 200),
            ):
                os.environ["WEBHOOK"], answer[0] = hook, status
                for do in ((du.post, tmp), (du.webhook,)):
                    out, error = quiet(*do)
                    assert error and "SECRET" not in out + error, (hook, status, error)
            assert not any(path == "/elsewhere" for _, path, _ in seen)
            assert json.loads(told.read_text(encoding="utf-8")) == {"osx": "2.0.8"}

            seen.clear()
            os.environ["WEBHOOK"], answer[0] = good + "\n", 200
            assert quiet(du.webhook)[1] is None and quiet(du.post, tmp)[1] is None
            assert (
                seen[0] == ("GET", "/SECRET", b"") and seen[1][:2] == ("POST", "/SECRET?wait=true") and len(seen) == 2
            )
            sent = json.loads(seen[1][2])
            assert sent == {"content": du.message([result("win")]), "allowed_mentions": {"parse": []}}
            assert json.loads(told.read_text(encoding="utf-8")) == {"osx": "2.0.8", "win": "2.0.10"}
    finally:
        os.environ.pop("WEBHOOK", None)
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    test_answers()
    test_versions()
    test_package()
    test_check()
    test_message()
    test_post()
    print("discord update ok")
