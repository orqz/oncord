# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, answer, dispatch, sent, turn_on


def test_parity_who_reacted():
    NAME = "WhoReacted"
    wr = P[NAME]
    wr.FILE = Path(tempfile.mkdtemp()) / "native-reactors.txt"
    wr.START_GAP = wr.BG_GAP = 0
    wr.REDRAWS = (0.01, 0.05)

    USERS = {
        "❤️": [
            {"id": "1", "username": "ann", "avatar": "abc"},
            {"id": "2", "username": "bob\tby", "global_name": None, "discriminator": "0"},
        ],
        "pog:77": [{"id": "3", "username": "cy", "global_name": "Cy", "avatar": "def"}],
    }
    asked = []

    def fake_api(method, path):
        asked.append(path)
        emoji = urllib.parse.unquote(path.split("/reactions/")[1].split("?")[0])
        if "type=1" in path:
            return 200, []
        return 200, list(USERS.get(emoji, []))

    wr.api = fake_api

    def rows(timeout=3):
        end = time.time() + timeout
        while time.time() < end:
            if wr.FILE.exists() and wr.idle():
                time.sleep(0.1)
                return {
                    tuple(line.split("\t")[:2]): line.split("\t")[2:]
                    for line in wr.FILE.read_text("utf-8").splitlines()
                }
            time.sleep(0.02)
        raise AssertionError("nothing written")

    turn_on(NAME)
    assert not P[NAME].ENABLED_BY_DEFAULT
    msg = {
        "id": "5",
        "channel_id": "9",
        "content": "hi",
        "author": {"id": "1"},
        "reactions": [
            {"emoji": {"id": None, "name": "❤️"}, "count": 2},
            {"emoji": {"id": "77", "name": "pog"}, "count": 1, "count_details": {"burst": 1}},
        ],
    }
    out = answer("/api/v9/channels/9/messages?limit=50", [msg])
    assert out[0]["reactions"] == msg["reactions"]  # Phoenix gets the list as it was
    r = rows()
    assert r[("5", "❤️")] == [
        "https://cdn.discordapp.com/avatars/1/abc.webp?size=80&quality=lossless",
        "ann",
        f"https://cdn.discordapp.com/embed/avatars/{(2 >> 22) % 6}.png",
        "bob by",
    ], r
    assert (
        r[("5", "77")]
        == r[("5", "pog")]
        == ["https://cdn.discordapp.com/avatars/3/def.webp?size=80&quality=lossless", "Cy"]
    )
    assert any("/reactions/pog%3A77?limit=5&type=1" in p for p in asked), asked  # a super reaction: both kinds

    time.sleep(0.3)
    ups = [d for e, d in sent if e == "MESSAGE_UPDATE"]
    assert ups and all(d["id"] == "5" and d["content"] == "hi" and "reactions" not in d for d in ups), ups
    assert len(ups) >= 2, len(ups)

    dispatch("READY", {"user": {"id": "42"}, "guilds": [{"id": "77", "channels": [{"id": "8", "type": 0}]}]})
    n = len(sent)
    answer(
        "/api/v9/channels/8/messages?limit=50",
        [
            {
                "id": "6",
                "channel_id": "8",
                "content": "srv",
                "reactions": [{"emoji": {"id": None, "name": "❤️"}, "count": 1}],
            }
        ],
    )
    rows()
    time.sleep(0.3)
    up = [d for e, d in sent[n:] if e == "MESSAGE_UPDATE" and d["id"] == "6"]
    assert up and up[0]["guild_id"] == "77", up

    # the same count again: not fetched again
    n = len(asked)
    answer("/api/v9/channels/9/messages?limit=50", [msg])
    time.sleep(0.2)
    assert len(asked) == n

    USERS["❤️"].insert(0, {"id": "4", "username": "dee", "avatar": "ghi"})
    dispatch(
        "MESSAGE_REACTION_ADD",
        {"channel_id": "9", "message_id": "5", "user_id": "4", "emoji": {"id": None, "name": "❤️"}, "type": 0},
    )
    assert rows()[("5", "❤️")][1] == "dee"

    dispatch("MESSAGE_UPDATE", {"id": "5", "channel_id": "9", "content": "hi!"})
    assert wr.messages["5"]["content"] == "hi!" and wr.messages["5"]["author"] == {"id": "1"}

    # an emoji's reactions all removed, then all reactions
    dispatch(
        "MESSAGE_REACTION_REMOVE_EMOJI", {"channel_id": "9", "message_id": "5", "emoji": {"id": "77", "name": "pog"}}
    )
    r = rows()
    assert ("5", "77") not in r and ("5", "pog") not in r and ("5", "❤️") in r
    dispatch("MESSAGE_REACTION_REMOVE_ALL", {"channel_id": "9", "message_id": "5"})
    assert not [k for k in rows() if k[0] == "5"]
    print("WhoReacted parity ok")


if __name__ == "__main__":
    test_parity_who_reacted()
