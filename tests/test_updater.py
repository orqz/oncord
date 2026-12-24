# SPDX-License-Identifier: GPL-3.0-or-later
"""The updater, against a fake GitHub. No network."""

import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.request import url2pathname

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
from helpers import remove  # noqa: E402

import updater

# versions


def test_updater():
    assert updater.parse("v0.1.10") == (0, 1, 10)
    assert updater.newer("0.1.10", "0.1.9") and not updater.newer("0.1.2", "0.1.2")
    assert not updater.newer("garbage", "0.1.0")
    assert (
        updater.current_version()
        == (Path(__file__).resolve().parent.parent / "VERSION").read_text(encoding="utf-8").strip()
    )
    assert updater.install_kind() == "git"  # this checkout

    # test versions: after the release before them, before their own
    row = ["0.2.1", "0.2.2-beta.1", "0.2.2-beta.2", "0.2.2-beta.10", "0.2.2", "0.2.10-beta.1"]
    for i, a in enumerate(row):
        for k, b in enumerate(row):
            assert updater.newer(a, b) == (i > k), (a, b)
    assert not updater.newer("0.0.0-mac-test", "0.1.0") and not updater.newer("9.0.0-other", "0.1.0")
    assert updater.news("0.2.0-beta.3")[0][1] == updater.news("0.2.0")[0][1] != []

    def rel(tag, pre=False, draft=False):
        return {"tag_name": tag, "prerelease": pre, "draft": draft, "assets": []}

    page = [
        rel("v9.9.9", draft=True),
        rel("v9.0.0-odd", True),
        rel("v0.2.2-beta.1", True),
        rel("v0.2.1"),
        rel("v0.2.0"),
    ]
    assert updater.newest(page)["tag_name"] == "v0.2.2-beta.1"
    assert updater.newest([rel("v0.2.2")] + page)["tag_name"] == "v0.2.2"
    assert updater.newest([]) is None
    asked = []

    def fake_get(url, timeout=15):
        asked.append(url)
        return io.BytesIO(json.dumps(page if url == updater.API_ALL else page[3]).encode())

    real_get, updater._get = updater._get, fake_get
    assert updater.latest_release() == ("0.2.1", {}) and asked == [updater.API]  # off: full releases only
    updater.hooks["test_versions"] = lambda: True
    assert updater.latest_release() == ("0.2.2-beta.1", {}) and asked[1:] == [updater.API_ALL]
    updater.hooks["test_versions"] = lambda: False
    updater._get = real_get

    # too many questions from this address: the release page tells the version
    page_url = f"https://github.com/{updater.REPO}/releases/latest"
    real_urlopen, real_kind = updater.urllib.request.urlopen, updater.install_kind

    class Page(io.BytesIO):
        def geturl(self):
            return f"https://github.com/{updater.REPO}/releases/tag/v0.3.1"

    code = 403

    def limited(req, timeout=15):
        if req.full_url == page_url:
            return Page()
        raise updater.urllib.error.HTTPError(req.full_url, code, "no", {}, None)

    updater.urllib.request.urlopen = limited
    updater.install_kind = lambda: "linux"
    version, assets = updater.latest_release()
    assert version == "0.3.1" and assets["oncord-update-linux.tar.gz"].endswith(
        "/releases/download/v0.3.1/oncord-update-linux.tar.gz"
    )
    assert assets["SHA256SUMS"].endswith("/v0.3.1/SHA256SUMS")
    updater.install_kind = lambda: "git"
    assert updater.latest_release() == ("0.3.1", {})
    code = 500
    try:
        updater.latest_release()
        raise SystemExit("a broken GitHub isn't a limit")
    except updater.urllib.error.HTTPError:
        pass
    updater.urllib.request.urlopen, updater.install_kind = real_urlopen, real_kind

    # a fake GitHub
    tmp = Path(tempfile.mkdtemp(prefix="oncord-updater-test-"))

    def fake_release(version, assets, digest=None):
        """The files, and a SHA256SUMS that is right (or says `digest`) for each."""
        lines = []
        for name, url in assets.items():
            real = hashlib.sha256(Path(url2pathname(url[7:])).read_bytes()) if url.startswith("file:") else None
            lines.append(f"{digest or (real.hexdigest() if real else '0' * 64)}  {name}\n")
        (tmp / "SHA256SUMS").write_text("".join(lines))
        assets = {**assets, "SHA256SUMS": (tmp / "SHA256SUMS").as_uri()}
        updater.latest_release = lambda: (version, assets)

    notes = []
    updater.hooks.update(notify=lambda text, *button: notes.append(text), enabled=lambda: True)

    # a git checkout only says a new version is out (on Linux it can do more: test_git_update.py)
    updater.git_click = lambda: False
    fake_release("99.0.0", {"oncord-linux.tar.gz": "x"})
    updater.check_once()
    assert updater.status["state"] == "available"
    assert "git pull" in updater.about_lines()[1] and not notes

    fake_release(updater.current_version(), {})
    updater.check_once()
    lines = updater.about_lines()
    assert lines[0] == f"oncord v{updater.current_version()}" and lines[1].startswith(
        "You have the newest version, checked at "
    ), lines
    assert "!bunny party" in lines and "!do check_updates" in lines and "!beta" not in lines
    # then What's new for this version and the one before, from core/changelog.txt ("*" heading, "-" items)
    first = lines.index(f"*What's new in v{updater.current_version()}")
    told = [line for line in lines[first:] if not line.startswith("-")]
    assert len(told) == 2 and updater.order(told[1].split(" v")[1]) < updater.order(updater.current_version()), told
    assert lines[first + 1].startswith("-") and updater.news("0.0.0-none") == []

    # while a version waits for the restart: that version's changes, or none
    text = (
        "**Get it:** now\n\n## What's new\n\n- fix &lt;b> in `A`\n* **see** [this](https://x.invalid) for @\u2060me\n"
    )
    assert updater.listed(text) == ["fix <b> in A", "see this for @me"] and updater.listed(None) == []
    before, kind = dict(updater.status), updater.install_kind
    updater.release_notes["9.9.9"] = ["new thing"]
    updater.status.update(state="ready", latest="9.9.9")

    def shown():
        return [line for line in updater.about_lines() if line[0] in "*-"]

    updater.install_kind = lambda: "windows"
    assert shown() == ["*What's new in v9.9.9", "-new thing"], shown()
    updater.status.update(latest="9.9.8")
    assert shown() == []
    updater.install_kind = lambda: "linux"  # the new changelog.txt is in place
    updater.status.update(latest=updater.current_version())
    assert shown()[0] == f"*What's new in v{updater.current_version()}" and len(shown()) > 1
    updater.install_kind = kind
    updater.status.clear()
    updater.status.update(before)

    # a Linux release install gets updated in place
    root = tmp / "app"
    (root / ".venv").mkdir(parents=True)
    (root / ".venv" / "keep").write_text("venv")
    (root / "VERSION").write_text("0.1.0")
    (root / "old-file").write_text("old")
    (root / "preload").mkdir()
    lib = root / "preload" / "oncord_preload.so"
    lib.write_text("old library")
    # The in-place swap needs POSIX unlink and bash for install.sh. Windows installs use the setup (tested
    # below), so there the swap is faked and only the flow is checked.
    POSIX = os.name != "nt"
    if POSIX:
        held = open(lib)  # stands in for Phoenix having it mapped
    else:
        real_apply_linux = updater.apply_linux
        updater.apply_linux = lambda url, version, sha256=None: (root / "VERSION").write_text(version)

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for name, text in {
            "oncord/VERSION": "0.2.0",
            "oncord/oncord": "#!/bin/sh\n",
            "oncord/install.sh": 'echo installed > installed.txt\n[ "$1" != --prepare ] || cp -a "$2/.venv" .venv\n',
            "oncord/preload/oncord_preload.so": "new library",
        }.items():
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    (tmp / "oncord-linux.tar.gz").write_bytes(buf.getvalue())

    updater.ROOT = updater.BUNDLE = root
    updater.install_kind = lambda: "linux"
    fake_release("0.2.0", {"oncord-update-linux.tar.gz": (tmp / "oncord-linux.tar.gz").as_uri()})
    updater.check_once()
    assert updater.status["state"] == "ready", updater.status
    assert (root / "VERSION").read_text(encoding="utf-8") == "0.2.0"
    if POSIX:
        assert (root / ".venv" / "keep").read_text(encoding="utf-8") == "venv"  # Python environment kept
        assert (root / "installed.txt").exists()  # install.sh ran
        assert (root / "preload" / "oncord_preload.so").read_text(encoding="utf-8") == "new library"
        assert held.read() == "old library"  # the old one was replaced, not overwritten
    assert notes and "v0.2.0" in notes[0]
    assert "Restart Discord to use it" in updater.about_lines()[1] and "!apply" in updater.about_lines()

    # switched off: only says it's out
    notes.clear()
    updater.hooks["enabled"] = lambda: False
    fake_release("0.3.0", {"oncord-linux.tar.gz": "x"})
    updater.check_once()
    assert updater.status["state"] == "available" and not notes
    assert updater.about_lines()[1] == "v0.3.0 is out." and "!apply" in updater.about_lines()

    # Apply Update: downloads it even with automatic updates off, then restarts Discord
    restarts = []
    updater.hooks["restart"] = lambda: restarts.append(1)
    fake_release("0.3.0", {"oncord-update-linux.tar.gz": (tmp / "oncord-linux.tar.gz").as_uri()})
    updater.apply_now()
    assert updater.status["state"] == "restarting" and restarts == [1], updater.status
    assert "!apply" not in updater.about_lines()
    # nothing waiting: the button does nothing
    updater.status.update(state="current")
    updater.apply_now()
    assert restarts == [1]
    if not POSIX:
        updater.apply_linux = real_apply_linux

    # Windows: the installer waits for the next launch
    updater.hooks["enabled"] = lambda: True
    updater.UPDATE_DIR = tmp / "update"
    updater.PENDING = updater.UPDATE_DIR / "pending.json"
    updater.install_kind = lambda: "windows"
    (tmp / "setup.exe").write_bytes(b"MZ")
    fake_release("0.4.0", {"oncord-update-windows.exe": (tmp / "setup.exe").as_uri()})
    updater.check_once()
    exe = updater.pending_windows_update()
    assert exe and exe.name == "oncord-setup-0.4.0.exe" and exe.read_bytes() == b"MZ"
    assert json.loads(updater.PENDING.read_text(encoding="utf-8"))["version"] == "0.4.0"

    # a setup that isn't the one the release was published with
    for digest, state in (("0" * 64, "error"), (None, "ready")):
        remove(updater.PENDING, missing_ok=True)
        updater.status["state"] = "idle"
        exe.write_bytes(b"left over")
        fake_release("0.4.0", {"oncord-update-windows.exe": (tmp / "setup.exe").as_uri()}, digest)
        updater.check_once()
        assert updater.status["state"] == state and updater.PENDING.exists() == (state == "ready"), updater.status
        assert ("isn't the file" in updater.about_lines()[1]) == (state == "error")
    assert exe.read_bytes() == b"MZ"
    # GitHub's page can't say whether there is a list. None is fine up to v0.2.1, any other error isn't
    for code, version, expected in ((404, "0.2.1", None), (404, "0.2.2", "BadDownload"), (500, "0.2.1", "HTTPError")):

        def no_list(url, timeout=15):
            raise updater.urllib.error.HTTPError(url, code, "no", {}, None)

        real_get, updater._get = updater._get, no_list
        try:
            got = updater.published_sha256({"SHA256SUMS": "x"}, "a", version)
        except (updater.BadDownload, updater.urllib.error.HTTPError) as e:
            got = type(e).__name__
        assert got == expected, (code, version, got)
        updater._get = real_get

    # Smart App Control refuses the setup: oncord starts anyway, says so, and doesn't try all day
    def refused(*_a, **_kw):
        e = OSError("blocked")
        e.winerror = 4551
        raise e

    updater.BLOCKED = updater.UPDATE_DIR / "blocked.txt"
    popen, updater.subprocess.Popen = updater.subprocess.Popen, refused
    assert updater.start_pending(["/S"]) is False and not updater.PENDING.exists()
    updater.status["state"] = "idle"
    updater.check_once()
    assert updater.status["state"] == "error" and "Smart App Control" in updater.about_lines()[1]
    assert not updater.PENDING.exists() and updater.start_pending(["/S"]) is False
    os.utime(updater.BLOCKED, (1, 1))
    updater.check_once()
    assert updater.PENDING.exists() and updater.status["state"] == "ready"
    ran = []
    updater.subprocess.Popen = lambda cmd, **_kw: ran.append(cmd)
    assert updater.start_pending(["/S"]) is True and ran == [[str(exe), "/S"]] and not updater.PENDING.exists()
    updater.subprocess.Popen = popen
    updater.PENDING.write_text(json.dumps({"version": "0.4.0", "installer": str(exe)}))

    (root / "VERSION").write_text("0.4.0")  # after it installed
    assert updater.pending_windows_update() is None and not updater.PENDING.exists()

    # switched back to full releases: a test version still waiting is dropped, a release isn't
    fake_release("0.4.0", {})
    for version, stays in (("0.5.0-beta.1", False), ("0.5.0", True)):
        updater.PENDING.write_text(json.dumps({"version": version, "installer": str(exe)}))
        exe.write_bytes(b"MZ")
        updater.test_versions_changed(False)
        assert (updater.pending_windows_update() is not None) == stays, version
    remove(updater.PENDING)

    # macOS: the zip, through the same in-place update as Linux
    got = []
    real_apply = updater.apply_linux
    updater.apply_linux = lambda url, version, sha256=None: got.append((url, version))
    updater.install_kind = lambda: "macos"
    fake_release("0.5.0", {"oncord-linux.tar.gz": "linux-url", "oncord-macos.zip": "mac-url"})
    updater.check_once()
    assert got == [("mac-url", "0.5.0")] and updater.status["state"] == "ready", (got, updater.status)

    # the new oncord-update- name wins over the old one; the old one still works alone
    got.clear()
    fake_release("0.6.0", {"oncord-macos.zip": "old-url", "oncord-update-macos.zip": "new-url"})
    updater.check_once()
    assert got == [("new-url", "0.6.0")], got
    got.clear()
    updater.status["state"] = "idle"
    fake_release("0.7.0", {"oncord-macos.zip": "old-url"})
    updater.check_once()
    assert got == [("old-url", "0.7.0")], got
    updater.apply_linux = real_apply

    # GitHub unreachable
    def offline():
        raise OSError("no network")

    updater.latest_release = offline
    updater.check_once()
    assert updater.status["state"] == "error" and "GitHub" in updater.about_lines()[1]

    assert "!title Can't reach GitHub" in updater.about_lines() and "!do try_again" in updater.about_lines()

    # Try Again installs only where installing failed, whatever "Update automatically" says
    forced = []
    real_check, updater.check_once = (
        updater.check_once,
        lambda force=False: forced.append((force, updater.status["state"])),
    )
    updater.try_again()
    updater._fail("t", "h", "e")
    updater.try_again()
    assert forced == [(False, "checking"), (True, "checking")], forced
    updater.status["state"] = "ready"  # a check doesn't hide that a restart is due
    updater.check_now()
    assert forced[-1] == (False, "ready"), forced
    updater.check_once = real_check

    # the download's progress, in steps of 5 %
    seen = []
    updater.hooks["changed"] = lambda: seen.append(updater.status["percent"])
    updater.status.update(state="updating", latest="0.8.0", percent=None)
    for got_now in range(0, 1001, 10):
        updater._progress(got_now, 1000)
    updater._progress(5, 0)  # a server that doesn't say the size
    assert seen == list(range(5, 101, 5)), seen
    updater.hooks["changed"] = lambda: None

    # every state has a bunny and a headline, and its button does something
    import settings_page

    for state in ("checking", "current", "available", "updating", "ready", "restarting", "off", "error"):
        for kind in ("linux", "windows", "macos", "git"):
            updater.install_kind = lambda kind=kind: kind
            updater.status.update(state=state, latest="0.8.0", percent=None)
            bunny, title, _line, do, button = updater.strip()
            assert bunny and title and bool(do) == bool(button), (state, kind)
            assert not do or do in settings_page.PAGE_ACTIONS, do
            assert (do == "apply_update") == updater.can_apply(), (state, kind)

    print("ALL UPDATER TESTS PASSED")


if __name__ == "__main__":
    test_updater()
