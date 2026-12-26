# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, notes, send, sent, set_setting, turn_on  # noqa: F401

import account


def test_parity_show_me_your_name():
    SM = "ShowMeYourName"
    sm = P[SM]
    turn_on(SM)
    S = sm.SETTINGS

    assert S.store.mode == "user-nick" and S.store.friendNicknames == "dms"
    assert S.store.displayNames is False and S.store.inReplies is False
    assert dict(S.defs["mode"]["options"])["user-nick"] == "Username + grey nickname"
    assert S.defs["friendNicknames"]["description"] == "When the nickname you gave a friend is used"

    def gmsg(uid="7", nick="Bobby", username="bob1987", global_name="Bob", mid="1", **kw):
        return {
            "id": mid,
            "channel_id": "5",
            "guild_id": "3",
            "content": "x",
            "author": {"id": uid, "username": username, "global_name": global_name, **kw},
            "member": {"roles": [], "nick": nick},
        }

    def dm(uid="7", global_name="Bob", username="bob1987", channel="50"):
        return {
            "id": "2",
            "channel_id": channel,
            "content": "x",
            "author": {"id": uid, "username": username, "global_name": global_name},
        }

    m = dispatch("MESSAGE_CREATE", gmsg())
    assert m["member"]["nick"] == "bob1987 (Bobby)" and m["author"]["global_name"] == "Bob", m
    m = dispatch("MESSAGE_CREATE", gmsg(nick=None))
    assert m["member"]["nick"] == "bob1987 (Bob)"
    m = dispatch("MESSAGE_CREATE", gmsg(nick="BOB1987"))
    assert m["member"]["nick"] == "BOB1987"
    # never yours: Phoenix caches it, and Edit Per-server Profile would save it
    assert dispatch("MESSAGE_CREATE", gmsg(uid=ME, username="orqz", nick="Orqz!"))["member"]["nick"] == "Orqz!"
    assert (
        dispatch("MESSAGE_CREATE", dm(uid=ME, username="orqz", global_name="Orqz!"))["author"]["global_name"] == "Orqz!"
    )
    mine = answer("/api/v9/channels/5/messages?limit=50", [gmsg(uid=ME, username="orqz", nick="Orqz!")])
    assert mine[0]["member"]["nick"] == "Orqz!"
    account.me["id"] = "0"
    try:
        assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "Bobby"
    finally:
        account.me["id"] = ME
    _f, body = send("PATCH", "/api/v9/guilds/3/members/7", {"nick": "bob1987 (Bobby)", "roles": ["1"]})
    assert body == {"roles": ["1"]}, body
    _f, body = send("PATCH", "/api/v9/guilds/3/members/7", {"nick": "Robert"})
    assert body == {"nick": "Robert"}, body
    assert dispatch("MESSAGE_CREATE", gmsg(bot=True))["member"]["nick"] == "bob1987 (Bobby)"
    assert dispatch("MESSAGE_CREATE", dm())["author"]["global_name"] == "bob1987 (Bob)"

    set_setting(SM, "mode", "nick-user")
    assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "Bobby (bob1987)"
    set_setting(SM, "mode", "Username only")
    assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "bob1987"
    assert dispatch("MESSAGE_CREATE", gmsg(nick="BOB1987"))["member"]["nick"] == "bob1987", "user mode even when equal"
    set_setting(SM, "mode", "nick")
    assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "Bobby"
    set_setting(SM, "mode", "user-nick")

    assert dispatch("MESSAGE_CREATE", dm(global_name=None))["author"]["global_name"] is None, "one name only: no copy"
    set_setting(SM, "displayNames", True)
    assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "Bob (Bobby)"
    set_setting(SM, "displayNames", False)

    mem = {"user": {"id": "7", "username": "bob1987", "global_name": "Bob"}, "roles": [], "nick": "Bobby"}
    assert dispatch("GUILD_MEMBER_UPDATE", mem) is not None and mem["nick"] == "Bobby"
    ready_user = {"id": "7", "username": "bob1987", "global_name": "Bob"}
    dispatch(
        "READY",
        {
            "users": [ready_user],
            "relationships": [{"id": "7", "type": 1, "nickname": "Bestie"}],
            "private_channels": [{"id": "50", "type": 1}],
        },
    )
    assert ready_user["global_name"] == "Bob"
    prof = answer("/api/v9/users/7/profile", {"user": {"id": "7", "username": "bob1987", "global_name": "Bob"}})
    assert prof["user"]["global_name"] == "Bob"

    assert dispatch("MESSAGE_CREATE", dm())["author"]["global_name"] == "bob1987 (Bestie)", "dms: in a DM"
    assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "bob1987 (Bobby)", "dms: not in a server"
    set_setting(SM, "friendNicknames", "always")
    assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "bob1987 (Bestie)"
    set_setting(SM, "friendNicknames", "fallback")
    assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "bob1987 (Bobby)"
    assert dispatch("MESSAGE_CREATE", gmsg(nick=None))["member"]["nick"] == "bob1987 (Bestie)"
    set_setting(SM, "friendNicknames", "dms")
    dispatch("RELATIONSHIP_UPDATE", {"id": "7", "type": 1, "nickname": None})
    assert dispatch("MESSAGE_CREATE", dm())["author"]["global_name"] == "bob1987 (Bob)"
    answer("/api/v9/users/@me/relationships", [{"id": "7", "type": 1, "nickname": "Pal"}])
    assert dispatch("MESSAGE_CREATE", dm())["author"]["global_name"] == "bob1987 (Pal)"
    dispatch("RELATIONSHIP_REMOVE", {"id": "7", "type": 1})

    reply = gmsg(mid="3")
    reply["referenced_message"] = gmsg(uid="8", username="al", global_name="Alice", mid="2")
    del reply["referenced_message"]["member"]
    hist = answer("/api/v9/channels/5/messages?limit=50", [reply])
    assert hist[0]["member"]["nick"] == "bob1987 (Bobby)"
    assert hist[0]["referenced_message"]["author"]["global_name"] == "Alice", "inReplies off: reply preview untouched"
    set_setting(SM, "inReplies", True)
    hist = answer("/api/v9/channels/5/messages?limit=50", [reply])
    assert hist[0]["referenced_message"]["author"]["global_name"] == "al (Alice)"
    set_setting(SM, "inReplies", False)
    found = answer("/api/v9/guilds/3/messages/search?content=x", {"messages": [[gmsg()]], "total_results": 1})
    assert found["messages"][0][0]["member"]["nick"] == "bob1987 (Bobby)"
    other = answer(
        "/api/v9/guilds/3/members/7",
        {"user": {"id": "7", "username": "bob1987", "global_name": "Bob"}, "roles": [], "nick": "Bobby"},
    )
    assert other["nick"] == "Bobby"

    sm.can_draw = lambda: True

    def line(mid):
        return sm.FILE.lines.get(mid, "").split("\x1f")

    assert dispatch("MESSAGE_CREATE", gmsg(mid="11"))["member"]["nick"] == "Bobby"
    assert line("11") == ["bob1987", "Bob", "", ""], "it knows the server nickname itself"
    old = gmsg(mid="12")
    del old["member"], old["guild_id"]  # as Discord sends older messages
    old["referenced_message"] = {**dm(uid="8", username="al", global_name="Alice", channel="5"), "id": "2"}
    got = answer("/api/v9/channels/5/messages?limit=50", [old])[0]
    assert got["author"]["global_name"] == "Bob" and got["referenced_message"]["author"]["global_name"] == "Alice"
    assert line("12") == ["bob1987", "Bob", "", "", "al", "Alice", "", ""]
    assert "12\tbob1987\x1fBob" in sm.FILE.path.read_text(encoding="utf-8")
    dispatch("MESSAGE_CREATE", gmsg(mid="13", uid=ME, username="orqz", nick="Orqz!"))
    assert "13" not in sm.FILE.lines, "not yours"
    mine = dict(gmsg(mid="14", uid=ME, username="orqz"), referenced_message=gmsg(mid="2"))
    dispatch("MESSAGE_CREATE", mine)
    assert line("14") == ["", "", "", "", "bob1987", "Bob", "", ""], "the person you reply to"
    dispatch("MESSAGE_UPDATE", {"id": "11", "channel_id": "5", "guild_id": "3", "content": "y"})
    assert line("11")[0] == "bob1987", "an edit without its author changes nothing"
    dispatch("RELATIONSHIP_ADD", {"id": "7", "type": 1, "nickname": "Best\tie\x1f"})
    dispatch("MESSAGE_CREATE", {**dm(), "id": "15"})
    assert line("15") == ["bob1987", "Bob", "Best ie ", "1"], "your nickname for them, and it's a DM"
    dispatch("RELATIONSHIP_REMOVE", {"id": "7", "type": 1})
    print("ShowMeYourName parity ok")


if __name__ == "__main__":
    test_parity_show_me_your_name()
