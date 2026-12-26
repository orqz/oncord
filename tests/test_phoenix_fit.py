# SPDX-License-Identifier: GPL-3.0-or-later
"""After a Discord update: the notice about what doesn't fit, once per Phoenix version, and a plugin that keeps
failing."""

import json
import os
import subprocess
import sys
import types

from helpers import wait_for

from parity_common import ROOT  # noqa: F401  (loads oncord with temp folders)

import connections_page
import gateway
import logs
import notices
import oncord
import oncord_native
import phoenix_fit
import plugin_loader
import plugin_switch
import settings_store

DIR = oncord_native.DIR
DIR.mkdir(parents=True, exist_ok=True)
shown = []
notices.show_notice = lambda title, body="", in_app_only=False, wait=0.0: shown.append((title, body)) or True
phoenix_fit.in_canary = lambda: False  # not what this machine has
LATER = "oncord still runs. Until its next update, switch plugins in Settings > Connected Apps."


def phoenix(version, *off, page=True, pid=None):
    """As the native side writes it."""
    lines = [f"{pid or os.getpid()}\t{version}\t{int(page)}", *off]
    (DIR / "native-fit.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def switched_on(*names, **more):
    on = {p.NAME: p.NAME in names for p in plugin_loader.PLUGINS}
    settings_store.CONFIG.write_text(json.dumps({"plugins": on, "load_notification": False, **more}), encoding="utf-8")


def ready():
    shown.clear()
    text = phoenix_fit.on_ready()
    if text:
        assert wait_for(lambda: shown and phoenix_fit._told()), text
        assert shown == [("Discord Canary" if phoenix_fit.in_canary() else "Discord updated", text)], shown
    return text


def ended_pid():
    p = subprocess.Popen([sys.executable, "-c", ""])
    p.wait()
    return p.pid


def test_nothing_to_say():
    notices.DESKTOP_ALERTS = True
    switched_on("PinDMs")
    assert oncord_native.fit() is None and ready() is None, "a native side that writes no file"
    phoenix("2.0.1")
    assert oncord_native.active() and ready() is None, "everything fits"
    phoenix("2.0.1", "Oneko", "CallTimer")
    assert ready() is None, "neither is switched on"
    phoenix("2.0.1", "MessageLogger")
    switched_on("MessageLogger")
    assert ready() is None and not phoenix_fit.is_off("MessageLogger"), "it goes on without its native part"


def test_some_plugins():
    phoenix("2.0.2", "PinDMs", "Oneko", "ContextMenuAPI", "CallTimer")
    switched_on("PinDMs", "ContextMenuAPI", "ClearURLs", "CallTimer")
    text = "These oncord plugins are off until oncord's next update: Call Timer, Pin DMs and Context Menus. "
    said = ready()
    assert said == text + "The rest works.", said
    assert ready() is None, "once"
    phoenix("2.0.2", "PinDMs", "Oneko", pid=os.getppid())
    assert ready() is None, "not at the next start of the same version either"
    phoenix("2.0.3", "PinDMs", "Oneko")
    assert ready() == "This oncord plugin is off until oncord's next update: Pin DMs. The rest works."


def test_discord_canary():
    """New almost every day: one notice for all of its versions."""
    phoenix_fit.in_canary = lambda: True
    try:
        switched_on("PinDMs")
        phoenix("2.0.9", "PinDMs", page=False)
        text = "Not everything of oncord works in Discord Canary. Switch plugins in Settings > Connected Apps. "
        said = ready()
        assert said == text + "Off here: oncord's own page and Pin DMs.", said
        phoenix("2.0.10", "PinDMs", page=False)
        assert ready() is None
        shown.clear()
        assert phoenix_fit.rows_missing("no row there") is None and not wait_for(lambda: shown, 0.3)
        phoenix_fit._told_file().unlink()
        said = phoenix_fit.rows_missing("no row there")
        assert said == text + "Off here: oncord's own page and Pin DMs." and wait_for(lambda: shown)
        assert shown == [("Discord Canary", said)] and wait_for(lambda: phoenix_fit._told() == "canary")
        phoenix("2.0.11", "PinDMs", page=False)
        assert ready() is None and phoenix_fit.rows_missing("no row there") is None
    finally:
        phoenix_fit.in_canary = lambda: False
    assert ready() == LATER + " Off until then: oncord's own page, Pin DMs.", "back in the normal Discord"
    assert wait_for(lambda: phoenix_fit._told() == "canary\n2.0.11"), "Canary's notice doesn't come again"
    phoenix_fit._told_file().unlink()


def test_not_shown_is_not_told():
    phoenix("2.0.4", "PinDMs")
    real, notices.show_notice = notices.show_notice, lambda *a, **k: False
    assert phoenix_fit.on_ready() and not wait_for(lambda: phoenix_fit._told() == "2.0.4", 0.3)
    notices.show_notice = real
    assert ready()


def test_unknown_phoenix():
    native = [p.NAME for p in plugin_loader.PLUGINS if getattr(p, "NATIVE", False)]
    (DIR / "native-active").write_text(f"{os.getpid()}\n")  # an old one, whose pid is in use again
    (DIR / "native-notices-active").write_text(f"{os.getpid()}\n")
    phoenix("2.0.5", *native, "QuickCSS", "ClientTheme", page=False)
    assert not oncord_native.active() and not oncord_native.notices_active()
    switched_on("PinDMs", "Oneko", "CallTimer", "ClientTheme", "TypingTweaks", "GifPaste", "ClearURLs", "InAppNotices")
    assert ready() == LATER + (
        " Off until then: oncord's own page, Call Timer, Client Theme, GIF Paste, Oneko, Pin DMs and 2 more."
    )
    phoenix("2.0.6", *native, page=False)
    switched_on("PinDMs")
    assert ready() == LATER + " Off until then: oncord's own page, Pin DMs."
    phoenix("2.0.7", *native, page=False)
    switched_on("ClearURLs")
    assert ready() == LATER + " oncord's own page is off."


def test_again():
    """The search for oncord's places wasn't done in time: a restart helps, so nothing is said to wait for an update."""
    phoenix("2.0.8", "PinDMs", page=False)
    file = DIR / "native-fit.txt"
    file.write_text(file.read_text(encoding="utf-8").replace("\t0\n", "\tagain\n"), encoding="utf-8")
    switched_on("PinDMs")
    shown.clear()
    phoenix_fit._seen["pid"] = None
    assert phoenix_fit.on_ready() == phoenix_fit.AGAIN and "Restart Discord once" in phoenix_fit.AGAIN
    assert wait_for(lambda: shown == [("Discord updated", phoenix_fit.AGAIN)])
    assert phoenix_fit.on_ready() is None, "not at every reconnect"
    assert "2.0.8" not in phoenix_fit._told(), "what stays off after that is still said"


def test_rows_missing():
    import settings_page

    def requested(line):
        shown.clear()
        oncord_native.REQUESTS.write_text(line, encoding="utf-8")
        before = logs.LOG_FILE.stat().st_size
        oncord_native.apply_requests()
        return logs.LOG_FILE.read_bytes()[before:].decode("utf-8")

    assert {"no_page_rows", "no_last_row"} < set(settings_page.PAGE_ACTIONS)
    phoenix("2.0.71", "PinDMs")
    switched_on("PinDMs")
    assert ready(), "the notice about the plugin came first"
    phoenix("2.0.71", "PinDMs", page=False)
    log = requested("*no_page_rows\n")
    assert "Phoenix 2.0.71: Settings was opened, but oncord's rows couldn't be added: no row there" in log, log
    assert wait_for(lambda: shown), "told about the plugin isn't told about the rows"
    assert shown == [("oncord", LATER + " Off until then: oncord's own page, Pin DMs.")], shown
    assert wait_for(lambda: len(phoenix_fit._told().splitlines()) == 2), phoenix_fit._told()
    log = requested("*no_last_row\n")
    assert "couldn't be added: the Log Out row never came" in log, "the log has it each time"
    assert not wait_for(lambda: shown, 0.3) and ready() is None, "the notice comes once"
    phoenix("2.0.72", page=False)
    requested("*no_page_rows\n")
    assert wait_for(lambda: shown and phoenix_fit._told() == "2.0.72 without rows")
    assert ready() is None, "a reconnect doesn't say it again"


def test_themes():
    import themes

    phoenix("2.0.8", "QuickCSS", "ClientTheme")
    (themes.folder() / "night.css").write_text(":root { --background-base-low: #000 }", encoding="utf-8")
    switched_on(themes=["night.css"])
    assert ready() == "This oncord plugin is off until oncord's next update: Themes. The rest works.", shown


def test_switches_on_connections():
    phoenix("2.0.9", "PinDMs", "MessageLogger", page=False)
    switched_on("PinDMs")
    cards = [{"type": "github", "id": "1", "name": "me"}]
    assert connections_page.on_connections_response(cards) and cards[-1]["id"] == "1"
    named = {c["id"]: c["name"] for c in cards}
    assert named["pindms.oncord"] == "Pin DMs: Off with this Discord version, until an oncord update"
    assert "Off with" not in named["messagelogger.oncord"] and "Off with" not in named["clearurls.oncord"]
    phoenix("2.0.9")
    assert connections_page.on_connections_response([]) is False, "the page is in"


def test_only_a_running_phoenix_counts():
    phoenix("2.1.0", "PinDMs")
    assert oncord_native.fit().version == "2.1.0"
    phoenix("2.1.0", page=False, pid=ended_pid())  # a second Discord, which handed over and quit
    assert oncord_native.fit().off == {"PinDMs"} and oncord_native.active()
    oncord_native._last_fit["fit"] = None
    assert oncord_native.fit() is None
    for broken in ("", "x\ty\tz\n", "1\n", f"{'9' * 30}\t1\t1\n"):
        (DIR / "native-fit.txt").write_text(broken)
        assert oncord_native.fit() is None, broken


def failing(event, data):
    raise KeyError("author")


def test_a_plugin_that_keeps_failing():
    phoenix("2.2.0")
    switched_on("ClearURLs", "ViewRaw", "NoTrack")
    phoenix_fit.on_ready()
    plugin = plugin_loader.find("ViewRaw")
    plugin.on_dispatch, saved = failing, getattr(plugin, "on_dispatch", None)
    states, oncord_native.write_state = [], lambda: states.append(1)
    plugin_switch.RESTART_DELAY = 0.05
    before = logs.LOG_FILE.stat().st_size
    try:
        shown.clear()
        plugin_loader._active = plugin_loader.ActivePlugins({})
        for i in range(500):
            data = {"id": str(i)}
            assert gateway._dispatch("TEST_EVENT", data) is False and data == {"id": str(i)}, "Discord gets its event"
        assert wait_for(lambda: shown)
        text = "Copy Raw Data keeps failing and is off until you restart Discord. The rest works."
        assert shown == [("oncord", text)] and states, shown
        crashes = [
            line
            for line in logs.LOG_FILE.read_bytes()[before:].decode("utf-8").splitlines()
            if "ViewRaw crashed" in line
        ]
        assert len(crashes) == 4 and "(time 10)" in crashes[-1], crashes
        assert not plugin_loader.is_on("ViewRaw") and plugin_loader.is_on("ClearURLs")
        assert json.loads(settings_store.CONFIG.read_text(encoding="utf-8"))["plugins"]["ViewRaw"], "only for now"

        phoenix("2.2.0", pid=os.getppid())
        phoenix_fit.on_ready()
        assert plugin_loader.is_on("ViewRaw")
        for _ in range(plugin_loader.MOST_ERRORS):
            plugin_loader.failed(plugin)
        assert not plugin_loader.is_on("ViewRaw")
        plugin_switch.set_plugin("ViewRaw", True)
        assert plugin_loader.is_on("ViewRaw")
    finally:
        if saved:
            plugin.on_dispatch = saved
        else:
            del plugin.on_dispatch


def test_a_few_errors_are_fine():
    now = [0.0]
    real, plugin_loader.time = plugin_loader.time, types.SimpleNamespace(monotonic=lambda: now[0])
    try:
        for _ in range(100):  # one every 20 seconds
            now[0] += 20
            plugin_loader.failed(types.SimpleNamespace(NAME="Rare"))
        assert not plugin_loader.is_stopped("Rare")
    finally:
        plugin_loader.time = real


if __name__ == "__main__":
    assert oncord.PLUGINS
    test_nothing_to_say()
    test_some_plugins()
    test_discord_canary()
    test_not_shown_is_not_told()
    test_unknown_phoenix()
    test_rows_missing()
    test_themes()
    test_switches_on_connections()
    test_only_a_running_phoenix_counts()
    test_a_plugin_that_keeps_failing()
    test_a_few_errors_are_fine()
    print("phoenix fit ok")
