# SPDX-License-Identifier: GPL-3.0-or-later
"""MessageButtonsAPI, the proxy's half: buttons over messages, notes under them, and a click's channel. No network."""

import pathlib
import re
import sys
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from parity_common import answer, dispatch, menu, turn_on

import local_only
import message_notes
import oncord_api
import oncord_native

ROOT = pathlib.Path(__file__).resolve().parent.parent
BAR = (ROOT / "preload/native/message_bar.h").read_text(encoding="utf-8")
got = []


def click(cid, mid):
    got.append((cid, mid))


def test_entries():
    turn_on("MessageButtonsAPI")
    oncord_api.message_button("T", "a", "Do It", click, icon="Copy")
    oncord_api.message_button("T", "b", "Write", click, icon="At", needs_send=True)
    oncord_api.message_button("T", "c", "Names", click, icon="Image", own_label=True)
    oncord_api.message_hover("T", "d", click, when=lambda mid: mid == "3")
    mine = {e[1]: e for e in oncord_api.menu_entries() if e[0] == "T"}
    assert mine["a"][4:] == ("button", "", "") and mine["b"][7] == "send" and mine["c"][7] == "names"
    assert mine["d"][4] == "hover" and mine["d"][5] == "hide"


def test_channel_of_a_click():
    """The bar doesn't say its channel: it comes from what brought the message."""
    dispatch("MESSAGE_CREATE", {"id": "3", "channel_id": "30", "content": "x", "author": {"id": "7"}})
    answer("/api/v9/channels/40/messages", [{"id": "4", "channel_id": "40", "content": "y", "author": {"id": "7"}}])
    menu("button", "T", "a", "0", "3")
    menu("hover", "T", "d", "0", "4")
    assert got == [("30", "3"), ("40", "4")], got


def test_notes():
    """What the file has, and the marks message_bar.h reads."""
    for name, mark in (("LINE", message_notes.LINE), ("FOOT", message_notes.FOOT), ("NEXT", message_notes.NEXT)):
        c = re.search(rf"#define MB_{name} '\\(\w+)'", BAR).group(1)
        assert mark == {"v": "\v", "f": "\f", "x1e": "\x1e"}[c], name
    lines = message_notes._file.lines
    real = oncord_native.fit
    try:
        oncord_native.fit = lambda: None
        assert not oncord_api.message_note("T", "3", "hi") and not lines, "no Phoenix that draws it"
        oncord_native.fit = lambda: SimpleNamespace(off={"MessageButtonsAPI": "no"})
        assert not oncord_api.message_note("T", "3", "hi")
        oncord_native.fit = lambda: SimpleNamespace(off={})
        assert oncord_api.message_note("T", "3", "one\ntwo\x1e\f", "from  me")
        assert lines["3"] == "one\vtwo\ffrom me"
        assert oncord_api.message_note("A", ["3", "4"], "x") and lines["3"] == "x\x1eone\vtwo\ffrom me"
        assert oncord_api.message_note("T", "3", None) and lines["3"] == "x" and lines["4"] == "x"
        assert oncord_api.message_note("A", ["3", "4"], None) and not lines
    finally:
        oncord_native.fit = real


def test_local_file():
    """Phoenix's viewer loads it from oncord, and Discord isn't asked."""
    msg = oncord_api.local_message("30", "look")
    oncord_api.local_file(msg, "a.txt", "héllo")
    file = msg["attachments"][0]
    path = file["url"].split(".com", 1)[1]
    assert local_only.file_answer(path + "?format=x").content == "héllo".encode() and file["size"] == 6
    assert local_only.is_ours(file["id"]) and local_only.file_answer("/attachments/30/123456789012345678/a.txt") is None


if __name__ == "__main__":
    test_entries()
    test_channel_of_a_click()
    test_notes()
    test_local_file()
    print("message buttons ok")
