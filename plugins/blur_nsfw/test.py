# SPDX-License-Identifier: GPL-3.0-or-later
"""BlurNSFW: attachments in NSFW channels arrive as spoilers."""

import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi, message, wait_until

from parity_common import ME, P, answer, dispatch, go_to, menu, send, sent, set_setting, turn_on

import oncord_guilds


def test_parity_blur_nsfw():
    N = "BlurNSFW"
    b = P[N]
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
    own = dispatch("MESSAGE_CREATE", msg("50", author={"id": ME}))
    assert own["attachments"][0] == {"id": "5", "filename": "pic.png", "flags": 0}, "yours: an edit could save it"
    assert dispatch("MESSAGE_CREATE", msg("51"))["attachments"][0]["filename"] == "pic.png"
    assert dispatch("MESSAGE_CREATE", msg("60"))["attachments"][0]["filename"] == "SPOILER_pic.png"
    again = dispatch("MESSAGE_UPDATE", msg("50", attachments=[{"id": "5", "filename": "SPOILER_pic.png", "flags": 8}]))
    assert again["attachments"][0]["filename"] == "SPOILER_pic.png"

    set_setting(N, "ignoredChannels", "50, 99")
    assert dispatch("MESSAGE_CREATE", msg("50"))["attachments"][0]["filename"] == "pic.png"
    assert dispatch("MESSAGE_CREATE", msg("60"))["attachments"][0]["filename"] == "pic.png"  # by parent
    set_setting(N, "ignoredChannels", "")

    dispatch("CHANNEL_UPDATE", {"id": "51", "type": 0, "nsfw": True, "guild_id": "9"})
    assert dispatch("MESSAGE_CREATE", msg("51"))["attachments"][0]["filename"] == "SPOILER_pic.png"

    def name(m):
        return m["attachments"][0]["filename"]

    def updates(mid, since):
        return [d for e, d in sent[since:] if e == "MESSAGE_UPDATE" and d["id"] == mid]

    n = len(sent)
    b.api.routes["/channels/77"] = (200, {"id": "77", "type": 0, "nsfw": False, "guild_id": "9"})
    assert name(dispatch("MESSAGE_CREATE", msg("77", mid="10"))) == "SPOILER_pic.png"
    time.sleep(0.2)
    assert not asked, "it isn't open"
    oncord_guilds.on_dispatch("MESSAGE_CREATE", msg("77", mid="10"))
    go_to("77")
    wait_until(lambda: updates("10", n))
    assert name(updates("10", n)[0]) == "pic.png" and asked == ["/channels/77"]

    n = len(sent)
    go_to("70")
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
    go_to("75")
    late = msg("75", mid="31")
    dispatch("MESSAGE_CREATE", late)
    late["content"] = "changed by a later plugin"
    dispatch("MESSAGE_CREATE", msg("75", mid="32"))
    dispatch("MESSAGE_DELETE", {"id": "32", "channel_id": "75", "guild_id": "9"})
    for mid in ("36", "37", "38"):
        dispatch("MESSAGE_CREATE", msg("75", mid=mid))
    edited = {"channel_id": "75", "guild_id": "9", "content": "edited"}
    dispatch("MESSAGE_UPDATE", {"id": "36", **edited})  # without its author
    dispatch("MESSAGE_UPDATE", msg("75", mid="37", attachments=[]))
    b.nsfw["75"] = False
    assert name(dispatch("MESSAGE_UPDATE", msg("75", mid="38", content="edited"))) == "pic.png", "just known"
    wait_until(lambda: updates("31", n) and updates("36", n))
    time.sleep(0.1)
    assert updates("31", n)[0]["content"] == "changed by a later plugin" and not updates("32", n)
    assert updates("36", n)[0]["content"] == "edited" and not updates("37", n) and not updates("38", n)
    assert "75" not in b.waiting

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

    for known in (b.nsfw, b.parent, b.answers):
        known.clear()
    b.load()
    assert b.is_nsfw("71") is False and b.is_nsfw("70") is True and b.is_nsfw("50") is None
    assert name(dispatch("MESSAGE_CREATE", msg("71", mid="34"))) == "pic.png" and asked.count("/channels/71") == 1
    dispatch("CHANNEL_UPDATE", {"id": "76", "type": 0, "nsfw": True, "guild_id": "9"})
    assert json.loads(b.FILE.read_text(encoding="utf-8"))["76"][0] is True
    b.on_switch(True)
    go_to("71")
    b.api.routes["/channels/71"] = (200, {"id": "71", "type": 0, "nsfw": True, "guild_id": "9"})
    n = len(sent)
    assert name(dispatch("MESSAGE_CREATE", msg("71", mid="35"))) == "pic.png"
    wait_until(lambda: updates("35", n))
    assert name(updates("35", n)[0]) == "SPOILER_pic.png" and asked.count("/channels/71") == 2
    b.FILE.write_text("[1", encoding="utf-8")
    b.load()

    dispatch("CHANNEL_CREATE", {"id": "80", "type": 1})
    answer("/api/v9/channels/80/messages", [msg("80", mid="14", gid=None)])
    dispatch("MESSAGE_CREATE", msg("81", mid="15", gid=None))
    time.sleep(0.1)
    assert "/channels/80" not in asked and "/channels/81" not in asked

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
    oncord_guilds.on_dispatch("CHANNEL_CREATE", {"id": "82", "type": 1})
    s = answer("/api/v9/channels/82/messages/search", {"messages": [[msg("82", mid="22", gid=None)]]})
    assert name(s["messages"][0][0]) == "pic.png" and "/channels/82" not in asked
    wait_until(lambda: b.is_nsfw("73"), 300)
    assert not updates("18", n)

    # what another plugin sends again, and what someone forwards
    dispatch("CHANNEL_CREATE", {"id": "91", "type": 0, "nsfw": True, "guild_id": "9"})
    dispatch("CHANNEL_CREATE", {"id": "92", "type": 0, "nsfw": False, "guild_id": "9"})
    n = len(sent)
    for cid, shown in (("91", "SPOILER_pic.png"), ("92", "pic.png"), ("80", "pic.png")):
        m = msg(cid)
        b.on_resend("MESSAGE_UPDATE", m)
        assert name(m) == shown, cid
    forward = {"attachments": [], "message_snapshots": [{"message": {"attachments": msg("1")["attachments"]}}]}

    def inside(m):
        return m["message_snapshots"][0]["message"]["attachments"][0]["filename"]

    assert inside(dispatch("MESSAGE_CREATE", msg("91", **json.loads(json.dumps(forward))))) == "SPOILER_pic.png"
    b.api.routes["/channels/93"] = (200, {"id": "93", "type": 0, "nsfw": False, "guild_id": "9"})
    go_to("93")
    assert inside(dispatch("MESSAGE_CREATE", msg("93", mid="493", **forward))) == "SPOILER_pic.png"
    wait_until(lambda: updates("493", n))
    assert inside(updates("493", n)[0]) == "pic.png"

    b.api.routes["/channels/74"] = (403, None)
    go_to("74")
    n = len(sent)
    assert name(dispatch("MESSAGE_CREATE", msg("74", mid="19"))) == "SPOILER_pic.png"
    wait_until(lambda: "74" in b.failed)
    h = answer("/api/v9/channels/74/messages", [msg("74", mid="20", gid=None)])
    assert h[0]["attachments"][0]["filename"] == "SPOILER_pic.png" and asked.count("/channels/74") == 1
    for i in range(b.KEEP_CHANNELS + 5):
        dispatch("MESSAGE_CREATE", msg(str(5000 + i), mid=str(6000 + i)))
    assert len(b.waiting) <= b.KEEP_CHANNELS + 1 and str(5000 + i) in b.waiting
    set_setting(N, "ignoredChannels", "74")
    assert dispatch("MESSAGE_CREATE", msg("74"))["attachments"][0]["filename"] == "pic.png"
    set_setting(N, "ignoredChannels", "")
    b.failed["74"] = 0
    b.api.routes["/channels/74"] = (200, {"id": "74", "type": 0, "guild_id": "9"})
    dispatch("MESSAGE_CREATE", msg("74", mid="21"))
    wait_until(lambda: updates("21", n) and updates("19", n))
    assert dispatch("MESSAGE_CREATE", msg("74"))["attachments"][0]["filename"] == "pic.png"
    print("BlurNSFW ok")


