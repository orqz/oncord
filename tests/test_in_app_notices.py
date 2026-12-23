# SPDX-License-Identifier: GPL-3.0-or-later
"""InAppNotices, the proxy's half: notices go to the Phoenix that draws them (native-notices.txt), or
become desktop notifications when none can. No real notifications."""

import datetime
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"  # no bridge thread, no live files
from helpers import remove, wait_for

import notices
import oncord
import oncord_api
import oncord_guilds
import oncord_native


def test_in_app_notices():
    TMP = Path(tempfile.mkdtemp())
    oncord.CONFIG = TMP / "settings.json"
    # the bridge's files, in the temp folder (never the real ~/.config/oncord)
    oncord_native.DIR = TMP / "oncord"
    oncord_native.ACTIVE = oncord_native.DIR / "native-active"
    oncord_native.NOTICES = oncord_native.DIR / "native-notices.txt"
    oncord_native.NOTICES_ACTIVE = oncord_native.DIR / "native-notices-active"
    oncord_native.DIR.mkdir(parents=True)
    assert not oncord.DESKTOP_ALERTS, "tests must never show real notifications by default"

    shown = []  # desktop notifications land here instead of the screen
    notices.desktop_notify = lambda text, title="oncord", action=None: shown.append((text, title, action)) or True
    oncord.restart_discord = lambda: None
    P = {p.NAME: p for p in oncord.PLUGINS}

    def lines():
        try:
            return oncord_native.NOTICES.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []

    def phoenix(pid):
        """What the native half writes: its pid on its first frame, 0 if it gave up."""
        if pid is None:
            remove(oncord_native.NOTICES_ACTIVE, missing_ok=True)
        else:
            oncord_native.NOTICES_ACTIVE.write_text(f"{pid}\n")

    def reset():
        shown.clear()
        remove(oncord_native.NOTICES, missing_ok=True)

    # the plugin
    p = P["InAppNotices"]
    assert p.NATIVE and p.ENABLED_BY_DEFAULT and p.RESTART_NEEDED is False
    assert oncord.is_enabled(p, oncord.settings())
    assert (ROOT / "plugins/in_app_notices/native.c").exists()
    print("plugin ok")

    # the bridge
    phoenix(None)
    assert not oncord_native.notices_active() and not oncord_native.notice("t", "b")
    assert lines() == [], "nothing written while no Phoenix draws them"
    phoenix(os.getpid())  # a running process
    assert oncord_native.notices_active()
    assert oncord_native.notice("oncord", "one\ttwo\nthree")
    assert oncord_native.notice("title only")
    assert lines() == ["oncord\tone two three", "title only\t"], lines()
    reset()
    assert oncord_native.notice("t", "x" * 5000)
    body = lines()[0].split("\t")[1]
    assert len(body) == oncord_native.NOTICE_CHARS and body.endswith("\u2026"), "a banner, not a page"
    phoenix(0)  # gave up (the overlay list wasn't what it expected)
    assert not oncord_native.notices_active() and not oncord_native.notice("x")
    phoenix(2**22 + 12345)  # a pid no process has
    assert not oncord_native.notices_active()
    # past NOTICES_MAX the file starts again (the C side reads it from the start)
    phoenix(os.getpid())
    oncord_native.NOTICES.write_text("x" * (oncord_native.NOTICES_MAX + 1))
    assert oncord_native.notice("fresh", "start")
    assert lines() == ["fresh\tstart"]
    # wait: a Phoenix that says so a little later still gets it
    reset()
    phoenix(None)
    threading.Timer(0.4, phoenix, args=(os.getpid(),)).start()
    t0 = time.monotonic()
    assert oncord_native.notice("late", "", wait=3.0)
    assert 0.3 < time.monotonic() - t0 < 2.5 and lines() == ["late\t"]
    phoenix(None)
    t0 = time.monotonic()
    assert not oncord_native.notice("never", "", wait=0.5) and time.monotonic() - t0 >= 0.5
    print("bridge ok")

    # show_notice: banner or desktop, never both
    reset()
    phoenix(os.getpid())
    assert oncord.show_notice("oncord", "hello")
    assert lines() == ["oncord\thello"] and shown == []
    reset()
    phoenix(None)  # unknown build, or the hook never ran: a desktop notification
    assert oncord.show_notice("oncord", "hello")
    assert lines() == [] and shown == [("hello", "oncord", None)]
    reset()
    assert not oncord.show_notice("oncord", "hello", in_app_only=True) and shown == []
    # switched off: desktop notifications again, even with a Phoenix that draws banners
    reset()
    phoenix(os.getpid())
    oncord.set_plugin("InAppNotices", False)
    assert oncord.show_notice("oncord", "hello") and lines() == [] and shown == [("hello", "oncord", None)]
    oncord.set_plugin("InAppNotices", True)
    # plugins: oncord_api.notice
    reset()
    assert oncord_api.notice("MyPlugin", "did a thing") and lines() == ["MyPlugin\tdid a thing"] and shown == []
    print("show_notice ok")

    # plugin messages and update notices (oncord_api.notify)
    reset()
    oncord_api.notify("**AddAttachments**: added `a.png`")
    assert lines() == ["oncord\tAddAttachments: added a.png"] and shown == [], (lines(), shown)
    oncord.updater.hooks["notify"]("oncord v9 is installed. Restart Discord to use it.")
    assert lines()[-1] == "oncord\toncord v9 is installed. Restart Discord to use it."
    reset()
    phoenix(None)
    oncord_api.notify("**X** happened")
    assert lines() == [] and shown == [("X happened", "oncord", None)]
    # what is written for a chat shows as plain text
    reset()
    phoenix(os.getpid())
    oncord_api.notify("**Bea** said `hi`:\n> snake_case 5 > 3\nhttps://x.y/a_b")
    oncord_api.notify("```json\n{}\n```")
    assert lines() == ["oncord\tBea said hi: snake_case 5 > 3 https://x.y/a_b", "oncord\t{}"], lines()
    oncord_guilds.on_dispatch("GUILD_CREATE", {"id": "5", "channels": [{"id": "50", "type": 0, "name": "general"}]})
    assert notices.plain("<#50> <#51> <@99> <https://x.y/a>") == "#general a channel someone https://x.y/a"
    oncord_guilds.on_dispatch("GUILD_ROLE_CREATE", {"guild_id": "5", "role": {"id": "60", "name": "Mods"}})
    assert notices.plain("<@&60> <@&61>") == "@Mods a role"
    when = datetime.datetime(2023, 11, 4, 9, 5, 7)
    at = int(when.timestamp())
    assert notices.plain(f"<t:{at}> <t:{at}:t> <t:{at}:d>") == "4 November 2023 09:05 09:05 04/11/2023"
    assert notices.plain(f"<t:{at}:F>, <t:{at}:T>") == "Saturday, 4 November 2023 09:05, 09:05:07"
    now = int(time.time())
    assert notices.plain(f"<t:{now - 90}:R>, <t:{now + 7205}:R>") == "1 minute ago, in 2 hours"
    assert notices.plain("<t:99999999999999999:f>") == "<t:99999999999999999:f>"
    print("plugin messages ok")

    # the restart prompt
    oncord.DESKTOP_ALERTS = True

    def prompt(name):
        oncord._restart_prompt["before"][name] = not oncord.is_enabled(P[name], oncord.load_settings())
        return oncord.send_restart_prompt()

    reset()
    oncord.set_plugin("ViewRaw", True)
    assert prompt("ViewRaw") == "Restart Discord to apply Copy Raw Data."
    assert lines() == ["oncord\tRestart Discord to apply Copy Raw Data."] and shown == []
    reset()
    phoenix(None)
    oncord.set_plugin("ViewRaw", False)
    text = prompt("ViewRaw")
    assert text == "Restart Discord to apply Copy Raw Data."
    assert lines() == [] and len(shown) == 1 and shown[0][0] == text and shown[0][2][0] == "Restart Discord"
    print("restart prompt ok")

    # "oncord loaded"
    n = sum(1 for p in oncord.PLUGINS if oncord.is_enabled(p, oncord.settings()))
    want = "oncord v{} loaded · {} plugin{} on".format(oncord.updater.current_version(), n, "" if n == 1 else "s")
    reset()
    phoenix(os.getpid())
    oncord._loaded["done"] = False
    assert oncord.loaded_notification() == want
    assert wait_for(lambda: lines()) and lines() == ["oncord\t" + want[len("oncord ") :]] and shown == []
    # Phoenix runs oncord's native side but hasn't drawn yet: it waits for it
    reset()
    phoenix(None)
    oncord_native.ACTIVE.write_text(f"{os.getpid()}\n")
    oncord._loaded["done"] = False
    assert oncord.loaded_notification() == want
    time.sleep(0.5)
    assert lines() == [] and shown == []
    phoenix(os.getpid())
    assert wait_for(lambda: lines()) and shown == []
    # no Phoenix with oncord's native side: straight to a desktop notification
    reset()
    phoenix(None)
    remove(oncord_native.ACTIVE)
    oncord._loaded["done"] = False
    assert oncord.loaded_notification() == want
    assert wait_for(lambda: shown, 1.0) and shown == [(want, "oncord", None)] and lines() == []
    oncord.DESKTOP_ALERTS = False
    print("loaded notification ok")
    print("all in-app notice tests passed")


