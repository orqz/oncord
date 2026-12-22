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


def dm(uid, kind=1):
    return {"id": "5" + uid[1:], "type": kind, "recipients": [{"id": uid, "username": "u" + uid}]}


def ready(me=ME, channels=()):
    account.me["id"] = me  # the proxy does this before the plugins get a READY
    dispatch("READY", {"user": {"id": me}, "private_channels": list(channels)})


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
    assert not shows("user", "PinDMs", "add0", C) and not shows("user", "PinDMs", "add5", A)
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
    assert not shows("user", "PinDMs", "remove", A) and not shows("user", "PinDMs", "add1", B)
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

    # before the account is known nothing is written or added
    before = native()
    account.me["id"] = "0"
    try:
        put("groups", "Other name")
        assert native() == before and "hasn't seen" in menu("user", "PinDMs", "add0", A)
    finally:
        account.me["id"] = ME
    print("PinDMs ok")


if __name__ == "__main__":
    test_pin_dms()