def test_switched_off():
    """All pictures come back, also one that HideMedia hides and shows only later."""
    b, h = P["BlurNSFW"], P["HideMedia"]
    turn_on("BlurNSFW", "HideMedia")
    b.changed.clear()
    dispatch("CHANNEL_CREATE", {"id": "950", "type": 0, "nsfw": True, "guild_id": "9"})

    def files(name):
        return [{"id": "5", "filename": name, "flags": 0}]

    def msg(mid, name="pic.png"):
        return message(mid, "950", "", "3", "a", attachments=files(name), guild_id="9")

    for mid, name in (("951", "pic.png"), ("952", "SPOILER_own.png"), ("953", "pic.png"), ("954", "old.png")):
        assert dispatch("MESSAGE_CREATE", msg(mid, name))["attachments"][0]["flags"] & 8
    forward = {"message_snapshots": [{"message": {"attachments": files("f.png")}}]}
    dispatch("MESSAGE_CREATE", dict(msg("955"), attachments=[], **json.loads(json.dumps(forward))))
    dispatch("MESSAGE_DELETE", {"id": "953", "channel_id": "950", "guild_id": "9"})
    dispatch("MESSAGE_UPDATE", {"id": "954", "channel_id": "950", "guild_id": "9", "attachments": files("new.png")})
    for mid in ("951", "955"):
        assert menu("message", "HideMedia", "toggle", "950", mid) is None

    n = len(sent)
    b.on_switch(False)
    back = {d["id"]: json.loads(json.dumps(d)) for _e, d in sent[n:]}
    for d in back.values():  # as core/gateway.py does
        h.on_resend("MESSAGE_UPDATE", d)
    assert set(back) == {"951", "952", "954", "955"} and not b.changed, back
    assert back["952"]["attachments"] == files("SPOILER_own.png"), "a spoiler of the author's stays one"
    assert back["954"]["attachments"] == files("new.png") and back["952"]["guild_id"] == "9"
    assert back["951"]["attachments"] == [], "it's still hidden"
    assert back["955"]["message_snapshots"][0]["message"]["attachments"] == []
    for mid in ("951", "955"):
        assert menu("message", "HideMedia", "toggle", "950", mid) is None and mid not in h.hidden()
    assert sent[-2][1]["attachments"] == files("pic.png")
    assert sent[-1][1]["message_snapshots"] == forward["message_snapshots"]
    b.on_switch(False)
    print("BlurNSFW switched off ok")