def test_sign_in_checks():
    """The sign-in banners' node functions are optional: address 0 where a table lacks one. So each OS's
    ian_nodes must check every one it calls."""
    import re

    src = (ROOT / "plugins/in_app_notices/native.c").read_text(encoding="utf-8")
    parts = src[src.index("static uint8_t *ian_nstyle(") : src.index("static void *ian_nbanners(")]
    used = set(re.findall(r"NATIVE_AT\(ian_b, (IAN_\w+)\)", parts))
    assert {"IAN_NODE_STYLE", "IAN_NTEXT_STYLE", "IAN_NTEXT_COLOR", "IAN_NTEXT_SET"} <= used, used
    blocks = re.findall(r"ian_nodes = (b->fn\[IAN_AUTH_PAGE\][^;]*);", src)
    assert len(blocks) == 2, "one check for macOS, one for the others"
    for os_block in blocks:
        checked = set(re.findall(r"b->fn\[(IAN_\w+)\]\.addr", os_block))
        mac = "IAN_NTEXT_SET" in checked
        missing = {u for u in used if mac or not u.startswith("IAN_NTEXT")} - checked
        assert not missing, f"used unchecked: {missing}"
    print("sign-in checks ok")


if __name__ == "__main__":
    test_sign_in_checks()
    test_in_app_notices()
