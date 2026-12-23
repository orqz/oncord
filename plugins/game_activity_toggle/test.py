# SPDX-License-Identifier: GPL-3.0-or-later
"""GameActivityToggle: its setting and the presence it filters."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, set_setting, turn_on

import oncord
import oncord_api


def test_parity_game_activity_toggle():
    ga = P["GameActivityToggle"]
    assert ga.DESCRIPTION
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

    turn_on("GameActivityToggle")
    assert sends(3, pres()) == pres(), "on by default, like showCurrentGame"
    set_setting("GameActivityToggle", "showCurrentGame", False)
    assert resends
    assert sends(3, pres())["activities"] == [SONG, CUSTOM]
    assert sends(2, {"token": "x", "presence": pres()})["presence"]["activities"] == [SONG, CUSTOM]
    assert sends(1, {"x": 1}) == {"x": 1}
    set_setting("GameActivityToggle", "showCurrentGame", True)
    assert sends(3, pres()) == pres()
    turn_on()
    print("GameActivityToggle parity ok")


if __name__ == "__main__":
    test_parity_game_activity_toggle()
