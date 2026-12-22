# SPDX-License-Identifier: GPL-3.0-or-later

import copy
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api


def test_parity_ignore_activities():
    N = "IgnoreActivities"
    pl = P[N]
    resends = []
    oncord_api.hooks["resend_presence"] = lambda: resends.append(1)

    def cmd(a):
        return oncord.plugin_command(N, a)

    GAME = {"name": "Minecraft", "type": 0}
    RPC = {"name": "Hollow Knight", "type": 0, "application_id": "111"}
    STREAM = {"name": "Twitch", "type": 1}
    SONG = {"name": "Spotify", "type": 2}
    WATCH = {"name": "YouTube", "type": 3, "application_id": "333"}
    COMP = {"name": "Arena", "type": 5}
    CUSTOM = {"name": "Custom Status", "type": 4, "state": "hi"}
    ALL = [GAME, RPC, STREAM, SONG, WATCH, COMP, CUSTOM]

    def shown(op=3):
        d = {"status": "online", "since": 0, "afk": False, "activities": copy.deepcopy(ALL)}
        if op == 2:
            d = {"token": "x", "presence": d}
        oncord.apply_send(op, d)
        return (d["presence"] if op == 2 else d)["activities"]

    s = pl.SETTINGS
    assert pl.DESCRIPTION
    assert list(s.defs) == [
        "listMode",
        "idsList",
        "namesList",
        "ignorePlaying",
        "ignoreStreaming",
        "ignoreListening",
        "ignoreWatching",
        "ignoreCompeting",
    ]
    assert s.defs["listMode"]["options"] == [(0, "Whitelist"), (1, "Blacklist")]
    assert s.defs["listMode"]["description"] == "Whether the listed activities always show or never do"
    assert s.defs["ignoreListening"]["description"] == "Hides Spotify and other music"
    assert all("label" in d for d in s.defs.values())

    turn_on(N)
    assert s.store.listMode == 0 and s.store.idsList == "" and not s.store.ignorePlaying
    assert shown() == ALL, "defaults: nothing hidden"

    # each type toggle, and each resends presence
    for key, gone in [
        ("ignorePlaying", [GAME, RPC]),
        ("ignoreStreaming", [STREAM]),
        ("ignoreListening", [SONG]),
        ("ignoreWatching", [WATCH]),
        ("ignoreCompeting", [COMP]),
    ]:
        n = len(resends)
        set_setting(N, key, True)
        assert len(resends) == n + 1, key
        assert shown() == [a for a in ALL if a not in gone], key
        assert shown(op=2) == [a for a in ALL if a not in gone], key + " (identify)"
        set_setting(N, key, False)
    assert shown() == ALL

    # idsList: spaces, blanks and repeats in it don't matter
    set_setting(N, "idsList", " 111,333, ,111 ")
    # Whitelist: ids in the list beat the type toggles
    set_setting(N, "ignorePlaying", True)
    assert shown() == [RPC, STREAM, SONG, WATCH, COMP, CUSTOM]
    # Blacklist: ids in the list are hidden whatever the toggles
    set_setting(N, "ignorePlaying", False)
    n = len(resends)
    set_setting(N, "listMode", "Blacklist")
    assert s.store.listMode == 1 and len(resends) == n + 1
    assert shown() == [GAME, STREAM, SONG, COMP, CUSTOM]
    # only a whole id counts, not a part of one
    set_setting(N, "idsList", "1110, 3333")
    assert shown() == ALL
    set_setting(N, "listMode", 0)
    set_setting(N, "idsList", "")

    assert "Nothing ignored" in cmd("list")
    n = len(resends)
    assert "Ignoring" in cmd("add minecraft") and len(resends) == n + 1
    assert "already" in cmd("add MINECRAFT")
    assert "Ignoring" in cmd("add 111")
    assert "already" in cmd("add 111")
    assert shown() == [STREAM, SONG, WATCH, COMP, CUSTOM]
    set_setting(N, "idsList", "111")
    assert RPC in shown()
    set_setting(N, "idsList", "")
    assert "1. minecraft" in cmd("list") and "2. 111" in cmd("list")
    assert "No longer ignoring `minecraft`" in cmd("remove 1")
    assert "no entry" in cmd("remove 5")
    assert shown() == [GAME, STREAM, SONG, WATCH, COMP, CUSTOM]
    cmd("remove 1")
    assert shown() == ALL

    oncord_api.save_config(N, {"names": ["Minecraft"]})
    assert GAME not in shown() and "1. Minecraft" in cmd("list")
    cmd("remove 1")
    assert shown() == ALL

    assert cmd("importcustomrpc") == "CustomRPC has no application ID to add."
    oncord_api.save_config("CustomRPC", {"appID": "999"})
    assert "`999`" in cmd("importcustomrpc") and s.store.idsList == "999"
    assert "already" in cmd("importcustomrpc") and s.store.idsList == "999"
    set_setting(N, "idsList", "5, 6")
    cmd("importcustomrpc")
    assert s.store.idsList == "5, 6, 999"

    # the Games to hide setting: names, whatever their case
    set_setting(N, "namesList", "Minecraft, hollow knight,")
    acts = [{"name": n, "type": 0} for n in ("MINECRAFT", "Hollow Knight", "Celeste", "")]
    d = {"status": "online", "since": 0, "afk": False, "activities": acts}
    pl.on_send(3, d)
    assert [a["name"] for a in d["activities"]] == ["Celeste", ""], d
    set_setting(N, "namesList", "")
    print("IgnoreActivities parity ok")


if __name__ == "__main__":
    test_parity_ignore_activities()
