# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, set_setting, turn_on

import oncord
import oncord_api


def test_parity_game_activity_toggle():
    ga = P["GameActivityToggle"]
    assert ga.DESCRIPTION
    s = ga.SETTINGS.defs
    assert s["oldIcon"]["type"] == "bool" and s["oldIcon"]["default"] is False
    assert s["oldIcon"]["description"] == "Draw the controller icon the way Discord used to"
    assert s["location"]["default"] == "PANEL" and s["location"]["options"] == [
        ("PANEL", "Beside the mic and headphone buttons"),
        ("TOOLBOX", "Vencord Toolbox"),
    ]
    assert s["location"]["description"] == "Where the switch goes"

    GAME = {"name": "Minecraft", "type": 0}
    SONG = {"name": "Spotify", "type": 2}
    CUSTOM = {"name": "Custom Status", "type": 4, "state": "hi"}

    def pres():
        return {"status": "online", "since": 0, "afk": False, "activities": [GAME, SONG, CUSTOM]}

    resends = []
    oncord_api.hooks["resend_presence"] = lambda: resends.append(1)

    def sends(op, d):
        oncord.apply_send(op, d)
        return d

    def cmd(a):
        return oncord.plugin_command("GameActivityToggle", a)

    turn_on("GameActivityToggle")
    assert sends(3, pres()) == pres(), "on by default, like showCurrentGame"
    assert cmd("status") == "Game activity is **on**."
    assert cmd("toggle") == "Game activity is **off**." and resends
    assert sends(3, pres())["activities"] == [SONG, CUSTOM]
    assert sends(2, {"token": "x", "presence": pres()})["presence"]["activities"] == [SONG, CUSTOM]
    assert sends(1, {"x": 1}) == {"x": 1}
    assert cmd("toggle") == "Game activity is **on**."
    assert sends(3, pres()) == pres()
    assert cmd("game off") == "Game activity is **off**."
    set_setting("GameActivityToggle", "oldIcon", "on")
    assert ga.SETTINGS.store.oldIcon is True and not ga.show_current_game()
    set_setting("GameActivityToggle", "location", "Vencord Toolbox")
    assert ga.SETTINGS.store.location == "TOOLBOX"
    assert cmd("game on") == "Game activity is **on**."
    assert cmd("") is None, "bare name still toggles the plugin"

    calls = []
    conns = [
        {"type": "spotify", "id": "sp1", "revoked": False, "show_activity": True},
        {"type": "github", "id": "g", "revoked": False},
    ]

    def fake_api(method, path, body=None, timeout=10):
        calls.append((method, path, body))
        return (200, conns) if method == "GET" else (200, {})

    ga.api = fake_api
    assert cmd("spotify") == "Share Spotify Activity is now **off**."
    assert calls[-1] == ("PATCH", "/users/@me/connections/spotify/sp1", {"show_activity": False})
    assert cmd("spotify on") == "Share Spotify Activity is now **on**."
    assert calls[-1][2] == {"show_activity": True}
    conns.append({"type": "spotify", "id": "sp2", "revoked": False})
    assert "exactly one" in cmd("spotify off")
    conns[-1]["revoked"] = True
    assert "**off**" in cmd("spotify off")
    turn_on()
    print("GameActivityToggle parity ok")


if __name__ == "__main__":
    test_parity_game_activity_toggle()
