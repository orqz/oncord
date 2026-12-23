# SPDX-License-Identifier: GPL-3.0-or-later
"""UserMessagesPronouns: pronouns from loaded profiles become header labels, and the messages go on
unchanged."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import message, temp_xdg  # noqa: E402

XDG = temp_xdg()  # before the plugins load: their native-*.txt go here
from parity_common import ME, P, answer, dispatch, sent, set_setting, turn_on  # noqa: E402


def test_parity_user_messages_pronouns():
    N = "UserMessagesPronouns"
    u = P[N]
    assert u.DESCRIPTION
    assert u.RESTART_NEEDED is False and u.NATIVE is True
    assert u.SETTINGS.get("pronounsFormat") == "LOWERCASE" and u.SETTINGS.get("showSelf") is True

    def msg(mid, uid="7", gid="9", member=True, **kw):
        m = message(mid, "5", "hi", {"id": uid, "username": "ana", "global_name": "Ana"}, type=0)
        if gid:
            m["guild_id"] = gid
        if member:
            m["member"] = {"nick": None}
        m.update(kw)
        return m

    def labels():
        p = XDG / "oncord" / "native-pronouns.txt"
        if not p.exists():
            return {}
        return dict(line.split("\t", 1) for line in p.read_text(encoding="utf-8").splitlines())

    turn_on(N)
    # nothing known yet: no label, but the message is remembered
    m = dispatch("MESSAGE_CREATE", msg("1"))
    assert m["member"]["nick"] is None and m["author"]["global_name"] == "Ana"
    assert "1" not in labels()

    # Phoenix opens the profile: the label is written, the message sent again unchanged
    n = len(sent)
    answer(
        "/api/v9/users/7/profile?guild_id=9&with_mutual_guilds=true",
        {"user": {"id": "7"}, "user_profile": {"pronouns": "She/Her"}, "guild_member_profile": {"pronouns": ""}},
    )
    ups = [d for e, d in sent[n:] if e == "MESSAGE_UPDATE"]
    assert len(ups) == 1 and ups[0]["member"]["nick"] is None and ups[0]["id"] == "1", ups
    assert labels()["1"] == "• she/her" and labels()["@color"] == u.COLOR

    # server pronouns win over global ones, newlines removed
    answer(
        "/api/v9/users/7/profile?guild_id=9",
        {"user_profile": {"pronouns": "She/Her"}, "guild_member_profile": {"pronouns": "They/\nThem"}},
    )
    assert labels()["1"] == "• they/them"  # the resend's label follows
    m = dispatch("MESSAGE_CREATE", msg("2"))
    assert m["member"]["nick"] is None and labels()["2"] == "• they/them"
    # another server: the global ones; a DM too
    dispatch("MESSAGE_CREATE", msg("3", gid="10"))
    dispatch("MESSAGE_CREATE", msg("4", gid=None, member=False))
    assert labels()["3"] == "• she/her" and labels()["4"] == "• she/her"

    set_setting(N, "pronounsFormat", "CAPITALIZED")
    dispatch("MESSAGE_CREATE", msg("5", gid="10"))
    assert labels()["5"] == "• She/Her"

    # bots and system messages: none
    dispatch("MESSAGE_CREATE", msg("6", gid="10", author={"id": "7", "username": "ana", "bot": True}))
    dispatch("MESSAGE_CREATE", msg("7", gid="10", type=7))
    assert "6" not in labels() and "7" not in labels()

    # you: showSelf
    answer("/api/v9/users/@me/profile", {"user": {"id": ME}, "user_profile": {"pronouns": "he/him"}})
    dispatch("MESSAGE_CREATE", msg("8", uid=ME, gid=None, member=False))
    assert labels()["8"] == "• he/him"
    set_setting(N, "showSelf", False)
    dispatch("MESSAGE_CREATE", msg("9", uid=ME, gid=None, member=False))
    assert "9" not in labels()

    # history uses the server learned from an event in that channel
    h = answer("/api/v9/channels/5/messages", [msg("11", gid=None)])
    assert h[0]["member"]["nick"] is None
    assert labels()["11"] == "• She/Her"  # channel 5 was last seen in server 10: global pronouns
    print("UserMessagesPronouns ok")


if __name__ == "__main__":
    test_parity_user_messages_pronouns()
