# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, answer, dispatch, turn_on  # noqa: E402


def test_parity_image_link():
    N = "ImageLink"
    il = P[N]
    assert il.DESCRIPTION
    assert il.ENABLED_BY_DEFAULT is False and il.RESTART_NEEDED is False
    URL = "https://i.imgur.com/cat.png"

    def msg(**kw):
        m = {
            "id": "1",
            "channel_id": "2",
            "author": {"id": "3", "username": "a"},
            "content": URL,
            "embeds": [
                {"type": "image", "url": URL},
                {"type": "gifv", "url": "https://tenor.com/x"},
                {"type": "rich", "url": URL},
                {"type": "image", "url": "https://x.com/a.png#f"},
            ],
        }
        m.update(kw)
        return m

    turn_on()
    m = dispatch("MESSAGE_CREATE", msg())
    assert m["embeds"][0]["url"] == URL

    turn_on(N)
    m = dispatch("MESSAGE_CREATE", msg(content=URL + " https://x.com/a.png#f"))
    assert m["embeds"][0]["url"] == URL + "#"
    assert m["embeds"][1]["url"] == "https://tenor.com/x"
    assert m["embeds"][2]["url"] == URL
    assert m["embeds"][3]["url"] == "https://x.com/a.png#f"
    assert m["content"] == URL + " https://x.com/a.png#f"
    m = dispatch("MESSAGE_UPDATE", m)
    assert m["embeds"][0]["url"] == URL + "#"  # not twice

    hist = answer(
        "/api/v9/channels/2/messages",
        [
            msg(),
            msg(
                id="5",
                content="",
                message_snapshots=[{"message": {"content": URL, "embeds": [{"type": "gifv", "url": URL}]}}],
            ),
        ],
    )
    assert hist[0]["embeds"][0]["url"] == URL + "#"
    assert hist[1]["message_snapshots"][0]["message"]["embeds"][0]["url"] == URL + "#"
    res = answer("/api/v9/guilds/9/messages/search?content=cat", {"messages": [[msg()]], "total_results": 1})
    assert res["messages"][0][0]["embeds"][0]["url"] == URL + "#"
    other = answer("/api/v9/users/@me", {"content": URL, "embeds": [{"type": "image", "url": URL}]})
    assert other["embeds"][0]["url"] == URL
    print("ImageLink ok")


if __name__ == "__main__":
    test_parity_image_link()