def test_switched_on_again():
    """Blurs what it showed when it was switched off, and what came since in the open channel."""
    b = P["BlurNSFW"]
    turn_on("BlurNSFW")
    for d in (b.changed, b.shown, b.waiting):
        d.clear()
    b.open_channel.reset()

    def msg(mid, cid, author="3"):
        files = [{"id": "5", "filename": "pic.png", "flags": 0}]
        return message(mid, cid, "hello", author, "a", attachments=files)

    asked = []
    b.api = FakeApi(
        {
            "/channels/960/messages?limit=50": (200, [msg("962", "960"), msg("963", "960", ME), msg("961", "960")]),
            "/channels/960": (200, {"id": "960", "type": 0, "nsfw": True, "guild_id": "9"}),
            "/channels/970": (200, {"id": "970", "type": 0, "nsfw": True, "guild_id": "9"}),
            "/channels/980": (200, {"id": "980", "type": 0, "nsfw": False, "guild_id": "9"}),
        },
        asked,
        record=PATH,
        fresh=True,
    )
    channels = [{"id": "960", "type": 0, "nsfw": True}, {"id": "970", "type": 0, "nsfw": True}]
    dispatch("GUILD_CREATE", {"id": "9", "channels": [*channels, {"id": "980", "type": 0, "nsfw": False}]})
    for mid, cid in (("950", "960"), ("961", "960"), ("971", "970"), ("981", "980")):
        dispatch("MESSAGE_CREATE", dict(msg(mid, cid), guild_id="9"))
    go_to("960")
    b.on_switch(False)
    b.on_switch(False)
    n = len(sent)
    b.on_switch(True)
    wait_until(lambda: len(sent) >= n + 4)
    time.sleep(0.1)
    got = {d["id"]: d for _e, d in sent[n:]}
    assert set(got) == {"950", "971", "962", "961"} and len(sent) == n + 4, (
        "not your own, nor one that isn't restricted"
    )
    for d in got.values():
        assert d["attachments"][0]["filename"] == "SPOILER_pic.png" and d["guild_id"] == "9", d
        assert "content" not in d, "other plugins may have changed that"
    n = len(sent)
    b.on_switch(False)
    assert {d["id"]: d["attachments"][0]["filename"] for _e, d in sent[n:]} == dict.fromkeys(got, "pic.png")

    # the open channel isn't restricted: its messages aren't asked for
    b.shown.clear()
    go_to("980")
    asked.clear()
    n = len(sent)
    b.on_switch(True)
    time.sleep(0.3)
    assert asked == [] and len(sent) == n, asked
    print("BlurNSFW switched on again ok")


if __name__ == "__main__":
    test_parity_blur_nsfw()
    test_switched_off()
    test_switched_on_again()
