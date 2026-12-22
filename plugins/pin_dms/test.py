# SPDX-License-Identifier: GPL-3.0-or-later
"""PinDMs' half in the proxy, with no network: the groups' setting, the menu entries and the file for native.c."""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from parity_common import ME, P, dispatch, menu, shows, turn_on

import account
import menus

A, B, C = "1001", "1002", "1003"  # people; their DMs are 5001...
G, H = "7001", "7002"  # group chats


def dm(uid, kind=1):
    return {"id": "5" + uid[1:], "type": kind, "recipients": [{"id": uid, "username": "u" + uid}]}


def ready(me=ME, channels=()):
    account.me["id"] = me  # the proxy does this before the plugins get a READY
    dispatch("READY", {"user": {"id": me}, "private_channels": list(channels)})


def labels(kind):
    """PinDMs' entries in one menu, top to bottom."""
    return [e[2] for e in menus.menu_entries() if e[0] == "PinDMs" and e[4] == kind]


def native():
    return P["PinDMs"].NATIVE_FILE.read_text(encoding="utf-8").splitlines()


def test_pin_dms():
    pd = P["PinDMs"]
    turn_on("PinDMs")
    put = pd.SETTINGS.set
    assert pd.ENABLED_BY_DEFAULT is False and pd.NATIVE

    # the setting
    assert pd.groups() == [("Important", None), ("Calm", None)]
    put("groups", " Work  stuff #F23F43,, Calm , Calm #ffffff,#aabbcc, a\tb #12345")
    assert pd.groups() == [("Work stuff", "f23f43"), ("Calm", None), ("a b #12345", None)]
    put("groups", ",".join(f"g{i}" for i in range(30)))
    assert len(pd.groups()) == pd.MAX_GROUPS
    header = ROOT / "preload" / "native" / "menu_entries.h"
    room = int(re.search(r"#define ME_MAX (\d+)", header.read_text(encoding="utf-8")).group(1))
    assert len(menus.menu_entries()) <= room, "every plugin's menu entries, and one per group here"
    put("groups", "Important, Calm")

    # READY tells whose DM is which; group DMs and strangers have no entry
    ready(channels=[dm(A), dm(B), dm(C, kind=3)])
    assert native() == ["#0\t-\tImportant", "#1\t-\tCalm"]
    assert shows("user", "PinDMs", "add0", A) and shows("user", "PinDMs", "add1", A)
    assert not shows("user", "PinDMs", "add0", C) and not shows("user", "PinDMs", "new", C)
    assert (
        labels("user")
        == labels("group")
        == [
            "Add to Important",
            "Add to Calm",
            "Add to New DM Group",
            "Remove from DM Group",
        ]
    )
    assert not shows("user", "PinDMs", "remove", A)
    assert ("PinDMs", "add0", "user", A) in menus.menu_when_lines()

    # add, move, remove
    assert menu("user", "PinDMs", "add0", A) is None
    assert menu("user", "PinDMs", "add0", B) is None
    assert native()[2:] == ["5001\t0\t0", "5002\t0\t0"]
    assert not shows("user", "PinDMs", "add0", A) and shows("user", "PinDMs", "add1", A)
    lines = menus.menu_when_lines()
    assert ("PinDMs", "remove", "user", A) in lines and ("PinDMs", "add0", "user", A) not in lines
    menu("user", "PinDMs", "add1", A)
    assert native()[2:] == ["5002\t0\t0", "5001\t1\t0"]
    assert "hasn't seen" in menu("user", "PinDMs", "add0", C) and len(native()) == 4

    # own order, colours, a renamed group keeps its DMs, a removed one gets them back
    put("sortBy", "added")
    assert native()[2:] == ["5002\t0\t1", "5001\t1\t2"]
    put("sortBy", "recent")
    put("groups", "Important, Quiet #00ff00")
    assert native() == ["#0\t-\tImportant", "#1\t00ff00\tQuiet", "5002\t0\t0", "5001\t1\t0"]
    assert menus._menu[("user", "PinDMs", "add1")]["label"] == "Add to Quiet"
    put("groups", "Important")
    assert native() == ["#0\t-\tImportant", "5002\t0\t0"]
    assert not shows("user", "PinDMs", "remove", A) and "Add to Quiet" not in labels("user")
    put("groups", "")
    assert native() == []
    put("groups", "Quiet, Important")
    assert native()[2:] == ["5002\t1\t0", "5001\t0\t0"]

    # another account has its own groups; the first one's come back with it
    ready("43", [dm(A)])
    assert len(native()) == 2 and shows("user", "PinDMs", "add0", A) and not shows("user", "PinDMs", "add0", B)
    ready(channels=[])  # a partial READY: the DMs seen before still count
    assert len(native()) == 4 and shows("user", "PinDMs", "add0", B)
    assert json.loads(pd.SEEN_FILE.read_text(encoding="utf-8"))[ME] == {A: "5001", B: "5002"}

    # a DM opened later
    dispatch("CHANNEL_CREATE", dm("1004"))
    assert shows("user", "PinDMs", "add0", "1004")
    dispatch("CHANNEL_CREATE", {"id": "9", "type": 0, "guild_id": "8"})

    menu("user", "PinDMs", "remove", A)
    assert native()[2:] == ["5002\t1\t0"] and shows("user", "PinDMs", "add0", A)

    # an answer for one account doesn't stay for the next
    assert ("PinDMs", "remove", "user", B) in menus.menu_when_lines()
    ready("43", [dm(A)])
    assert ("PinDMs", "remove", "user", B) not in menus.menu_when_lines()
    ready()

    # before the account is known nothing is written or added
    before = native()
    account.me["id"] = "0"
    try:
        put("groups", "Other name")
        assert native() == before and "hasn't seen" in menu("user", "PinDMs", "add0", A)
    finally:
        account.me["id"] = ME
    print("PinDMs ok")


