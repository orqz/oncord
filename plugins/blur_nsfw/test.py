# SPDX-License-Identifier: GPL-3.0-or-later
"""BlurNSFW: attachments in NSFW channels arrive as spoilers. No network."""

import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi, message, wait_until  # noqa: E402

from parity_common import P, answer, dispatch, send, sent, set_setting, turn_on  # noqa: E402

import oncord_guilds


def test_parity_blur_nsfw():
    N = "BlurNSFW"
    b = P[N]
    assert b.DESCRIPTION
    assert b.RESTART_NEEDED is False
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

    def name(m):
        return m["attachments"][0]["filename"]

    def updates(mid, since):
        return [d for e, d in sent[since:] if e == "MESSAGE_UPDATE" and d["id"] == mid]

    # unknown server channel: blurred at once, asked for once in the background, and left alone if it's NSFW
    n = len(sent)
    assert name(dispatch("MESSAGE_CREATE", msg("70", mid="11"))) == "SPOILER_pic.png"
    wait_until(lambda: b.is_nsfw("70"))
    assert name(dispatch("MESSAGE_CREATE", msg("70", mid="12"))) == "SPOILER_pic.png"
    time.sleep(b.SETTLE + 0.1)
    assert asked.count("/channels/70") == 1 and not updates("11", n)

    # an unknown normal one: blurred at first, then as it was, with what later plugins changed
    n = len(sent)
    m = msg("71", mid="13", gid=None, reactions=[{"count": 1}])
    h = answer("/api/v9/channels/71/messages", [m, msg("71", mid="130", gid=None)])
    assert name(h[0]) == name(h[1]) == "SPOILER_pic.png" and h[0]["attachments"][0]["flags"] & 8
    wait_until(lambda: updates("13", n) and updates("130", n))
    up = updates("13", n)[0]
    assert up["attachments"] == [{"id": "5", "filename": "pic.png", "flags": 0}], up
    assert up["guild_id"] == "9" and "reactions" not in up and len(updates("13", n)) == 1
    assert name(dispatch("MESSAGE_CREATE", msg("71", mid="131"))) == "pic.png"
    b.api.routes["/channels/75"] = lambda *_: (time.sleep(0.2), (200, {"id": "75", "type": 0, "guild_id": "9"}))[1]
    late = msg("75", mid="31")
    dispatch("MESSAGE_CREATE", late)
    late["content"] = "changed by a later plugin"
    dispatch("MESSAGE_CREATE", msg("75", mid="32"))
    dispatch("MESSAGE_DELETE", {"id": "32", "channel_id": "75", "guild_id": "9"})
    wait_until(lambda: updates("31", n))
    time.sleep(0.1)
    assert updates("31", n)[0]["content"] == "changed by a later plugin" and not updates("32", n)

    # a channel you open is asked for together with its messages, and only then
    b.api.routes["/channels/76"] = (200, {"id": "76", "type": 0, "nsfw": False, "guild_id": "9"})
    oncord_guilds.channels.clear()
    send("GET", "/api/v9/channels/76/messages?limit=50")
    time.sleep(0.05)
    assert "/channels/76" not in asked  # it may be a DM
    oncord_guilds.on_dispatch("CHANNEL_CREATE", {"id": "76", "type": 0, "guild_id": "9"})
    send("GET", "/api/v9/channels/76/messages?limit=50")
    wait_until(lambda: b.is_nsfw("76") is False)
    h = answer("/api/v9/channels/76/messages", [msg("76", mid="33", gid=None)])
    assert name(h[0]) == "pic.png" and asked.count("/channels/76") == 1

    # answers are remembered for the next start
    for known in (b.nsfw, b.parent, b.answers):
        known.clear()
    b.load()
    assert b.is_nsfw("71") is False and b.is_nsfw("70") is True and b.is_nsfw("50") is None
    assert name(dispatch("MESSAGE_CREATE", msg("71", mid="34"))) == "pic.png" and asked.count("/channels/71") == 1
    dispatch("CHANNEL_UPDATE", {"id": "76", "type": 0, "nsfw": True, "guild_id": "9"})
    assert json.loads(b.FILE.read_text(encoding="utf-8"))["76"][0] is True
    # after a week, or when the plugin was off, they're checked again: here the channel has become NSFW
    b.on_switch(True)
    b.api.routes["/channels/71"] = (200, {"id": "71", "type": 0, "nsfw": True, "guild_id": "9"})
    n = len(sent)
    assert name(dispatch("MESSAGE_CREATE", msg("71", mid="35"))) == "pic.png"
    wait_until(lambda: updates("35", n))
    assert name(updates("35", n)[0]) == "SPOILER_pic.png" and asked.count("/channels/71") == 2
    b.FILE.write_text("[1", encoding="utf-8")
    b.load()  # a broken file is no problem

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
    # a DM's search is neither blurred nor asked for
    oncord_guilds.on_dispatch("CHANNEL_CREATE", {"id": "82", "type": 1})
    s = answer("/api/v9/channels/82/messages/search", {"messages": [[msg("82", mid="22", gid=None)]]})
    assert name(s["messages"][0][0]) == "pic.png" and "/channels/82" not in asked
    wait_until(lambda: b.is_nsfw("73"), 300)
    assert not updates("18", n)

    # a channel that can't be looked up counts as NSFW, until it's asked for again
    b.api.routes["/channels/74"] = (403, None)
    n = len(sent)
    assert name(dispatch("MESSAGE_CREATE", msg("74", mid="19"))) == "SPOILER_pic.png"
    wait_until(lambda: "74" in b.failed)
    h = answer("/api/v9/channels/74/messages", [msg("74", mid="20", gid=None)])
    assert h[0]["attachments"][0]["filename"] == "SPOILER_pic.png" and asked.count("/channels/74") == 1
    set_setting(N, "ignoredChannels", "74")
    assert dispatch("MESSAGE_CREATE", msg("74"))["attachments"][0]["filename"] == "pic.png"
    set_setting(N, "ignoredChannels", "")
    b.failed["74"] = 0
    b.api.routes["/channels/74"] = (200, {"id": "74", "type": 0, "guild_id": "9"})
    dispatch("MESSAGE_CREATE", msg("74", mid="21"))
    wait_until(lambda: updates("21", n) and updates("19", n))  # the earlier ones clear up too
    assert dispatch("MESSAGE_CREATE", msg("74"))["attachments"][0]["filename"] == "pic.png"
    print("BlurNSFW ok")


if __name__ == "__main__":
    test_parity_blur_nsfw()
