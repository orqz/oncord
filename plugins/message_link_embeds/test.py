# SPDX-License-Identifier: GPL-3.0-or-later
"""MessageLinkEmbeds, with no network (api faked)."""

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi  # noqa: E402

from parity_common import ME, P, answer, dispatch, go_to, sent, set_setting, turn_on


def test_parity_message_link_embeds():
    ml = P["MessageLinkEmbeds"]
    ml.GAP = 0
    turn_on("MessageLinkEmbeds")

    G, C, C2, M = "100000000000000001", "200000000000000001", "200000000000000002", "300000000000000001"
    asked = []
    LINKED = {
        "id": M,
        "channel_id": C,
        "content": "the linked text",
        "timestamp": "2026-12-01T10:00:00+00:00",
        "author": {"id": "500000000000000001", "username": "ana", "global_name": "Ana", "avatar": "abc"},
        "attachments": [
            {"url": "https://cdn/x.txt", "content_type": "text/plain"},
            {
                "url": "https://cdn/p.png",
                "proxy_url": "https://media/p.png",
                "content_type": "image/png",
                "width": 64,
                "height": 32,
            },
        ],
        "embeds": [],
    }
    ml.api = FakeApi(
        {
            f"/channels/{C}/messages?*": lambda *_: (200, [dict(LINKED)]),
            f"/channels/{C2}/messages?*": (403, {"message": "Missing Access"}),
            f"/channels/{C}": (200, {"id": C, "type": 0, "name": "general", "guild_id": G}),
        },
        asked,
        record=METHOD_PATH,
        fresh=True,
    )

    dispatch(
        "READY", {"user": {"id": ME}, "guilds": [{"id": G, "properties": {"name": "No Matter What"}, "channels": []}]}
    )

    def wait_update(n, mid):
        for _ in range(100):
            ups = [d for e, d in sent[n:] if e == "MESSAGE_UPDATE" and d["id"] == mid]
            if ups:
                return ups[-1]
            time.sleep(0.02)
        raise AssertionError("no MESSAGE_UPDATE for " + mid)

    link = f"https://discord.com/channels/{G}/{C}/{M}"
    host = {
        "id": "900000000000000001",
        "channel_id": "800",
        "guild_id": G,
        "content": f"see {link}",
        "author": {"id": "7"},
        "embeds": [{"type": "rich", "title": "keep me"}],
    }
    n = len(sent)
    go_to("801")
    dispatch("MESSAGE_CREATE", host)
    assert host["embeds"] == [{"type": "rich", "title": "keep me"}]
    time.sleep(0.3)
    assert not asked, "its channel isn't open"
    go_to("800")
    up = wait_update(n, host["id"])
    assert up["guild_id"] == G and up["content"] == host["content"]
    assert up["embeds"][0]["title"] == "keep me" and len(up["embeds"]) == 2, up["embeds"]
    e = up["embeds"][1]
    assert (
        e["author"]["name"] == "Ana"
        and e["author"]["url"] == link
        and "avatars/500000000000000001/abc" in e["author"]["icon_url"]
    )
    assert e["description"] == "the linked text" and e["timestamp"] == LINKED["timestamp"]
    assert e["image"]["proxy_url"] == "https://media/p.png" and e["image"]["width"] == 64
    assert e["footer"]["text"] == "No Matter What - #general", e["footer"]
    assert (("GET", f"/channels/{C}/messages?limit=1&around={M}")) in asked

    k = len(asked)
    h2 = {
        "id": "900000000000000002",
        "channel_id": "800",
        "content": f"{link} and https://ptb.discord.com/channels/{G}/{C}/{M}",
        "author": {"id": "7"},
        "embeds": [],
    }
    assert dispatch("MESSAGE_CREATE", h2) is h2 and len(h2["embeds"]) == 1 and len(asked) == k
    assert ml.apply(h2) is False and len(h2["embeds"]) == 1

    hist = answer(
        "/api/v9/channels/800/messages",
        [{"id": "900000000000000003", "channel_id": "800", "content": link, "author": {"id": "7"}, "embeds": []}],
    )
    assert hist[0]["embeds"][0]["description"] == "the linked text"

    h3 = {"id": "900000000000000004", "channel_id": "800", "content": f"<{link}>", "author": {"id": "7"}, "embeds": []}
    dispatch("MESSAGE_CREATE", h3)
    assert h3["embeds"] == []

    many = " ".join(f"https://discord.com/channels/{G}/{C}/30000000000000001{i}" for i in range(8))
    for i in range(8):
        ml.cache[(C, f"30000000000000001{i}")] = dict(LINKED, id=f"30000000000000001{i}")
    h4 = {"id": "900000000000000005", "channel_id": "800", "content": many, "author": {"id": "7"}, "embeds": []}
    dispatch("MESSAGE_CREATE", h4)
    assert len(h4["embeds"]) == 5

    set_setting("MessageLinkEmbeds", "idList", G)
    h5 = {"id": "900000000000000006", "channel_id": "800", "content": link, "author": {"id": "7"}, "embeds": []}
    dispatch("MESSAGE_CREATE", h5)
    assert h5["embeds"] == []
    set_setting("MessageLinkEmbeds", "listMode", "whitelist")
    dispatch("MESSAGE_CREATE", h5)
    assert len(h5["embeds"]) == 1
    set_setting("MessageLinkEmbeds", "idList", "7")
    h6 = dict(h5, id="900000000000000007", embeds=[])
    dispatch("MESSAGE_CREATE", h6)
    assert len(h6["embeds"]) == 1
    set_setting("MessageLinkEmbeds", "idList", "1")
    h7 = dict(h5, id="900000000000000008", embeds=[])
    dispatch("MESSAGE_CREATE", h7)
    assert h7["embeds"] == []
    set_setting("MessageLinkEmbeds", "listMode", "blacklist")
    set_setting("MessageLinkEmbeds", "idList", "")

    bad = f"https://discord.com/channels/{G}/{C2}/300000000000000099"
    n, k = len(sent), len(asked)
    h8 = {"id": "900000000000000009", "channel_id": "800", "content": bad, "author": {"id": "7"}, "embeds": []}
    dispatch("MESSAGE_CREATE", h8)
    for _ in range(100):
        if (C2, "300000000000000099") in ml.cache:
            break
        time.sleep(0.02)
    assert ml.cache[(C2, "300000000000000099")] is None and h8["embeds"] == []
    time.sleep(0.1)
    assert not [d for e, d in sent[n:] if e == "MESSAGE_UPDATE" and d["id"] == h8["id"]]
    k2 = len(asked)
    dispatch("MESSAGE_CREATE", dict(h8, id="900000000000000010", embeds=[]))
    time.sleep(0.1)
    assert len(asked) == k2

    seen_msg = {
        "id": "300000000000000077",
        "channel_id": "200000000000000007",
        "content": "seen before",
        "author": {"id": "8", "username": "bo"},
        "embeds": [],
    }
    dispatch("MESSAGE_CREATE", seen_msg)
    k = len(asked)
    h9 = {
        "id": "900000000000000011",
        "channel_id": "800",
        "content": "https://discord.com/channels/@me/200000000000000007/300000000000000077",
        "author": {"id": "7"},
        "embeds": [],
    }
    dispatch("MESSAGE_CREATE", h9)
    assert h9["embeds"][0]["description"] == "seen before" and len(asked) == k

    part = {"id": "900000000000000014", "channel_id": "800", "content": link}
    assert dispatch("MESSAGE_UPDATE", part) is part and "embeds" not in part

    def preview(**linked):
        return ml.make_embed(G, C, M, dict({"id": M, "author": {"id": "8", "username": "bo"}}, **linked))

    png = {"url": "https://cdn/p.png", "content_type": "image/png", "filename": "p.png"}
    files = [{"url": "https://cdn/f", "content_type": "text/plain", "filename": f"f{i}.txt"} for i in range(5)]
    assert preview(attachments=files[:2])["description"] == "Sent `f0.txt`, `f1.txt`"
    e = preview(attachments=[*files, png], embeds=[{"type": "rich", "title": "News"}])
    assert e["description"] == "Sent `f0.txt`, `f1.txt`, `f2.txt` and 3 more" and e["image"] == {"url": png["url"]}
    assert preview(content="hi", attachments=files)["description"] == "hi"
    assert "description" not in preview(attachments=[png])
    hidden = [dict(png, flags=ml.SPOILER), dict(png, filename="SPOILER_p.png")]
    assert all("image" not in preview(attachments=[a]) for a in hidden)
    thumb = {"url": "https://media.tenor.com/x.png", "width": 9, "height": 8}
    assert preview(embeds=[{"type": "gifv", "url": "https://tenor.com/view/x", "thumbnail": thumb}])["image"] == thumb
    assert "image" not in preview(embeds=[{"type": "article", "thumbnail": thumb}, None])
    assert preview(embeds=[{"type": "rich", "image": thumb}])["image"] == thumb

    # components: their texts, wherever they are, and no preview without one
    def text(s, **more):
        return dict({"type": 10, "content": s}, **more)

    box = {"type": 17, "components": [text("in a box"), {"type": 9, "components": [text("beside")], "accessory": {}}]}
    button = {"type": 1, "components": [{"type": 2, "label": "Go"}]}
    made = preview(content="", components=[text("# Top"), {"type": 14}, box, dict(box, spoiler=True), button, None])
    assert made["description"] == "# Top\nin a box\nbeside", made
    assert preview(content="", components=[button]) is None
    assert preview(content="hi", components=[button])["description"] == "hi"
    ml.cache[(C, M)] = {"id": M, "author": {"id": "7"}, "content": "", "components": [button]}
    msg = {"id": "1", "channel_id": "2", "embeds": [], "content": f"https://discord.com/channels/{G}/{C}/{M}"}
    assert ml.links_in(msg) and not ml.apply(msg) and msg["embeds"] == []

    def is_small(how, **linked):
        set_setting("MessageLinkEmbeds", "automodEmbeds", how)
        made = preview(timestamp="2026-01-01T00:00:00Z", **linked)
        assert ("footer" in made) == ("timestamp" in made) == (made["author"]["name"] == "bo")
        return "footer" not in made

    long = "a" * 301
    assert is_small("prefer", content="hi", attachments=[png]) and not is_small("prefer", content=long)
    assert not is_small("prefer", content="hi", attachments=files[:1])
    assert is_small("always", content=long, attachments=[*files, png]) and not is_small("never", content="hi")
    set_setting("MessageLinkEmbeds", "automodEmbeds", "always")
    assert preview(content=long)["description"] == "a" * 299 + "…"
    set_setting("MessageLinkEmbeds", "automodEmbeds", "never")

    assert ml.links_in({"id": M, "channel_id": C, "content": link}) == []

    D, H, X = "200000000000000004", "200000000000000005", "200000000000000006"
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [
                {"id": G, "channels": [{"id": H, "type": 0, "flags": 1 << 17}, {"id": C, "type": 0}]},
                {"id": X},
            ],
            "private_channels": [{"id": D, "type": 1}],
        },
    )
    assert ml.may_see(G, C) and ml.may_see(G, "200000000000000009") and ml.may_see("@me", D)
    assert not ml.may_see(G, H) and not ml.may_see(X, C) and not ml.may_see("@me", C)
    assert not ml.may_see("100000000000000009", C) and not ml.may_see("@me", "200000000000000009")
    k = len(asked)
    for i, place in enumerate((f"{G}/{H}", f"100000000000000009/{C}", "@me/200000000000000009")):
        no = {"id": f"90000000000000002{i}", "channel_id": "800", "author": {"id": "7"}, "embeds": []}
        dispatch("MESSAGE_CREATE", dict(no, content=f"https://discord.com/channels/{place}/300000000000000055"))
    time.sleep(0.3)
    assert len(asked) == k, asked[k:]
    print("MessageLinkEmbeds ok")


if __name__ == "__main__":
    test_parity_message_link_embeds()
