# SPDX-License-Identifier: GPL-3.0-or-later
"""Restart prompt, "oncord loaded" notification, desktop notifications. No network, no real notifications."""

import json
import os
import sys
import tempfile
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"  # no bridge thread, no live files
from helpers import wait_for
from mitmproxy import websocket
from mitmproxy.test import tflow
from wsproto.frame_protocol import Opcode

import connections_page
import desktop
import notices
import oncord
import oncord_native


def test_core_prompts():
    oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
    # the native bridge's files in a temp folder too: no Phoenix draws banners here
    oncord_native.DIR = oncord.CONFIG.parent / "oncord"
    oncord_native.ACTIVE = oncord_native.DIR / "native-active"
    oncord_native.NOTICES = oncord_native.DIR / "native-notices.txt"
    oncord_native.NOTICES_ACTIVE = oncord_native.DIR / "native-notices-active"
    connections_page.hooks["native_page"] = lambda: False
    P = {p.NAME: p for p in oncord.PLUGINS}
    assert not oncord.DESKTOP_ALERTS, "tests must never show real notifications by default"

    # every desktop notification goes here instead of the screen
    shown = []
    real_desktop_notify = notices.desktop_notify
    notices.desktop_notify = lambda text, title="oncord", action=None: shown.append((text, title, action)) or True
    restarts = []
    oncord.restart_discord = lambda: restarts.append(1)  # what the hooks call

    def on(name):
        return (
            bool(json.loads(oncord.CONFIG.read_text(encoding="utf-8"))["plugins"].get(name))
            if oncord.CONFIG.exists()
            else False
        )

    # which switches need a restart: the default comes from the hooks
    assert oncord.restart_needed("ShowMeYourName") is True  # edits gateway events / answers
    assert oncord.restart_needed("CustomIdle") is False  # presence plugin: applied live
    assert oncord.restart_needed("NoTrack") is True  # has on_cdn
    assert oncord.restart_needed("TextReplace") is False  # outgoing requests + commands
    sm = P["ShowMeYourName"]
    saved = {h: getattr(sm, h) for h in oncord.ALL_HOOKS if hasattr(sm, h)}
    for h in saved:
        delattr(sm, h)
    assert oncord.restart_needed("ShowMeYourName") is True  # no hooks at all: native
    sm.on_command = lambda args: "x"
    assert oncord.restart_needed("ShowMeYourName") is False  # only a panel's buttons
    del sm.on_command
    for h, f in saved.items():
        setattr(sm, h, f)
    sm.RESTART_NEEDED = False
    assert oncord.restart_needed("ShowMeYourName") is False  # the plugin says so
    del sm.RESTART_NEEDED
    P["CustomIdle"].RESTART_NEEDED = True
    assert oncord.restart_needed("CustomIdle") is True
    del P["CustomIdle"].RESTART_NEEDED
    # plugins that only act on a click never prompt
    on_click = [
        "CopyFileContents",
        "CopyUserURLs",
        "FriendInvites",
        "ReverseImageSearch",
        "ShowConnections",
        "Translate",
        "UnsuppressEmbeds",
        "ViewRaw",
        "VoiceDownload",
        "petpet",
        "ServerInfo",
        "MemberCount",
        "PauseInvitesForever",
        "PermissionsViewer",
        "KeywordNotify",
    ]
    for n in on_click:
        assert P[n].RESTART_NEEDED is False and oncord.restart_needed(n) is False, n
    # every plugin with only on_command: live (a native half may need a restart)
    for p in oncord.PLUGINS:
        if [h for h in oncord.ALL_HOOKS if hasattr(p, h)] == ["on_command"] and not getattr(p, "NATIVE", False):
            assert oncord.restart_needed(p.NAME) is False, p.NAME

    assert oncord.restart_needed("NoSuchPlugin") is False
    print("restart needed ok")

    # restart prompt from the Settings page
    oncord.DESKTOP_ALERTS = True
    oncord.RESTART_DELAY = 0.3
    page = oncord_native.hooks["set_plugin"]
    assert page is oncord.set_plugin_from_page
    oncord.set_plugin("ShowMeYourName", True)
    page("ShowMeYourName", False)
    page("NoBlockedMessages", True)
    page("ViewRaw", True)  # command-only: not in the prompt
    page("CustomIdle", True)  # instant: not in the prompt
    page("ShowConnections", True)
    page("ShowConnections", False)  # flipped back: nothing to apply
    time.sleep(0.15)
    assert not shown, "waits until the switches stop"
    assert wait_for(lambda: shown)
    time.sleep(0.5)
    assert len(shown) == 1, shown
    text, title, action = shown[0]
    assert text == "Restart Discord to apply No Blocked Messages and Show Me Your Name.", text
    assert title == "oncord" and action[0] == "Restart Discord"
    action[1]()
    assert restarts == [1], "the notification's button restarts Discord"
    assert not on("ShowMeYourName") and on("NoBlockedMessages") and on("ViewRaw") and not on("ShowConnections")
    # only instant plugins flipped: no prompt at all
    shown.clear()
    page("CustomIdle", False)
    time.sleep(0.6)
    assert not shown
    # the Connections-page switches count as the Settings page too
    fr = types.SimpleNamespace(
        oncord_path="/users/@me/connections/domain/showmeyourname.oncord",
        method="PATCH",
        json=lambda: {"visibility": 1},
    )
    connections_page.on_connection_request(fr)
    assert on("ShowMeYourName")
    assert wait_for(lambda: shown) and shown[0][0] == "Restart Discord to apply Show Me Your Name.", shown
    shown.clear()
    # the alerts switch: tests and DESKTOP_ALERTS off never prompt
    oncord.DESKTOP_ALERTS = False
    page("NoBlockedMessages", False)
    time.sleep(0.6)
    assert not shown
    print("settings page restart prompt ok")

    # "oncord loaded"
    opts = {k: (label, v) for k, label, _d, v in oncord.options()}
    assert opts["load_notification"] == ("Notify me when oncord loads", True)
    oncord.DESKTOP_ALERTS = True

    def ready_through_gateway():
        f = tflow.twebsocketflow()
        f.metadata["oncord_gw"] = oncord.GatewayStream(None)
        m = websocket.WebSocketMessage(
            Opcode.TEXT, False, json.dumps({"op": 0, "t": "READY", "s": 1, "d": {"user": {"id": "42"}}}).encode()
        )
        f.websocket.messages.append(m)
        oncord.websocket_message(f)
        oncord.GATEWAYS.discard(f)

    shown.clear()
    ready_through_gateway()
    assert wait_for(lambda: shown)
    n = sum(1 for p in oncord.PLUGINS if oncord.is_enabled(p, oncord.settings()))
    want = "oncord v{} loaded · {} plugin{} on".format(oncord.updater.current_version(), n, "" if n == 1 else "s")
    assert shown == [(want, "oncord", None)], shown
    ready_through_gateway()  # a reconnect: no second one
    time.sleep(0.2)
    assert len(shown) == 1
    assert oncord.loaded_notification() is None
    # switched off: none
    oncord.set_option("motion", False)
    assert opts["motion"][1] is True and {k: v for k, _l, _d, v in oncord.options()}["motion"] is False
    oncord._loaded["done"] = False
    oncord.set_option("load_notification", False)
    assert json.loads(oncord.CONFIG.read_text(encoding="utf-8"))["load_notification"] is False
    assert {k: v for k, _l, _d, v in oncord.options()}["load_notification"] is False
    ready_through_gateway()
    time.sleep(0.2)
    assert len(shown) == 1
    oncord.set_option("load_notification", True)
    oncord._loaded["done"] = False
    assert oncord.loaded_notification() == want
    oncord.DESKTOP_ALERTS = False
    # the native page can flip it (it is one of the "@" options)
    assert any(
        line.startswith("@load_notification\t")
        for line in [f"@{k}\t{1 if v else 0}" for k, _l, _d, v in oncord_native.hooks["options"]()]
    )
    print("loaded notification ok")

    # desktop_notify on each OS (nothing is run)
    popen, which, real_name, run = (
        desktop.subprocess.Popen,
        desktop.shutil.which,
        desktop.os.name,
        desktop.subprocess.run,
    )
    launched = []
    desktop.subprocess.Popen = lambda args, **kw: launched.append((args, kw))
    # the Windows part runs on every OS; elsewhere the flag doesn't exist, so fake it
    fake_flag = not hasattr(desktop.subprocess, "CREATE_NO_WINDOW")
    if fake_flag:
        desktop.subprocess.CREATE_NO_WINDOW = 0x08000000
    try:
        # Windows: a hidden PowerShell toast, the texts only in environment variables
        desktop.os.name = "nt"
        desktop.shutil.which = (
            lambda c: r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" if c == "powershell" else None
        )
        nasty = 'v1 loaded · 3 plugins on"; Remove-Item C:\\ -Recurse; $(calc)'
        assert real_desktop_notify("**" + nasty + "**", action=("Restart", lambda: None))
        args, kw = launched[-1]
        assert args[0].endswith("powershell.exe") and "-NoProfile" in args and "Hidden" in args, args
        assert nasty not in " ".join(args), "the text never goes into the script"
        assert kw["env"]["ONCORD_TOAST_TEXT"] == nasty and kw["env"]["ONCORD_TOAST_TITLE"] == "oncord"
        assert kw["creationflags"] == desktop.subprocess.CREATE_NO_WINDOW
        assert "ToastNotificationManager" in desktop._TOAST_PS and "$env:ONCORD_TOAST_TEXT" in desktop._TOAST_PS
        # Linux: notify-send
        desktop.shutil.which = lambda c: "/usr/bin/notify-send" if c == "notify-send" else None
        desktop.os.name = "posix"
        assert real_desktop_notify("hi **there**")
        assert launched[-1][0] == ["notify-send", "-a", "oncord", "oncord", "hi there"], launched[-1][0]
        # Linux with a button: notify-send --action --wait, in a thread
        clicked = []
        desktop.subprocess.run = lambda args, **kw: types.SimpleNamespace(returncode=0, stdout="go\n")
        desktop._notify_send_action(
            "oncord", "Restart Discord to apply X.", ("Restart Discord", lambda: clicked.append(1))
        )
        assert clicked == [1]
        desktop.subprocess.run = lambda args, **kw: types.SimpleNamespace(
            returncode=0, stdout=""
        )  # closed, not clicked
        desktop._notify_send_action("oncord", "x", ("Restart Discord", lambda: clicked.append(1)))
        assert clicked == [1]
        n_before = len(launched)
        desktop.subprocess.run = lambda args, **kw: types.SimpleNamespace(returncode=1, stdout="")  # old notify-send
        desktop._notify_send_action("oncord", "x", ("Restart Discord", lambda: clicked.append(1)))
        assert len(launched) == n_before + 1 and launched[-1][0] == ["notify-send", "-a", "oncord", "oncord", "x"]
        # macOS: osascript, the texts as arguments
        desktop.shutil.which = lambda c: "/usr/bin/osascript" if c == "osascript" else None
        assert real_desktop_notify('say "hi"', title="oncord", action=("Restart", lambda: None))
        args = launched[-1][0]
        assert args[0] == "osascript" and args[-2:] == ['say "hi"', "oncord"] and 'say "hi"' not in " ".join(args[:-2])
        # nothing to show it with: no crash
        desktop.shutil.which = lambda c: None
        assert real_desktop_notify("x") is False
        # notify() uses it when Discord can't show a banner
        notices.notify("plugin alert")
        assert shown[-1] == ("plugin alert", "oncord", None)
    finally:
        desktop.subprocess.Popen, desktop.shutil.which, desktop.os.name, desktop.subprocess.run = (
            popen,
            which,
            real_name,
            run,
        )
        if fake_flag:
            del desktop.subprocess.CREATE_NO_WINDOW
    print("desktop notifications ok")
    print("ALL CORE PROMPT TESTS PASSED")


if __name__ == "__main__":
    test_core_prompts()