def hidden(action, chat):
    """Did the native half get told to hide this entry in this group chat's menu?"""
    return ("PinDMs", action, "group", chat) in menus.menu_when_lines()


def test_group_chats():
    pd = P["PinDMs"]
    turn_on("PinDMs")
    ready(channels=[dm(A), dm(B)])
    # its menu needs no READY that names the chat: all but "Remove" shows unless told otherwise
    when = {a: w for p, a, _l, _i, m, w, _u in menus.menu_entries() if p == "PinDMs" and m == "group"}
    assert when == {"add0": "show", "add1": "show", "new": "", "remove": "hide"}

    assert menu("group", "PinDMs", "add0", G) is None
    menu("user", "PinDMs", "add0", A)
    menu("group", "PinDMs", "add1", H)
    assert native()[2:] == ["7001\t0\t0", "5001\t0\t0", "7002\t1\t0"]
    assert hidden("add0", G) and not hidden("add1", G) and shows("group", "PinDMs", "remove", G)
    menu("group", "PinDMs", "add1", G)
    assert native()[2:] == ["5001\t0\t0", "7002\t1\t0", "7001\t1\t0"]
    assert hidden("add1", G) and not hidden("add0", G)
    pd.SETTINGS.set("groups", "Important, Friends")  # renaming keeps it
    assert native()[2:] == ["5001\t0\t0", "7002\t1\t0", "7001\t1\t0"] and hidden("add1", G)

    # another account's menus don't know it
    ready("43")
    assert len(native()) == 2 and not hidden("add1", G) and not shows("group", "PinDMs", "remove", G)
    ready()
    menu("group", "PinDMs", "remove", G)
    assert native()[2:] == ["5001\t0\t0", "7002\t1\t0"] and not hidden("add1", G)
    menu("group", "PinDMs", "remove", G)  # a second click on an old menu
    assert len(native()) == 4
    print("group chats ok")


def test_new_group():
    pd = P["PinDMs"]
    turn_on("PinDMs")
    pd.SETTINGS.set("groups", "Important #f23f43, Calm")
    ready(channels=[dm(A), dm(B)])
    assert "hasn't seen" in menu("user", "PinDMs", "new", C)
    assert pd.SETTINGS.store.groups == "Important #f23f43, Calm", "no chat, no group"

    assert "Group 1" in menu("user", "PinDMs", "new", A)
    assert pd.SETTINGS.store.groups == "Important #f23f43, Calm, Group 1"
    assert native() == ["#0\tf23f43\tImportant", "#1\t-\tCalm", "#2\t-\tGroup 1", "5001\t2\t0"]
    assert labels("user")[2:] == ["Add to Group 1", "Add to New DM Group", "Remove from DM Group"]
    assert not shows("user", "PinDMs", "add2", A) and shows("user", "PinDMs", "add2", B)
    assert ("PinDMs", "add2", "user", B) in menus.menu_when_lines()
    assert "Group 2" in menu("group", "PinDMs", "new", G)
    assert native()[-2:] == ["5001\t2\t0", "7001\t3\t0"] and labels("group")[3] == "Add to Group 2"

    # settings from before group chats: people only
    pd.save_config("PinDMs", {"groups": "Work", "members": {ME: {A: ["Work", "5001"]}, "43": {B: ["Work", "5002"]}}})
    pd.refresh()
    assert native() == ["#0\t-\tWork", "5001\t0\t0"] and shows("user", "PinDMs", "remove", A)
    menu("group", "PinDMs", "add0", G)
    assert pd.config("PinDMs")["members"] == {
        ME: {A: ["Work", "5001"], G: ["Work", G]},
        "43": {B: ["Work", "5002"]},
    }
    menu("user", "PinDMs", "remove", A)
    menu("group", "PinDMs", "remove", G)
    pd.SETTINGS.set("groups", "Important, Calm, Group 1")
    menu("user", "PinDMs", "add2", A)
    menu("group", "PinDMs", "new", G)

    # renamed, then a new one: the free number; a name taken out still has its DMs, so it's skipped
    pd.SETTINGS.set("groups", "Important, Calm, Work, Group 2")
    assert native()[-2:] == ["5001\t2\t0", "7001\t3\t0"]
    pd.SETTINGS.set("groups", " , ")
    assert "Group 1" in menu("user", "PinDMs", "new", B) and pd.SETTINGS.store.groups == "Group 1"
    assert "Group 3" in menu("group", "PinDMs", "new", H)
    assert native() == ["#0\t-\tGroup 1", "#1\t-\tGroup 3", "5002\t0\t0", "7002\t1\t0"]

    # full: no entry, and a click on a menu that was still open makes nothing
    old = menus._menu[("group", "PinDMs", "new")]["handler"]
    full = ",".join(f"g{i}" for i in range(pd.MAX_GROUPS))
    pd.SETTINGS.set("groups", full)
    assert "Add to New DM Group" not in labels("user") + labels("group")
    assert "more than" in old(G) and pd.SETTINGS.store.groups == full
    pd.SETTINGS.set("groups", "Important, Calm")
    assert labels("group")[2] == "Add to New DM Group"
    print("new groups ok")


if __name__ == "__main__":
    test_pin_dms()
    test_group_chats()
    test_new_group()
