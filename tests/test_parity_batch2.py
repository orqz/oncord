# SPDX-License-Identifier: GPL-3.0-or-later
"""OnePingPerDM, ViewRaw, ServerInfo, PauseInvitesForever and Dearrow, no network."""

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import ME, P, answer, dispatch, go_to, send, sent, set_setting, turn_on

# OnePingPerDM


def test_parity_batch2():
    assert "OnePingPerDM" in P
    turn_on("OnePingPerDM")
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "private_channels": [
                {"id": "d1", "type": 1, "last_message_id": "10"},
                {"id": "g1", "type": 3, "last_message_id": "10"},
                {"id": "d2", "type": 1, "last_message_id": "10"},
            ],
            "read_state": {"entries": [{"id": "d1", "last_message_id": "10"}, {"id": "g1", "last_message_id": "10"}]},
        },
    )
    SILENT = 1 << 12

    def msg(i, c, author="77", **kw):
        return dict(
            {
                "id": str(i),
                "channel_id": c,
                "author": {"id": author},
                "content": "hi",
                "flags": 0,
                "channel_type": 1 if c[0] == "d" else 3,
            },
            **kw,
        )

    first, second, third = msg(11, "d1"), msg(12, "d1"), msg(13, "d1")
    for m in (first, second, third):
        dispatch("MESSAGE_CREATE", m)
    assert first["flags"] == 0 and second["flags"] == SILENT and third["flags"] == SILENT
    n = len(sent)
    send("POST", "/api/v9/channels/d1/messages/13/ack", {"token": None})  # you read it
    ups = [d for e, d in sent[n:] if e == "MESSAGE_UPDATE"]
    assert [u["id"] for u in ups] == ["12", "13"] and all(u["flags"] == 0 for u in ups), ups
    m = msg(14, "d1")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0  # pings again
    m = msg(15, "d1")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == SILENT
    dispatch("MESSAGE_CREATE", msg(16, "d1", author=ME))  # you wrote: read
    m = msg(17, "d1")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    # mentions, group DMs, a DM with no read state
    set_setting("OnePingPerDM", "allowMentions", True)
    m = msg(18, "d1", mentions=[{"id": ME}])
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    set_setting("OnePingPerDM", "channelToAffect", "user_dm")
    dispatch("MESSAGE_CREATE", msg(11, "g1"))
    m = msg(12, "g1")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    m = msg(11, "d2")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    m = msg(30, "d9")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0  # a new DM's first message
    m = msg(31, "d9")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == SILENT
    m = msg(40, "c1", guild_id="g")
    dispatch("MESSAGE_CREATE", m)
    assert m["flags"] == 0
    print("OnePingPerDM ok")

    # PauseInvitesForever
    pi = P["PauseInvitesForever"]
    turn_on("PauseInvitesForever")
    state = {"features": ["COMMUNITY"]}
    patches = []

    def gp(m, path, body=None, timeout=10):
        if m == "PATCH":
            patches.append(body)
            state["features"] = body["features"]
            return 200, {}
        return 200, {"id": "5", "name": "No Matter What", "features": list(state["features"])}

    pi.api = gp
    assert "paused" in pi.change("5", True)
    assert patches[-1] == {"features": ["COMMUNITY", "INVITES_DISABLED"]}
    assert "already" in pi.change("5", True)
    assert "open again" in pi.change("5", False) and state["features"] == ["COMMUNITY"]
    print("PauseInvitesForever ok")

    # Dearrow
    da = P["Dearrow"]
    turn_on("Dearrow")
    asked = []

    def look_up(vid):
        asked.append(vid)
        return "Calm title", da.THUMB.format(vid, 12.5)

    da.lookup = look_up

    def yt(vid="abcdefghijk"):
        return {
            "provider": {"name": "YouTube"},
            "title": "YOU WON'T BELIEVE",
            "video": {"url": f"https://www.youtube.com/embed/{vid}"},
            "thumbnail": {"url": "https://i.ytimg.com/x.jpg", "proxy_url": "https://images-ext/x.jpg"},
        }

    m = {"id": "70", "channel_id": "9", "content": "look", "embeds": [yt()]}
    n = len(sent)
    dispatch("MESSAGE_CREATE", m)
    assert m["embeds"][0]["title"] == "YOU WON'T BELIEVE"  # not known yet: as it was
    go_to("8")
    gone = {"id": "69", "channel_id": "9", "content": "", "author": {"id": "1"}, "embeds": [yt("deleted-vid")]}
    dispatch("MESSAGE_CREATE", gone)
    dispatch("MESSAGE_DELETE", {"id": "69", "channel_id": "9"})
    time.sleep(0.3)
    assert not asked, "its channel isn't open"
    go_to("9")
    for _ in range(50):
        if any(e == "MESSAGE_UPDATE" for e, _ in sent[n:]):
            break
        time.sleep(0.05)
    up = next(d for e, d in sent[n:] if e == "MESSAGE_UPDATE")
    assert up["id"] == "70" and up["content"] == "look" and up["embeds"][0]["title"] == "Calm title"
    assert "dearrow-thumb" in up["embeds"][0]["thumbnail"]["proxy_url"]
    m2 = {"id": "71", "channel_id": "9", "embeds": [yt()]}
    dispatch("MESSAGE_CREATE", m2)
    assert m2["embeds"][0]["title"] == "Calm title"  # known: at once
    set_setting("Dearrow", "replaceElements", "1")
    m3 = {"id": "72", "channel_id": "9", "embeds": [yt()]}
    dispatch("MESSAGE_CREATE", m3)
    assert m3["embeds"][0]["title"] == "Calm title" and m3["embeds"][0]["thumbnail"]["url"].startswith(
        "https://i.ytimg"
    )
    answer("/api/v9/channels/9/messages", [{"id": "73", "channel_id": "9", "embeds": [yt(), yt("another-vid")]}])
    time.sleep(0.5)
    assert asked == ["abcdefghijk", "another-vid"], asked  # each video once
    dispatch("MESSAGE_CREATE", {"id": "74", "channel_id": "8", "embeds": [yt("not-for-off")]})
    turn_on()
    go_to("8")  # switched off meanwhile: nothing waits any more
    time.sleep(0.2)
    turn_on("Dearrow")
    go_to("9"), go_to("8")
    time.sleep(0.2)
    assert len(asked) == 2, asked
    assert da.tidy(">Calm >title here") == "Calm title here"
    print("Dearrow ok")


if __name__ == "__main__":
    test_parity_batch2()
