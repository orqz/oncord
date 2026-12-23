# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import os

from parity_common import ME, P, answer, dispatch, send, set_setting, turn_on

import oncord_native


def test_parity_no_reply_mention():
    NAME = "NoReplyMention"
    pl = P[NAME]
    MSG = "/api/v9/channels/9/messages"
    turn_on(NAME)
    d = {k: v for k, v, _ in [(k, d["default"], 0) for k, d in pl.SETTINGS.defs.items()]}
    assert d == {"userList": "", "roleList": "", "shouldPingListed": True, "inverseShiftReply": False}, d
    assert pl.DESCRIPTION

    def reply(mid, replied=None, ch="9", guild=None):
        am = None if replied is None else {"parse": ["users"], "replied_user": replied}
        ref = {"message_id": mid, "channel_id": ch}
        if guild:
            ref["guild_id"] = guild
        body = {"content": "hi", "message_reference": ref}
        if am:
            body["allowed_mentions"] = am
        _, b = send("POST", f"/api/v9/channels/{ch}/messages", body)
        return b["allowed_mentions"]["replied_user"]

    # learn authors: gateway, message list, guild member roles
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [
                {
                    "id": "g1",
                    "channels": [{"id": "50", "type": 0}],
                    "members": [{"user": {"id": "300"}, "roles": ["r9"]}],
                }
            ],
        },
    )
    dispatch("MESSAGE_CREATE", {"id": "1", "channel_id": "9", "author": {"id": "100"}, "content": "a"})
    answer(MSG, [{"id": "2", "channel_id": "9", "author": {"id": "200"}, "content": "b"}])
    dispatch(
        "MESSAGE_CREATE",
        {
            "id": "3",
            "channel_id": "50",
            "guild_id": "g1",
            "author": {"id": "300"},
            "member": {"roles": ["r1"]},
            "content": "c",
        },
    )
    answer("/api/v9/channels/50/messages", [{"id": "4", "channel_id": "50", "author": {"id": "400"}}])
    dispatch("GUILD_MEMBER_UPDATE", {"guild_id": "g1", "user": {"id": "400"}, "roles": ["r2"]})

    # defaults: only listed ping; nobody listed -> no ping
    assert reply("1") is False and reply("2", True) is False and reply("unknown") is False
    set_setting(NAME, "userList", "100 200")
    assert reply("1") is True and reply("2", True) is True
    assert reply("1", False) is False  # shift-reply (Phoenix sent false) -> no ping
    assert reply("3", ch="50") is False
    set_setting(NAME, "roleList", "r1, r2")
    assert reply("3", ch="50") is True and reply("4", ch="50", guild="g1") is True
    # an id works in either box
    set_setting(NAME, "userList", "r1")
    set_setting(NAME, "roleList", "100")
    assert reply("3", ch="50") is True and reply("1") is True and reply("2") is False
    set_setting(NAME, "userList", "100 200")
    set_setting(NAME, "roleList", "r1, r2")
    # ping everyone except the listed
    set_setting(NAME, "shouldPingListed", "Ping everyone except the list")
    assert pl.SETTINGS.store.shouldPingListed is False
    assert reply("1") is False and reply("3", ch="50") is False and reply("unknown") is True
    assert reply("unknown", False) is False
    # inverse shift reply
    set_setting(NAME, "inverseShiftReply", True)
    assert reply("unknown") is True and reply("unknown", False) is False  # unlisted exempt=true: shift != exempt
    assert reply("1") is False and reply("1", False) is True  # listed: exempt false; shift pings
    set_setting(NAME, "shouldPingListed", "true")
    assert reply("1") is True and reply("1", False) is False
    # non-replies and forwards untouched
    _, b = send("POST", MSG, {"content": "x"})
    assert "allowed_mentions" not in b
    _, b = send("POST", MSG, {"content": "", "message_reference": {"type": 1, "message_id": "1", "channel_id": "9"}})
    assert "allowed_mentions" not in b

    # what native.c reads: the messages by people on the list
    def listed():
        return {line.split("\t")[0] for line in pl.FILE.path.read_text(encoding="utf-8").splitlines()}

    assert listed() == {"1", "2", "3", "4"}, listed()
    dispatch("GUILD_MEMBER_UPDATE", {"guild_id": "g1", "user": {"id": "400"}, "roles": []})
    assert listed() == {"1", "2", "3"}, "lost the role"
    dispatch("GUILD_MEMBER_UPDATE", {"guild_id": "g1", "user": {"id": "400"}, "roles": ["r2"]})
    dispatch("MESSAGE_CREATE", {"id": "5", "channel_id": "9", "author": {"id": "100"}})
    dispatch("MESSAGE_CREATE", {"id": "6", "channel_id": "9", "author": {"id": "500"}})
    assert listed() == {"1", "2", "3", "4", "5"}, listed()
    set_setting(NAME, "roleList", "")
    assert listed() == {"1", "2", "5"}
    set_setting(NAME, "userList", "")
    assert listed() == set()

    # with native.c in Phoenix the bar is right, so the reply goes out as it says, also switched by hand
    active = oncord_native.DIR / "native-no-reply-mention-active"
    active.write_text(f"{os.getpid()}\n", encoding="utf-8")
    set_setting(NAME, "shouldPingListed", "true")
    set_setting(NAME, "inverseShiftReply", False)
    assert reply("unknown", True) is True and reply("unknown", False) is False
    ref = {"message_id": "1", "channel_id": "9"}
    assert send("POST", MSG, {"content": "hi", "message_reference": ref})[1] == {
        "content": "hi",
        "message_reference": ref,
    }
    active.write_text("0\n", encoding="utf-8")  # it couldn't hook
    assert reply("unknown", True) is False
    print("NoReplyMention parity ok")


if __name__ == "__main__":
    test_parity_no_reply_mention()
