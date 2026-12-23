# SPDX-License-Identifier: GPL-3.0-or-later
"""HideMedia: toggled from the menu, stripped everywhere. No network."""

import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi, message, remove  # noqa: E402

from parity_common import P, answer, dispatch, menu, sent, shows, turn_on  # noqa: E402

import oncord_api  # noqa: E402
import oncord_native  # noqa: E402


def test_parity_hide_media():
    N = "HideMedia"
    h = P[N]
    assert h.DESCRIPTION
    assert h.RESTART_NEEDED is False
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
        {
            f"/channels/{C}/messages?limit=1&around={M2}": lambda *_: (200, [msg(M2)]),
            f"/channels/{C}": (200, {"id": C, "type": 1}),
        },
        asked,
        record=PATH,
    )

    turn_on(N)
    assert h.hidden() == []
    dispatch("MESSAGE_CREATE", msg(guild_id=G))  # seen: no request needed later
    n = len(sent)
    assert shows("button", N, "hide", M) and not shows("button", N, "show", M) and not shows("button", N, "hide", "1")
    assert menu("message", N, "toggle", C, M) is None and h.hidden() == [M] and not asked
    assert shows("button", N, "show", M) and not shows("button", N, "hide", M)
    e, up = sent[n]
    assert e == "MESSAGE_UPDATE" and up["id"] == M and up["guild_id"] == G and "reactions" not in up
    assert up["attachments"] == [] and up["embeds"] == [] and up["components"] == []
    assert up["sticker_items"], "Phoenix doesn't read them in an update"
    assert up["content"] == "look"

    # every later copy comes without media; other messages keep theirs
    m = dispatch("MESSAGE_UPDATE", msg(guild_id=G))
    assert m["attachments"] == [] and m["embeds"] == []
    hist = answer(f"/api/v9/channels/{C}/messages", [msg(guild_id=G), msg("999")])
    assert hist[0]["attachments"] == [] and hist[1]["attachments"]
    # Discord says 404: still hidden
    assert menu("message", N, "toggle", C, "302").startswith("Media hidden. (Couldn't load the message")
    fwd = dispatch(
        "MESSAGE_CREATE",
        msg(
            "302",
            attachments=[],
            embeds=[],
            sticker_items=[],
            components=[],
            message_snapshots=[
                {"message": {"content": "", "attachments": [{"id": "2"}], "sticker_items": [{"id": "9"}]}}
            ],
        ),
    )
    inner = fwd["message_snapshots"][0]["message"]
    assert inner["attachments"] == [] and inner["sticker_items"] == []

    # show again: the original is sent back
    n = len(sent)
    assert menu("message", N, "toggle", C, M) is None and M not in h.hidden()
    assert sent[n][1]["attachments"] == [{"id": "1", "filename": "a.png"}]
    assert dispatch("MESSAGE_UPDATE", msg())["attachments"]

    # unknown message: asked from Discord; a message without media is refused
    del asked[:]
    assert menu("message", N, "toggle", C, M2) is None
    assert asked == [f"/channels/{C}/messages?limit=1&around={M2}", f"/channels/{C}"]
    assert "guild_id" not in sent[-1][1], "a DM has none"
    dispatch("MESSAGE_CREATE", msg("400", attachments=[], embeds=[], sticker_items=[], components=[]))
    assert "no attachments" in menu("message", N, "toggle", C, "400")
    assert h.hidden() == ["302", M2]

    # only a sticker: native.c hides it, so without that there's no button
    only = {"attachments": [], "embeds": [], "components": [], "guild_id": G}
    active, stickers = oncord_native.DIR / "native-hide-media-active", oncord_native.DIR / "native-hide-stickers.txt"
    dispatch("MESSAGE_CREATE", msg("500", **only))
    assert not shows("button", N, "hide", "500") and "stickers" in menu("message", N, "toggle", C, "500")
    active.write_text(f"{os.getpid()}\n", encoding="utf-8")
    dispatch("MESSAGE_CREATE", msg("501", **only))
    assert shows("button", N, "hide", "501") and menu("message", N, "toggle", C, "501") is None
    assert stickers.read_text(encoding="utf-8").splitlines() == ["302\t1", M2 + "\t1", "501\t1"]
    hist = answer(f"/api/v9/channels/{C}/messages", [msg("501", **only)])
    assert hist[0]["sticker_items"], "taken out here it couldn't come back"
    assert menu("message", N, "toggle", C, "501") is None and "501" not in stickers.read_text(encoding="utf-8")
    remove(active)
    print("HideMedia ok")


if __name__ == "__main__":
    test_parity_hide_media()
