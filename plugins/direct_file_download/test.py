# SPDX-License-Identifier: GPL-3.0-or-later
"""DirectFileDownload: which links it takes, and how the file is saved. The CDN is a local server."""

import http.server
import os
import pathlib
import sys
import threading

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from helpers import temp_home, temp_xdg, wait_for  # noqa: E402

temp_xdg()
os.environ["USERPROFILE"] = str(temp_home())  # the saved files go there
import check_native  # noqa: E402
from native_c import NATIVE, function, run  # noqa: E402

from parity_common import P, turn_on  # noqa: E402

import downloads  # noqa: E402

CDN = "https://cdn.discordapp.com/attachments/1/2/"


def test_native():
    ours, theirs = (check_native.native_plugins()[n] for n in ("direct_file_download", "open_in_app"))
    for system, builds in theirs["os"].items():
        for build, table in builds.items():
            mine = ours["os"][system][build]
            assert mine["fn"]["DFD_HAND"] == table["fn"]["OIA_HAND"], (system, build)
            assert mine["start"]["DFD_HAND"] == table["start"]["OIA_HAND"], (system, build)
    src = (ROOT / "plugins/direct_file_download/native.c").read_text(encoding="utf-8")
    code = (
        "#include <stdio.h>\n#include <string.h>\n#include <stddef.h>\n"
        + "\n".join(function((NATIVE / "links.h").read_text(encoding="utf-8"), n) for n in ("lk_starts", "lk_scheme"))
        + "\n"
        + function(src, "dfd_is_file")
        + '\nint main(int c, char **v) { for (int i = 1; i < c; i++) printf("%d", dfd_is_file(v[i], strlen(v[i]))); }'
    )
    takes = (
        CDN + "a.zip?ex=1&is=2",
        CDN + "notes.txt",
        CDN + "a",
        "https://media.discordapp.net/ephemeral-attachments/1/2/a.pdf",
    )
    leaves = (
        CDN + "a.png?ex=1",
        CDN + "a.MP4",
        "https://cdn.discordapp.com/avatars/1/2/a.zip",
        "https://cdn.discordapp.com.evil.test/attachments/1/2/a.zip",
        "https://cdn.discordapp.com@evil.test/attachments/1/2/a.zip",
        "http://cdn.discordapp.com/attachments/1/2/a.zip",
        CDN + "a b.zip",
        "https://cdn.discordapp.com",
        "x",
        "",
    )
    got = run(code, *takes, *leaves)
    assert got is None or got.strip() == "1" * len(takes) + "0" * len(leaves), got


def test_names():
    name = P["DirectFileDownload"].file_name
    assert name(CDN + "my%20file.zip?ex=1") == "my file.zip"
    for bad in ("https://evil.test/attachments/1/2/a", "file:///etc/passwd", CDN, "", "https://[", CDN[:26] + ":1/a"):
        assert name(bad) is None, bad
    safe = downloads.safe_name
    assert safe("../../x.sh") == "_.._x.sh" and safe("a\\b:c.txt") == "a_b_c.txt" and safe("...") == "file"
    assert safe("CON.txt") == "_CON.txt" and safe("photo\u202egnp.exe") == "photo_gnp.exe"
    assert len(safe("a" * 400 + ".zip")) == 150 and safe("a" * 400 + ".zip").endswith(".zip")


def test_save():
    dfd = P["DirectFileDownload"]
    turn_on("DirectFileDownload")

    class Cdn(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if "gone" in self.path:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("content-length", "9" if "cut" in self.path else "5")
            self.end_headers()
            self.wfile.write(b"hello")

        def log_message(self, *_):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Cdn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    here = pathlib.Path.home() / "Downloads"
    here.mkdir(exist_ok=True)
    said, opened = [], []
    real = downloads.save
    downloads.save = lambda url, name: real(url.replace("https://cdn.discordapp.com", local), name)
    local = f"http://127.0.0.1:{server.server_port}"
    dfd.notify, dfd.open_link = said.append, opened.append
    try:
        dfd.on_command(CDN + "a.txt?ex=1")
        assert wait_for(lambda: said) and said.pop() == "Saved a.txt in Downloads."
        dfd.on_command(CDN + "a.txt?ex=1")
        assert wait_for(lambda: said) and said.pop() == "Saved a (2).txt in Downloads."
        assert (here / "a (2).txt").read_bytes() == b"hello"
        for broken in ("gone.txt", "cut.txt"):
            dfd.on_command(CDN + broken)
            assert wait_for(lambda: opened) and opened.pop() == CDN + broken
        dfd.on_command("https://evil.test/attachments/1/2/a.txt")
        assert wait_for(lambda: not dfd.busy)
        assert sorted(p.name for p in here.iterdir()) == ["a (2).txt", "a.txt"], list(here.iterdir())
        assert not said and not opened, (said, opened)
        for file in here.iterdir():
            file.unlink()
        here.rmdir()
        dfd.on_command(CDN + "a.txt")
        assert wait_for(lambda: said) and said.pop() == "Saved a.txt in your home folder."
    finally:
        downloads.save = real
        server.shutdown()


if __name__ == "__main__":
    test_native()
    test_names()
    test_save()
    print("DirectFileDownload ok")
