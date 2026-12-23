# SPDX-License-Identifier: GPL-3.0-or-later
"""IgnoreActivities: its settings, what each rule hides, and the lists older versions saved."""

import copy
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api
import plugin_commands


def test_parity_ignore_activities():
    N = "IgnoreActivities"
    pl = P[N]
    resends = []
    oncord_api.hooks["resend_presence"] = lambda: resends.append(1)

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

    # lists older versions saved: by name, by application id
    save = oncord_api.save_config
    save(N, {"ignoredActivities": [{"id": None, "name": "minecraft", "type": 0}, {"id": "111", "name": "111"}]})
    assert shown() == [STREAM, SONG, WATCH, COMP, CUSTOM]
    # Whitelist: an id in idsList beats them
    set_setting(N, "idsList", "111")
    assert RPC in shown() and GAME not in shown()
    # the oldest had only names
    save(N, {"names": ["Minecraft"]})
    assert shown() == [a for a in ALL if a != GAME]
    save(N, {})
    assert shown() == ALL

    # the Games to hide setting: names, whatever their case
    set_setting(N, "namesList", "Minecraft, hollow knight,")
    acts = [{"name": n, "type": 0} for n in ("MINECRAFT", "Hollow Knight", "Celeste", "")]
    d = {"status": "online", "since": 0, "afk": False, "activities": acts}
    pl.on_send(3, d)
    assert [a["name"] for a in d["activities"]] == ["Celeste", ""], d
    set_setting(N, "namesList", "")
    print("IgnoreActivities parity ok")


def test_seen_lately():
    N = "IgnoreActivities"
    pl, resends = P[N], []
    oncord_api.hooks["resend_presence"] = lambda: resends.append(1)
    oncord_api.save_config(N, {})
    turn_on(N)

    def rows():
        return {
            row[4]: row
            for row in plugin_commands.plugin_setting_rows()
            if row[0] == N and row[1][:4] in ("seen", "app:")
        }

    def play(*names, kind=0):
        d = {"status": "online", "since": 0, "afk": False, "activities": [{"name": n, "type": kind} for n in names]}
        oncord.apply_send(3, d)
        return [a["name"] for a in d["activities"]]

    assert list(rows()) == ["Games and apps seen lately"]
    play("hello", kind=4)
    assert len(rows()) == 1, "a custom status is no app"
    assert play("Celeste") == ["Celeste"]
    play("Papers, Please", "Celeste")
    assert list(rows())[1:] == ["Hide Papers, Please", "Hide Celeste"]
    assert rows()["Hide Celeste"][2:4] == ("bool", False)

    plugin_commands.set_plugin_setting(N, "app:Papers, Please", "1")
    assert play("Papers, Please", "Celeste") == ["Celeste"] and len(resends) == 1
    assert rows()["Hide Papers, Please"][3] is True and rows()["Hide Celeste"][3] is False
    plugin_commands.set_plugin_setting(N, "app:Papers, Please", "0")
    assert play("Papers, Please") == ["Papers, Please"]

    # a name written in the field is the same switch, and an older version's name gets one too
    set_setting(N, "namesList", "celeste, Other game")
    assert rows()["Hide Celeste"][3] is True
    plugin_commands.set_plugin_setting(N, "app:Celeste", "0")
    assert pl.SETTINGS.store.namesList == "Other game" and play("Celeste", "Other game") == ["Celeste"]
    oncord_api.save_config(N, {"names": ["Old one"], "ignoredActivities": [{"id": "5", "name": "5"}]})
    assert rows()["Hide Old one"][3] is True and len(rows()) == 2
    plugin_commands.set_plugin_setting(N, "app:Old one", "0")
    assert play("Old one") == ["Old one"] and oncord_api.config(N)["ignoredActivities"] == [{"id": "5", "name": "5"}]

    for n in range(40):
        play(f"Game {n}")
    assert len(oncord_api.config(N)["seen"]) == 15 and "Hide Game 39" in rows() and "Hide Game 1" not in rows()
    oncord_api.save_config(N, {})


if __name__ == "__main__":
    test_parity_ignore_activities()
    test_seen_lately()
