# SPDX-License-Identifier: GPL-3.0-or-later
"""IrcColors' and ReplyTimestamp's Python halves: the colours (xxh64 + hsl), the reply times, and the
native-*.txt files."""

import base64
import datetime
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from helpers import temp_xdg

temp_xdg("CONFIG")
from parity_common import P, answer, dispatch, set_setting, turn_on

import gateway


def test_parity_chat_rows():
    irc, rt = P["IrcColors"], P["ReplyTimestamp"]
    for m in (irc, rt):
        assert m.NATIVE is True and m.RESTART_NEEDED is False
    assert irc.DESCRIPTION
    assert rt.DESCRIPTION
    assert irc.chat_rows is rt.chat_rows, "one shared model"

    # xxHash64, seed 0 (known answers)
    assert irc.xxh64(b"") == 0xEF46DB3751D8E999
    assert irc.xxh64(b"a") == 0xD24EC4F1A98C6E5B
    assert irc.xxh64(b"abc") == 0x44BC2CF5AD770999
    assert irc.xxh64(b"Nobody inspects the spammish repetition") == 0xFBCEA83C8A378BF1

    turn_on("IrcColors", "ReplyTimestamp")

    def read(name):
        p = pathlib.Path(os.environ["XDG_CONFIG_HOME"]) / "oncord" / f"native-{name}.txt"
        out = {}
        for line in p.read_text(encoding="utf-8").splitlines():
            k, v = line.split("\t")
            out[k] = v
        return out

    def snowflake(dt):
        return str((int(dt.timestamp() * 1000) - 1420070400000) << 22)

    t0 = datetime.datetime(2026, 12, 20, 15, 45)
    asked = snowflake(t0)
    same_day = snowflake(t0 + datetime.timedelta(hours=2))
    next_day = snowflake(t0 + datetime.timedelta(days=1))
    history = [
        {
            "id": next_day,
            "channel_id": "100",
            "author": {"id": "7"},
            "type": 19,
            "message_reference": {"message_id": asked},
            "referenced_message": {"id": asked, "channel_id": "100", "author": {"id": "8"}},
        },
        {
            "id": same_day,
            "channel_id": "100",
            "author": {"id": "8"},
            "type": 19,
            "message_reference": {"message_id": asked},
            "referenced_message": {"id": asked, "channel_id": "100", "author": {"id": "8"}},
        },
        {
            "id": "555",
            "channel_id": "100",
            "author": {"id": "8"},
            "type": 19,
            "message_reference": {"message_id": "1"},
            "referenced_message": None,
        },  # deleted: nothing
        {"id": asked, "channel_id": "100", "author": {"id": "8"}, "type": 0},
    ]
    assert answer("/api/v9/channels/100/messages?limit=50", history) == history  # nothing changed for Phoenix

    c = read("irc-colors")
    assert c["@only_uncoloured"] == "0"
    assert c[asked] == irc.color("8") and c[next_day] == irc.color("7") and c[asked] != c[next_day]
    assert len(c[asked]) == 6 and int(c[asked], 16) >= 0

    r = read("reply-timestamps")
    assert r[same_day] == "[3:45 PM]", r
    assert r[next_day] == f"[{rt.calendar(t0)}]", r  # a different day: calendar, from now
    assert "555" not in r and asked not in r
    assert rt.calendar(t0, now=t0 + datetime.timedelta(days=1)) == "Yesterday at 3:45 PM"
    assert rt.calendar(t0, now=t0) == "Today at 3:45 PM"
    assert rt.calendar(t0, now=t0 + datetime.timedelta(days=3)) == "Last Sunday at 3:45 PM"
    assert rt.calendar(t0, now=t0 + datetime.timedelta(days=30)) == "12/20/2026"

    # Discord's language changes, then its time format
    def synced(**parts):
        proto = base64.b64encode(b"".join(parts.values())).decode()
        gateway._dispatch("USER_SETTINGS_PROTO_UPDATE", {"partial": True, "settings": {"type": 1, "proto": proto}})
        assert answer("/api/v9/channels/100/messages?limit=1", []) == []

    synced(language=b"\x62\x06\x0a\x04\x0a\x02de")
    assert read("clock") == {"@hours24": "1", "@american": "0"}
    r = read("reply-timestamps")
    assert r[same_day] == "[15:45]" and r[next_day] == f"[{rt.calendar(t0)}]", r  # those on screen too
    assert rt.calendar(t0, now=t0 + datetime.timedelta(days=1)) == "Yesterday at 15:45"
    assert rt.calendar(t0, now=t0 + datetime.timedelta(days=30)) == "20 Dec 2026"
    synced(look=b"\x6a\x02\x48\x01")  # 12 hours, chosen
    assert read("clock")["@hours24"] == "0" and read("reply-timestamps")[same_day] == "[3:45 PM]"
    synced(look=b"\x6a\x00")  # Auto again
    assert read("clock")["@hours24"] == "1"
    synced(language=b"\x62\x06\x0a\x04\x0a\x02el")  # Greek writes 12 hours by itself
    assert read("clock") == {"@hours24": "0", "@american": "0"}
    synced(language=b"\x62\x09\x0a\x07\x0a\x05en-US")
    assert read("clock") == {"@hours24": "0", "@american": "1"}
    assert read("reply-timestamps")[same_day] == "[3:45 PM]"

    # a new message in that channel, then the settings
    new = snowflake(t0 + datetime.timedelta(minutes=5))
    dispatch(
        "MESSAGE_CREATE",
        {
            "id": new,
            "channel_id": "100",
            "author": {"id": "9"},
            "type": 19,
            "message_reference": {"message_id": asked},
            "referenced_message": {"id": asked, "channel_id": "100", "author": {"id": "8"}},
        },
    )
    assert read("irc-colors")[new] == irc.color("9")
    assert read("reply-timestamps")[new] == "[3:45 PM]"
    before = read("irc-colors")[asked]
    set_setting("IrcColors", "seed", "x")
    assert read("irc-colors")[asked] != before
    set_setting("IrcColors", "applyColorOnlyToUsersWithoutColor", True)
    assert read("irc-colors")["@only_uncoloured"] == "1"
    set_setting("IrcColors", "applyColorOnlyInDms", True)
    dispatch("MESSAGE_CREATE", {"id": "777", "channel_id": "100", "guild_id": "5", "author": {"id": "9"}, "type": 0})
    assert "777" not in read("irc-colors")
    dispatch("MESSAGE_CREATE", {"id": "778", "channel_id": "200", "author": {"id": "9"}, "type": 0})  # a DM
    assert read("irc-colors")["778"] == irc.color("9")
    print("IrcColors / ReplyTimestamp parity ok")


if __name__ == "__main__":
    test_parity_chat_rows()
