# SPDX-License-Identifier: GPL-3.0-or-later
"""WhoReacted: only reactions on screen are fetched, each once and paced."""

import os
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

from parity_common import P, answer, dispatch, send, turn_on


def test_who_reacted_speed():
    NAME = "WhoReacted"
    wr = P[NAME]
    wr.FILE = Path(tempfile.mkdtemp()) / "native-reactors.txt"
    REQ = wr.FILE.parent / wr.REQUESTS_NAME
    wr.START_GAP = 0.02
    turn_on(NAME)
    time.sleep(wr.OFF_POLL)  # the watcher sees that it's on

    asked = []  # (time, path), in the order answered
    started = []  # when each request started
    inflight = [0, 0]  # now, most at once
    gate = threading.Event()
    gate.set()
    MSGS = {}  # channel -> messages (for ?around=)
    rate_limited = set()

    def fake_api(method, path):
        assert method == "GET"
        started.append(time.monotonic())
        inflight[0] += 1
        inflight[1] = max(inflight[1], inflight[0])
        try:
            gate.wait(5)
            asked.append((time.monotonic(), path))
            time.sleep(0.01)
            if path in rate_limited:
                rate_limited.discard(path)
                return 429, {"retry_after": 0.3}
            if "/reactions/" in path:
                emoji = urllib.parse.unquote(path.split("/reactions/")[1].split("?")[0])
                if "type=1" in path:
                    return 200, []
                uid = str(abs(hash(path.split("?")[0])) % 1000 + 1)
                return 200, [{"id": uid, "username": "u" + emoji[:3], "avatar": "a" + uid}]
            if "?around=" in path:
                c = path.split("/")[2]
                return 200, [dict(m) for m in MSGS.get(c, [])]
            return 404, None
        finally:
            inflight[0] -= 1

    wr.api = fake_api

    def wait_idle(timeout=5):
        end = time.time() + timeout
        while time.time() < end:
            if wr.idle():
                time.sleep(0.05)
                if wr.idle():
                    return
            time.sleep(0.01)
        raise AssertionError("still busy")

    def request_lines(*rows):
        """As the native side writes it: message, emoji, channel ("0": not known), "."."""
        text = "".join(f"{m}\t{e}\t{c}\t.\n" for m, e, c in rows)
        REQ.write_text(text, encoding="utf-8")
        t = time.time_ns()
        os.utime(REQ, ns=(t, t))
        time.sleep(wr.POLL * 2.5)  # the watcher's next look

    def paths(since=0):
        return [p for _, p in asked[since:]]

    def react(mid, *names, cid="100"):
        return {
            "id": mid,
            "channel_id": cid,
            "content": "m" + mid,
            "author": {"id": "1"},
            "reactions": [{"emoji": {"id": None, "name": n}, "count": 1} for n in names],
        }

    answer("/api/v9/channels/100/messages?limit=50", [react(str(10 + i), "a", "b") for i in range(6)])
    time.sleep(0.3)
    assert not asked, paths()
    request_lines(*[(str(10 + i), e, "100") for i in range(6) for e in "ab"])
    wait_idle()
    order = paths()
    assert len(order) == len(set(order)) == 12 and "/messages/15/reactions/b" in order[0] + order[1], order
    assert inflight[1] <= wr.WORKERS, inflight

    starts = started[:]
    gaps = [b - a for a, b in zip(starts, starts[1:], strict=False)]
    assert min(gaps) >= wr.START_GAP * 0.8, gaps

    n = len(asked)
    answer("/api/v9/channels/100/messages?limit=50", [react("20", "c")])
    time.sleep(0.3)
    assert len(asked) == n, paths(n)

    request_lines(("20", "c", "0"))
    wait_idle()
    request_lines(("20", "c", "0"), ("15", "b", "100"))
    time.sleep(0.3)
    wait_idle()
    assert paths(n) == ["/channels/100/messages/20/reactions/c?limit=5&type=0"], paths(n)
    r = {tuple(line.split("\t")[:2]) for line in wr.FILE.read_text("utf-8").splitlines()}
    assert ("20", "c") in r

    n = len(asked)
    dispatch(
        "MESSAGE_REACTION_ADD",
        {"channel_id": "100", "message_id": "20", "user_id": "7", "emoji": {"id": None, "name": "c"}, "type": 0},
    )
    time.sleep(0.2)
    assert len(asked) == n, paths(n)

    n = len(asked)
    request_lines(("20", "c", "100"))
    time.sleep(0.3)
    assert len(asked) == n

    custom = {"id": "555", "name": "pog"}
    MSGS["300"] = [
        {
            "id": "31",
            "channel_id": "300",
            "content": "cached",
            "reactions": [{"emoji": custom, "count": 2}, {"emoji": {"id": None, "name": "x"}, "count": 1}],
        },
        {"id": "32", "channel_id": "300", "content": "other", "reactions": [{"emoji": custom, "count": 1}]},
    ]
    n = len(asked)
    request_lines(("31", "555", "300"), ("31", "x", "300"), ("32", "555", "300"))
    wait_idle()
    got = paths(n)
    assert got[0] == "/channels/300/messages?around=32&limit=50", got
    assert sum("around=" in p for p in got) == 1, got
    assert sorted(got[1:]) == sorted(
        [
            "/channels/300/messages/31/reactions/pog%3A555?limit=5&type=0",
            "/channels/300/messages/31/reactions/x?limit=5&type=0",
            "/channels/300/messages/32/reactions/pog%3A555?limit=5&type=0",
        ]
    ), got
    r = {tuple(line.split("\t")[:2]) for line in wr.FILE.read_text("utf-8").splitlines()}
    assert {("31", "555"), ("31", "x"), ("32", "555")} <= r, r

    MSGS["400"] = [
        {
            "id": "41",
            "channel_id": "400",
            "content": "dm",
            "reactions": [{"emoji": {"id": None, "name": "y"}, "count": 1}],
        }
    ]
    send("GET", "/api/v9/channels/400/messages?after=40&limit=50")
    n = len(asked)
    request_lines(("41", "y", "0"))
    wait_idle()
    got = paths(n)
    assert got[:1] == ["/channels/400/messages?around=41&limit=50"], got
    assert got[1:] == ["/channels/400/messages/41/reactions/y?limit=5&type=0"], got
    n = len(asked)
    request_lines(("41", "y", "0"), ("41", "z", "0"))
    wait_idle()
    assert paths(n) == ["/channels/400/messages/41/reactions/z?limit=5&type=0"], paths(n)

    p = "/channels/100/messages/50/reactions/q?limit=5&type=0"
    rate_limited.add(p)
    n = len(asked)
    wr.keep(react("50", "q"))
    request_lines(("50", "q", "100"))
    wait_idle()
    got = asked[n:]
    assert [x for _, x in got] == [p, p], got
    assert got[1][0] - got[0][0] >= 0.3, got

    n = len(asked)
    left = REQ.with_suffix(".old")  # dated before it's put there: the watcher never sees it new
    left.write_text("60\tw\t100\t.\n", encoding="utf-8")
    old = time.time() - 3600
    os.utime(left, (old, old))
    os.replace(left, REQ)
    time.sleep(0.3)
    assert len(asked) == n
    wr.keep(react("61", "w"))
    wr.keep(react("62", "w"))
    REQ.write_text("61\tw\t100\t.\n62\tw\t1", encoding="utf-8")
    time.sleep(0.4)
    wait_idle()
    assert paths(n) == ["/channels/100/messages/61/reactions/w?limit=5&type=0"], paths(n)

    n = len(asked)
    names = [chr(97 + i) for i in range(9)]
    wr.remember(react("70", *names))
    MSGS["300"] = [react("71", *names, cid="300"), react("72", *names[:-1], cid="300")]
    request_lines(("70", "a", "100"), ("71", "a", "300"), ("72", "a", "300"))
    wait_idle()
    assert paths(n) == [
        "/channels/300/messages?around=72&limit=50",
        "/channels/300/messages/72/reactions/a?limit=5&type=0",
    ]

    for mid, status in (("81", 403), ("82", 0)):
        wr.keep(react(mid, "q"))
        wr.api = lambda _method, path, status=status: asked.append((0, path)) or (status, None)
        n = len(asked)
        for _ in range(2):
            request_lines((mid, "q", "100"))
            wait_idle()
        assert len(asked) == n + 1, paths(n)
        assert (wr.not_before[(mid, "q")] == float("inf")) == (status == 403)
    print("WhoReacted speed ok")


if __name__ == "__main__":
    test_who_reacted_speed()
