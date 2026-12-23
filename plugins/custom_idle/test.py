# SPDX-License-Identifier: GPL-3.0-or-later
"""CustomIdle's timeout, staying idle and Exit Idle, and that Phoenix's own afk mark is never changed. No
network."""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import presence  # noqa: E402

from parity_common import ME, P, menu, notes, set_setting, shows, turn_on

import menus
import oncord
import oncord_api


def test_parity_custom_idle():
    idle = P["CustomIdle"]

    class Msg:
        def __init__(self, payload):
            self.content = json.dumps(payload).encode()

    def phoenix_sends(op, d):
        m = Msg({"op": op, "d": d})
        oncord.on_client_message(m)
        return json.loads(m.content)["d"]

    pres = presence

    AWAY = {"afk": True, "since": 123}

    # setting keys and defaults
    d = idle.SETTINGS.defs
    assert d["idleTimeout"]["type"] == "number" and d["idleTimeout"]["default"] == 10
    assert d["idleTimeout"]["description"] == "Minutes until you show as idle, 10 or more, or 0 for never"
    assert d["remainInIdle"]["type"] == "bool" and d["remainInIdle"]["default"] is True
    assert d["remainInIdle"]["description"] == "Keeps you idle after you come back, until you change it yourself"
    assert idle.DESCRIPTION

    # timers never really fire in the test
    started = []

    class FakeTimer:
        def __init__(self, secs, fn):
            self.secs, self.fn, self.cancelled = secs, fn, False
            started.append(self)

        def start(self):
            pass

        def cancel(self):
            self.cancelled = True

    idle.threading.Timer = FakeTimer

    turn_on("CustomIdle")
    # default 10 minutes == Phoenix's own: idle goes through as Phoenix sends it
    phoenix_sends(3, pres("dnd"))
    assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "idle" and not started
    # remainInIdle: coming back keeps you idle, with one notice
    notes.clear()
    back = phoenix_sends(3, pres("dnd"))
    assert back["status"] == "idle" and back["since"] == 123, back
    assert back["afk"] is False, "you're at the PC: your phone stays quiet, as Discord wants it"
    assert phoenix_sends(3, pres("dnd"))["status"] == "idle"
    assert len(notes) == 1 and notes[0].startswith("You're back") and "Exit Idle" in notes[0]
    # away from the PC again while kept idle: the phone may ring
    assert phoenix_sends(3, pres("dnd", afk=True)) == pres("idle", since=123, afk=True)
    # Exit Idle, only in your own menu and only while you're kept idle
    assert shows("user", "CustomIdle", "exit", ME) and not shows("user", "CustomIdle", "exit", "7")
    listed = [line for line in menus.menu_when_lines() if line[0] == "CustomIdle"]
    assert listed == [("CustomIdle", "exit", "user", ME)], listed
    assert "online" in menu("user", "CustomIdle", "exit", ME)
    assert not shows("user", "CustomIdle", "exit", ME) and phoenix_sends(3, pres("dnd"))["status"] == "dnd"
    assert not [line for line in menus.menu_when_lines() if line[0] == "CustomIdle"]
    phoenix_sends(3, pres("idle", **AWAY))
    phoenix_sends(3, pres("dnd"))
    # turning the setting off ends it
    assert idle._held
    set_setting("CustomIdle", "remainInIdle", False)
    assert not idle._held and phoenix_sends(3, pres("dnd"))["status"] == "dnd"
    set_setting("CustomIdle", "remainInIdle", True)
    # picking a different status yourself ends it
    phoenix_sends(3, pres("idle", **AWAY))
    assert phoenix_sends(3, pres("online"))["status"] == "online"
    # reconnecting ends it
    phoenix_sends(3, pres("online"))
    phoenix_sends(3, pres("idle", **AWAY))
    assert phoenix_sends(3, pres("online"))["status"] == "idle"
    assert phoenix_sends(2, {"token": "x", "presence": pres("online")})["presence"]["status"] == "online"

    # remainInIdle off: back online straight away
    set_setting("CustomIdle", "remainInIdle", False)
    phoenix_sends(3, pres("online"))
    phoenix_sends(3, pres("idle", **AWAY))
    assert phoenix_sends(3, pres("online"))["status"] == "online"
    set_setting("CustomIdle", "remainInIdle", True)

    # idleTimeout 30: hidden for 20 more minutes after Phoenix's 10
    set_setting("CustomIdle", "idleTimeout", 30)
    phoenix_sends(3, pres("dnd"))
    away = phoenix_sends(3, pres("idle", **AWAY))
    assert away["status"] == "dnd" and away["since"] == 0, away
    assert away["afk"] is True, "you are away: only the idle status is held back"
    assert len(started) == 1 and started[0].secs == 20 * 60
    phoenix_sends(3, pres("idle", **AWAY))
    assert len(started) == 1, "one timer"
    started[0].fn()
    assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "idle"
    assert phoenix_sends(3, pres("dnd"))["status"] == "idle", "remainInIdle"
    idle.exit_idle()
    # coming back early cancels the timer
    phoenix_sends(3, pres("idle", **AWAY))
    t = started[-1]
    assert phoenix_sends(3, pres("dnd"))["status"] == "dnd" and t.cancelled
    # picking Idle yourself still works, and leaving and coming back then changes nothing
    notes.clear()
    for own in (pres("idle"), pres("idle", **AWAY), pres("idle")):
        assert phoenix_sends(3, dict(own)) == own
    assert not notes and not idle._held

    # 0: never idle on your own
    set_setting("CustomIdle", "idleTimeout", 0)
    phoenix_sends(3, pres("online"))
    assert phoenix_sends(3, pres("idle", **AWAY)) == pres("online", afk=True)
    # an inactive timeout below 10 minutes: Phoenix marks you away before you're idle, and that goes out as it is
    for minutes in (0, 10, 30):
        set_setting("CustomIdle", "idleTimeout", minutes)
        assert phoenix_sends(3, pres("online", afk=True)) == pres("online", afk=True)
    set_setting("CustomIdle", "idleTimeout", 5)  # shorter than Phoenix: idle at Phoenix's time
    assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "idle"
    phoenix_sends(3, pres("online"))
    assert idle._held
    idle.on_switch(False)  # nothing is left over for when it's switched on again
    assert not idle._held and phoenix_sends(3, pres("online"))["status"] == "online"

    # the old `minutes` config is migrated
    oncord_api.save_config("CustomIdle", {"minutes": 0})
    phoenix_sends(3, pres("online"))
    assert idle.SETTINGS.store.idleTimeout == 0 and "minutes" not in oncord_api.config("CustomIdle")
    oncord_api.save_config("CustomIdle", {"minutes": 15})
    phoenix_sends(3, pres("online"))
    assert idle.SETTINGS.store.idleTimeout == 25
    turn_on()
    print("CustomIdle parity ok")


if __name__ == "__main__":
    test_parity_custom_idle()
