# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, notes, send, sent, set_setting, turn_on  # noqa: F401

import oncord


def test_parity_auto_dnd_while_playing():
    N = "AutoDndWhilePlaying"
    pl = P[N]
    turn_on(N)

    assert pl.DESCRIPTION
    d = pl.SETTINGS.defs["statusToSet"]
    assert d["type"] == "select" and d["default"] == "dnd" and d["description"] == "Your status while a game runs"
    assert d["options"] == [
        ("online", "Online"),
        ("idle", "Idle"),
        ("dnd", "DND (no notifications)"),
        ("invisible", "Invisible"),
    ]
    assert pl.SETTINGS.store.statusToSet == "dnd"

    GAME = {"name": "Minecraft", "type": 0}
    SONG = {"name": "Spotify", "type": 2}

    def phoenix(status, acts=(GAME,), op=3):
        p = {"status": status, "since": 0, "afk": False, "activities": list(acts)}
        d = {"token": "x", "presence": p} if op == 2 else p
        oncord.apply_send(op, d)
        return p["status"]

    # default: any status but invisible becomes dnd while a game runs
    assert phoenix("online") == "dnd"
    assert phoenix("idle") == "dnd"
    assert phoenix("dnd") == "dnd"
    assert phoenix("invisible") == "invisible"
    assert phoenix("online", op=2) == "dnd", "identify's first presence too"
    # no game: your own status
    assert phoenix("online", acts=[SONG]) == "online"
    assert phoenix("idle", acts=[]) == "idle"

    set_setting(N, "statusToSet", "Idle")
    assert pl.SETTINGS.store.statusToSet == "idle"
    assert phoenix("online") == "idle" and phoenix("dnd") == "idle" and phoenix("invisible") == "invisible"
    set_setting(N, "statusToSet", "invisible")
    assert phoenix("online") == "invisible" and phoenix("dnd") == "invisible"
    set_setting(N, "statusToSet", "online")
    assert phoenix("dnd") == "online" and phoenix("idle") == "online" and phoenix("invisible") == "invisible"

    turn_on()
    assert phoenix("online") == "online", "off: unchanged"
    print("AutoDndWhilePlaying parity ok")


if __name__ == "__main__":
    test_parity_auto_dnd_while_playing()
