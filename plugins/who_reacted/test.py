# SPDX-License-Identifier: GPL-3.0-or-later
"""WhoReacted: who reacted is fetched and written for the native side. Phoenix gets no message a second
time."""

import os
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
    wr.START_GAP = 0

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

    def on_screen(*rows):
        """What the native side writes for reactions it draws with nobody."""
        req = wr.FILE.parent / wr.REQUESTS_NAME
        req.write_text("".join(f"{m}\t{e}\t{c}\t.\n" for m, e, c in rows), encoding="utf-8")
        t = time.time_ns()
        os.utime(req, ns=(t, t))
        time.sleep(wr.POLL * 2.5)  # the watcher's next look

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
    time.sleep(wr.OFF_POLL)  # the watcher sees that it's on
    msg = {
        "id": "5",
        "channel_id": "9",
        "content": "hi",
        "author": {"id": "1"},
        "reactions": [
            {"emoji": {"id": None, "name": "❤️"}, "count": 2},
            {"emoji": {"id": "77", "name": "pog"}, "count": 2, "count_details": {"burst": 1, "normal": 1}},
        ],
    }
    out = answer("/api/v9/channels/9/messages?limit=50", [msg])
    assert out[0]["reactions"] == msg["reactions"]  # Phoenix gets the list as it was
    time.sleep(0.2)
    assert not asked, "a list alone asks for nothing"
    on_screen(("5", "❤️", "9"), ("5", "77", "9"))
    r = rows()
    assert r[("5", "❤️")] == [
        "https://cdn.discordapp.com/avatars/1/abc.webp?size=80&quality=lossless",
        "ann",
        f"https://cdn.discordapp.com/embed/avatars/{(2 >> 22) % 6}.png",
        "bob by",
    ], r
    assert r[("5", "77")] == ["https://cdn.discordapp.com/avatars/3/def.webp?size=80&quality=lossless", "Cy"]
    assert any("/reactions/pog%3A77?limit=5&type=1" in p for p in asked), asked  # a super reaction: both kinds

    assert not [d for e, d in sent if e == "MESSAGE_UPDATE"]

    # the same count again: not fetched again
    n = len(asked)
    answer("/api/v9/channels/9/messages?limit=50", [msg])
    time.sleep(0.2)
    assert len(asked) == n

    # someone reacts: the event says who, so nothing is asked, on screen or not
    def react(event, uid, **more):
        dispatch(
            event,
            {
                "channel_id": "9",
                "message_id": "5",
                "user_id": uid,
                "emoji": {"id": None, "name": "❤️"},
                "type": 0,
                **more,
            },
        )

    n = len(asked)
    react("MESSAGE_REACTION_ADD", "4", member={"user": {"id": "4", "username": "dee", "avatar": "ghi"}})
    assert rows()[("5", "❤️")][1::2] == ["ann", "bob by", "dee"]
    react("MESSAGE_REACTION_REMOVE", "1")
    assert rows()[("5", "❤️")][1::2] == ["bob by", "dee"]
    react("MESSAGE_REACTION_ADD", "999", message_id="123456", channel_id="99")  # elsewhere, never on screen
    react("MESSAGE_REACTION_REMOVE", "999", message_id="6", channel_id="8")
    time.sleep(0.3)
    assert len(asked) == n, asked[n:]

    # a server's own emoji known only from an event: asked for by its name and id
    n = len(asked)
    dispatch("MESSAGE_CREATE", {"id": "7", "channel_id": "9", "content": "new"})
    react("MESSAGE_REACTION_ADD", "998", message_id="7", emoji={"id": "77", "name": "pog"})
    on_screen(("7", "77", "9"))
    assert rows()[("7", "77")][1] == "Cy" and "/7/reactions/pog%3A77?" in asked[n], asked[n:]

    # an emoji's reactions all removed, then all reactions
    dispatch(
        "MESSAGE_REACTION_REMOVE_EMOJI", {"channel_id": "9", "message_id": "5", "emoji": {"id": "77", "name": "pog"}}
    )
    r = rows()
    assert ("5", "77") not in r and ("5", "❤️") in r
    dispatch("MESSAGE_REACTION_REMOVE_ALL", {"channel_id": "9", "message_id": "5"})
    assert not [k for k in rows() if k[0] == "5"]
    # switched off: the requests file isn't looked at any more
    looks = []
    wr.read_requests = lambda: looks.append(1)
    time.sleep(wr.OFF_POLL + 0.2)
    assert looks
    turn_on()
    time.sleep(wr.POLL * 3)
    looks.clear()
    time.sleep(wr.OFF_POLL + 0.2)
    assert not looks
    print("WhoReacted parity ok")


if __name__ == "__main__":
    test_parity_who_reacted()
