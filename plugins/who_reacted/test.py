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
from parity_common import P, answer, dispatch, sent, set_setting, turn_on


def person(i):
    return {"id": str(i), "username": f"p{i}", "avatar": "a"}


def reaction(name, count, burst=0):
    details = {"burst": burst, "normal": count - burst}
    return {"emoji": {"id": None, "name": name}, "count": count, "count_details": details}


def numbers(wr, react, rows, on_screen, asked, USERS):
    """The number after the avatars, as people react and take it back."""
    path = "/api/v9/channels/9/messages?limit=50"

    def shows(mid, key="a"):
        """(who has an avatar, the number)"""
        got = rows().get((mid, key), [])
        more = got.pop() if len(got) % 3 else ""
        return got[2::3], more

    def msg(mid, *reactions):
        return {"id": mid, "channel_id": "9", "content": "hi", "author": {"id": "1"}, "reactions": list(reactions)}

    def add(uid, **more):
        react("MESSAGE_REACTION_ADD", str(uid), **{"message_id": "20", "emoji": {"id": None, "name": "a"}, **more})

    def remove(uid, **more):
        react("MESSAGE_REACTION_REMOVE", str(uid), **{"message_id": "20", "emoji": {"id": None, "name": "a"}, **more})

    USERS["a"] = [person(i) for i in range(11, 16)]
    five = ["11", "12", "13", "14", "15"]
    answer(path, [msg("20", reaction("a", 8))])
    on_screen(("20", "a", "9"))
    assert shows("20") == (five, "+3")
    n = len(asked)
    add(70)
    assert shows("20") == (five, "+4")
    add(70)  # the same event again
    assert shows("20") == (five, "+4")
    remove(70)
    remove(70)
    assert shows("20") == (five, "+3")
    add(70)
    remove(70)
    assert shows("20") == (five, "+3")
    remove(12)  # one with an avatar: nobody is asked who the others are
    assert shows("20") == (["11", "13", "14", "15"], "+3")
    add(42, member={"user": person(42)})  # you
    assert shows("20") == (["11", "13", "14", "15", "42"], "+3")
    remove(42)
    assert shows("20") == (["11", "13", "14", "15"], "+3")
    # a super reaction of someone who reacted already counts too, and has no second avatar
    add(11, type=1, burst=True)
    assert shows("20") == (["11", "13", "14", "15"], "+3")
    remove(11)
    assert shows("20") == (["11", "13", "14", "15"], "+3")
    remove(11, type=1, burst=True)
    assert shows("20") == (["13", "14", "15"], "+3")
    # a list has the last word, and writes the new number by itself
    answer(path, [msg("20", reaction("a", 150))])
    assert shows("20") == (["13", "14", "15"], "+99")
    answer(path, [msg("20", reaction("a", 103))])
    assert shows("20") == (["13", "14", "15"], "+99")
    remove(80)
    remove(81)
    assert shows("20") == (["13", "14", "15"], "+98")
    assert len(asked) == n, asked[n:]
    # fewer than have an avatar: asked again
    answer(path, [msg("20", reaction("a", 2))])
    assert shows("20") == ([], "")
    USERS["a"] = [person(13), person(16)]
    on_screen(("20", "a", "9"))
    assert shows("20") == (["13", "16"], "") and len(asked) == n + 1
    # gone from the message
    answer(path, [msg("20")])
    assert shows("20") == ([], "")
    add(17, member={"user": person(17)})
    assert wr.counts[("20", "a")] == 1
    remove(17)
    assert ("20", "a") not in wr.counts and "a" not in wr.variety["20"]

    # Discord names fewer people than it counts (deleted accounts): no number for those
    USERS["b"] = [person(11), person(12)]
    answer(path, [msg("21", reaction("b", 3))])
    on_screen(("21", "b", "9"))
    assert shows("21", "b") == (["11", "12"], "")
    add(71, message_id="21", emoji={"id": None, "name": "b"})
    assert shows("21", "b") == (["11", "12"], "+1")

    # both kinds
    real = wr.api
    wr.api = lambda method, p: (200, [person(12)]) if "type=1" in p else real(method, p)
    answer(path, [msg("22", reaction("b", 3, burst=1))])
    on_screen(("22", "b", "9"))
    assert shows("22", "b") == (["11", "12"], "") and wr.users[("22", "b")][1][3] == (0, 1)
    wr.api = real

    # a new message: the events count from 0
    dispatch("MESSAGE_CREATE", {"id": "23", "channel_id": "9", "content": "new"})
    for uid in range(30, 38):
        add(uid, message_id="23")
    assert wr.counts[("23", "a")] == 8
    USERS["a"] = [person(i) for i in range(30, 35)]
    on_screen(("23", "a", "9"))
    assert shows("23") == (["30", "31", "32", "33", "34"], "+3")

    # while it's asked for, one of them takes it back and another one reacts
    def slow(method, p):
        remove(30, message_id="24")
        add(50, message_id="24")
        return real(method, p)

    answer(path, [msg("24", reaction("a", 7))])
    wr.api = slow
    on_screen(("24", "a", "9"))
    assert shows("24") == (["31", "32", "33", "34"], "+3")
    wr.api = real

    # all of an emoji's reactions removed, then one again
    dispatch(
        "MESSAGE_REACTION_REMOVE_EMOJI", {"channel_id": "9", "message_id": "24", "emoji": {"id": None, "name": "a"}}
    )
    add(51, message_id="24")
    assert wr.counts[("24", "a")] == 1
    dispatch("MESSAGE_REACTION_REMOVE_ALL", {"channel_id": "9", "message_id": "24"})
    assert not [k for d in (wr.users, wr.counts, wr.latest, wr.kinds) for k in d if k[0] == "24"]


