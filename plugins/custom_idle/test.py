# SPDX-License-Identifier: GPL-3.0-or-later

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import presence  # noqa: E402

from parity_common import P, notes, set_setting, turn_on

import oncord
import oncord_api


def test_parity_custom_idle():
    idle = P["CustomIdle"]

    def cmd(a):
        return oncord.plugin_command("CustomIdle", a)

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
    assert back["status"] == "idle" and back["since"] == 123 and back["afk"] is True, back
    assert phoenix_sends(3, pres("dnd"))["status"] == "idle"
    assert len(notes) == 1 and notes[0].startswith("You're back") and "Stay idle" in notes[0]
    assert "online again" in cmd("back")
    assert phoenix_sends(3, pres("dnd"))["status"] == "dnd"
    assert "not being kept idle" in cmd("back")
    phoenix_sends(3, pres("idle", **AWAY))
    assert phoenix_sends(3, pres("dnd"))["status"] == "idle" and idle._held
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
    assert "30 minutes" in cmd("30") and idle.SETTINGS.store.idleTimeout == 30
    phoenix_sends(3, pres("dnd"))
    away = phoenix_sends(3, pres("idle", **AWAY))
    assert away["status"] == "dnd" and away["afk"] is False and away["since"] == 0, away
    assert len(started) == 1 and started[0].secs == 20 * 60
    phoenix_sends(3, pres("idle", **AWAY))
    assert len(started) == 1, "one timer"
    started[0].fn()
    assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "idle"
    assert phoenix_sends(3, pres("dnd"))["status"] == "idle", "remainInIdle"
    cmd("back")
    # coming back early cancels the timer
    phoenix_sends(3, pres("idle", **AWAY))
    t = started[-1]
    assert phoenix_sends(3, pres("dnd"))["status"] == "dnd" and t.cancelled
    assert phoenix_sends(3, pres("idle"))["status"] == "idle"

    assert "won't go idle" in cmd("never") and idle.SETTINGS.store.idleTimeout == 0
    phoenix_sends(3, pres("online"))
    assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "online"
    set_setting("CustomIdle", "idleTimeout", 5)  # shorter than Phoenix: idle at Phoenix's time
    assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "idle"
    cmd("back")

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
