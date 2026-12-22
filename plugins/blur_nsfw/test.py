# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi, message, wait_until  # noqa: E402

from parity_common import P, answer, dispatch, sent, set_setting, turn_on  # noqa: E402


def test_parity_blur_nsfw():
    N = "BlurNSFW"
    b = P[N]
    assert b.DESCRIPTION
    assert b.ENABLED_BY_DEFAULT is False and b.RESTART_NEEDED is False
    asked = []
    b.api = FakeApi(
        {
            "/channels/70": (200, {"id": "70", "type": 0, "nsfw": True, "guild_id": "9"}),
            "/channels/71": (200, {"id": "71", "type": 0, "nsfw": False, "guild_id": "9"}),
        },
        asked,
        record=PATH,
        fresh=True,
    )

    def msg(cid, mid="1", gid="9", **kw):
        m = message(mid, cid, "", "3", "a", attachments=[{"id": "5", "filename": "pic.png", "flags": 0}])
        if gid:
            m["guild_id"] = gid
        m.update(kw)
        return m

    turn_on()
    dispatch("GUILD_CREATE", {"id": "9", "channels": [{"id": "50", "type": 0, "nsfw": True}]})
    assert dispatch("MESSAGE_CREATE", msg("50"))["attachments"][0]["filename"] == "pic.png"

    turn_on(N)
    dispatch(
        "GUILD_CREATE",
        {
            "id": "9",
            "channels": [{"id": "50", "type": 0, "nsfw": True}, {"id": "51", "type": 0, "nsfw": False}],
            "threads": [{"id": "60", "type": 11, "parent_id": "50"}],
        },
    )
    a = dispatch("MESSAGE_CREATE", msg("50"))["attachments"][0]
    assert a["filename"] == "SPOILER_pic.png" and a["flags"] & 8
    assert dispatch("MESSAGE_CREATE", msg("51"))["attachments"][0]["filename"] == "pic.png"
    assert (
        dispatch("MESSAGE_CREATE", msg("60"))["attachments"][0]["filename"] == "SPOILER_pic.png"
    )  # thread of an NSFW channel
    again = dispatch("MESSAGE_UPDATE", msg("50", attachments=[{"id": "5", "filename": "SPOILER_pic.png", "flags": 8}]))
    assert again["attachments"][0]["filename"] == "SPOILER_pic.png"  # not twice

    set_setting(N, "ignoredChannels", "50, 99")
    assert dispatch("MESSAGE_CREATE", msg("50"))["attachments"][0]["filename"] == "pic.png"
    assert dispatch("MESSAGE_CREATE", msg("60"))["attachments"][0]["filename"] == "pic.png"  # by parent
    set_setting(N, "ignoredChannels", "")

    # a channel turned NSFW later
    dispatch("CHANNEL_UPDATE", {"id": "51", "type": 0, "nsfw": True, "guild_id": "9"})
    assert dispatch("MESSAGE_CREATE", msg("51"))["attachments"][0]["filename"] == "SPOILER_pic.png"

    n = len(sent)
    m = dispatch("MESSAGE_CREATE", msg("70", mid="11"))
    assert m["attachments"][0]["filename"] == "pic.png"
    wait_until(lambda: any(e == "MESSAGE_UPDATE" and d["id"] == "11" for e, d in sent[n:]))
    up = [d for e, d in sent[n:] if d["id"] == "11"][0]
    assert up["attachments"][0]["filename"] == "SPOILER_pic.png"
    assert dispatch("MESSAGE_CREATE", msg("70", mid="12"))["attachments"][0]["filename"] == "SPOILER_pic.png"
    assert asked.count("/channels/70") == 1

    n = len(sent)
    h = answer("/api/v9/channels/71/messages", [msg("71", mid="13", gid=None)])
    assert h[0]["attachments"][0]["filename"] == "pic.png"
    wait_until(lambda: "/channels/71" in asked)
    time.sleep(0.1)
    assert not [d for e, d in sent[n:] if d.get("id") == "13"]

    # DMs: never asked
    dispatch("CHANNEL_CREATE", {"id": "80", "type": 1})
    answer("/api/v9/channels/80/messages", [msg("80", mid="14", gid=None)])
    dispatch("MESSAGE_CREATE", msg("81", mid="15", gid=None))
    time.sleep(0.1)
    assert "/channels/80" not in asked and "/channels/81" not in asked

    # channel list answers teach it too
    answer("/api/v9/guilds/9/channels", [{"id": "90", "type": 0, "nsfw": True, "guild_id": "9"}])
    assert dispatch("MESSAGE_CREATE", msg("90"))["attachments"][0]["filename"] == "SPOILER_pic.png"

    # search and pins take no MESSAGE_UPDATE: their answer waits for the channel (and finds pins' items)
    b.api.routes["/channels/72"] = lambda *_: (
        time.sleep(0.3),
        (200, {"id": "72", "type": 0, "nsfw": True, "guild_id": "9"}),
    )[1]
    b.api.routes["/channels/73"] = lambda *_: (
        time.sleep(3),
        (200, {"id": "73", "type": 0, "nsfw": True, "guild_id": "9"}),
    )[1]
    s = answer("/api/v9/guilds/9/messages/search", {"messages": [[msg("72", mid="16", gid=None)]], "total_results": 1})
    assert s["messages"][0][0]["attachments"][0]["filename"] == "SPOILER_pic.png"
    p = answer("/api/v9/channels/90/messages/pins", {"items": [{"message": msg("90", mid="17", gid=None)}]})
    assert p["items"][0]["message"]["attachments"][0]["filename"] == "SPOILER_pic.png"
    n = len(sent)
    start = time.monotonic()
    s = answer(
        "/api/v9/channels/73/messages/search", {"messages": [[msg("73", mid="18", gid=None)]], "total_results": 1}
    )
    assert (
        1.4 < time.monotonic() - start < 2.0 and s["messages"][0][0]["attachments"][0]["filename"] == "SPOILER_pic.png"
    )
    wait_until(lambda: any(d.get("id") == "18" for e, d in sent[n:]), 300)
    assert len([1 for e, d in sent[n:] if d.get("id") == "18"]) == 1

    # a channel that can't be looked up counts as NSFW, until it's asked for again
    b.api.routes["/channels/74"] = (403, None)
    n = len(sent)
    dispatch("MESSAGE_CREATE", msg("74", mid="19"))
    wait_until(lambda: any(d.get("id") == "19" for _e, d in sent[n:]))
    assert sent[-1][1]["attachments"][0]["filename"] == "SPOILER_pic.png"
    h = answer("/api/v9/channels/74/messages", [msg("74", mid="20", gid=None)])
    assert h[0]["attachments"][0]["filename"] == "SPOILER_pic.png" and asked.count("/channels/74") == 1
    set_setting(N, "ignoredChannels", "74")
    assert dispatch("MESSAGE_CREATE", msg("74"))["attachments"][0]["filename"] == "pic.png"
    set_setting(N, "ignoredChannels", "")
    b.failed["74"] = 0
    b.api.routes["/channels/74"] = (200, {"id": "74", "type": 0, "guild_id": "9"})
    dispatch("MESSAGE_CREATE", msg("74", mid="21"))
    wait_until(lambda: b.is_nsfw("74") is False)
    assert dispatch("MESSAGE_CREATE", msg("74"))["attachments"][0]["filename"] == "pic.png"
    print("BlurNSFW ok")


if __name__ == "__main__":
    test_parity_blur_nsfw()