def settings(wr, react, rows, on_screen, asked, USERS):
    """What a setting hides goes, comes back, and isn't asked for."""
    NAME = wr.NAME
    path = "/api/v9/channels/9/messages?limit=50"
    USERS["c"] = [person(i) for i in range(11, 16)]
    for name in "defg":
        USERS[name] = [person(11), person(12)]

    def msg(mid, *names):
        return {
            "id": mid,
            "channel_id": "9",
            "content": "hi",
            "author": {"id": "1"},
            "reactions": [reaction(n, 6 if n == "c" else 2) for n in names],
        }

    def shown():
        return {k for k in rows() if k[0] in ("40", "41")}

    def until(true):
        time.sleep(wr.POLL * 3)  # the watcher sees the setting
        end = time.time() + 8
        while not true() and time.time() < end:  # a busy machine
            time.sleep(0.05)
        return true()

    def shows(want):
        return until(lambda: shown() == want)

    answer(path, [msg("40", "c", "d"), msg("41", *"cdef")])
    everything = {("40", "c"), ("40", "d"), ("41", "c"), ("41", "d")}
    on_screen(*[(m, e, "9") for m, e in sorted(everything)])
    assert shows(everything)
    set_setting(NAME, "reactorLimit", 5)
    assert shows({("40", "d"), ("41", "d")})
    set_setting(NAME, "reactionLimit", 3)
    assert shows({("40", "d")})
    n = len(asked)
    on_screen(("41", "e", "9"), ("41", "c", "9"), ("40", "c", "9"))
    time.sleep(0.2)
    assert len(asked) == n, asked[n:]
    # someone takes it back: few enough now
    react("MESSAGE_REACTION_REMOVE", "15", message_id="40", emoji={"id": None, "name": "c"})
    assert shows({("40", "c"), ("40", "d")})
    set_setting(NAME, "reactorLimit", 0)
    set_setting(NAME, "reactionLimit", 99)  # 10 at most
    assert shows(everything) and wr.rules()[:2] == (10, 0)
    set_setting(NAME, "reactionLimit", 0)
    assert wr.rules()[0] == 1 and shows(set())
    set_setting(NAME, "reactionLimit", 8)
    assert shows(everything)
    assert len(asked) == n, asked[n:]

    # blocked people, with NoBlockedMessages
    turn_on(NAME, "NoBlockedMessages")
    assert shows(everything)
    dispatch("RELATIONSHIP_ADD", {"id": "11", "type": 2})
    assert until(lambda: rows()[("41", "d")][2::3] == ["12"])
    assert until(lambda: rows()[("41", "c")][2::3] + rows()[("41", "c")][-1:] == ["12", "13", "14", "15", "+1"])
    dispatch("RELATIONSHIP_ADD", {"id": "12", "type": 2})
    assert until(lambda: ("41", "d") not in rows())  # nobody left to show
    on_screen(("41", "d", "9"))
    assert len(asked) == n, asked[n:]
    turn_on(NAME)
    assert shows(everything)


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
        st, end = req.stat(), time.time() + 3
        while wr.native["stamp"] != (st.st_mtime_ns, st.st_size) and time.time() < end:  # a busy machine
            time.sleep(0.02)
        time.sleep(wr.POLL * 2.5)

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
        "1",
        f"https://cdn.discordapp.com/embed/avatars/{(2 >> 22) % 6}.png",
        "bob by",
        "2",
    ], r
    assert r[("5", "77")] == ["https://cdn.discordapp.com/avatars/3/def.webp?size=80&quality=lossless", "Cy", "3"]
    assert any("/reactions/pog%3A77?limit=5&type=1" in p for p in asked), asked  # a super reaction: both kinds

    assert not [d for e, d in sent if e == "MESSAGE_UPDATE"]

    # Phoenix hears of them, for the name on their card, and of each only once
    def introduced():
        return sorted(m["user"]["id"] for e, d in sent if e == "GUILD_MEMBERS_CHUNK" for m in d["members"])

    assert introduced() == ["1", "2", "3"]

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
    assert rows()[("5", "❤️")][1::3] == ["ann", "bob by", "dee"]
    assert introduced() == ["1", "2", "3", "4"]
    react("MESSAGE_REACTION_REMOVE", "1")
    assert rows()[("5", "❤️")][1::3] == ["bob by", "dee"]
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
    numbers(wr, react, rows, on_screen, asked, USERS)
    settings(wr, react, rows, on_screen, asked, USERS)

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
