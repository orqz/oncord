# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi, message  # noqa: E402

from parity_common import P, answer, dispatch, sent, turn_on  # noqa: E402

import oncord
import oncord_api  # noqa: E402


def test_parity_hide_media():
    N = "HideMedia"
    h = P[N]
    assert h.DESCRIPTION
    assert h.ENABLED_BY_DEFAULT is False and h.RESTART_NEEDED is False
    G, C, M, M2 = "100", "200", "300", "301"
    asked = []

    def msg(mid=M, **kw):
        m = message(
            mid,
            C,
            "look",
            "7",
            "a",
            attachments=[{"id": "1", "filename": "a.png"}],
            embeds=[{"type": "image", "url": "u"}],
            sticker_items=[{"id": "9"}],
            components=[{"type": 1}],
            reactions=[{"count": 1}],
        )
        m.update(kw)
        return m

    oncord_api.api = h.api = FakeApi(
        {f"/channels/{C}/messages?limit=1&around={M2}": lambda *_: (200, [msg(M2)])}, asked, record=PATH
    )

    turn_on(N)
    assert oncord.plugin_command(N, "list") == "No messages have their media hidden."
    dispatch("MESSAGE_CREATE", msg())  # seen: no request needed later
    n = len(sent)
    out = oncord.plugin_command(N, f"https://discord.com/channels/{G}/{C}/{M}")
    assert out == "Media hidden." and not asked
    e, up = sent[n]
    assert e == "MESSAGE_UPDATE" and up["id"] == M and up["guild_id"] == G and "reactions" not in up
    assert up["attachments"] == [] and up["embeds"] == [] and up["sticker_items"] == [] and up["components"] == []
    assert up["content"] == "look"

    # every later copy comes without media; other messages keep theirs
    m = dispatch("MESSAGE_UPDATE", msg())
    assert m["attachments"] == [] and m["embeds"] == []
    hist = answer(f"/api/v9/channels/{C}/messages", [msg(), msg("999")])
    assert hist[0]["attachments"] == [] and hist[1]["attachments"]
    oncord.plugin_command(N, f"https://discord.com/channels/{G}/{C}/302")
    fwd = dispatch(
        "MESSAGE_CREATE",
        msg(
            "302",
            attachments=[],
            embeds=[],
            sticker_items=[],
            components=[],
            message_snapshots=[{"message": {"content": "", "attachments": [{"id": "2"}]}}],
        ),
    )
    assert fwd["message_snapshots"][0]["message"]["attachments"] == []

    # show again: the original is sent back
    n = len(sent)
    assert oncord.plugin_command(N, f"https://discord.com/channels/{G}/{C}/{M}") == "Media shown."
    assert sent[n][1]["attachments"] == [{"id": "1", "filename": "a.png"}]
    assert dispatch("MESSAGE_UPDATE", msg())["attachments"]

    # unknown message: asked from Discord; a message without media is refused
    assert oncord.plugin_command(N, f"https://discord.com/channels/@me/{C}/{M2}") == "Media hidden."
    assert asked[-1] == f"/channels/{C}/messages?limit=1&around={M2}" and "guild_id" not in sent[-1][1]
    dispatch("MESSAGE_CREATE", msg("400", attachments=[], embeds=[], sticker_items=[], components=[]))
    assert "no attachments" in oncord.plugin_command(N, f"https://discord.com/channels/{G}/{C}/400")
    assert "2 messages" in oncord.plugin_command(N, "list")
    assert oncord.plugin_command(N, "clear").startswith("Media of every message")
    assert oncord.plugin_command(N, "list") == "No messages have their media hidden."
    assert "Use:" in oncord.plugin_command(N, "nonsense")
    print("HideMedia ok")


if __name__ == "__main__":
    test_parity_hide_media()
