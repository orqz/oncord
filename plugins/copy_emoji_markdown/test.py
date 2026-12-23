# SPDX-License-Identifier: GPL-3.0-or-later
"""CopyEmojiMarkdown: the codes its menu entry copies. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, menu, set_setting, turn_on  # noqa: E402

import oncord_api


def test_parity_copy_emoji_markdown():
    calls = []

    N = "CopyEmojiMarkdown"
    pl = P[N]
    assert pl.DESCRIPTION
    assert pl.RESTART_NEEDED is False
    msg = {
        "id": "20",
        "channel_id": "10",
        "content": "hi <:blob:111> <a:dance~1:222> <:blob:111>",
        "reactions": [
            {"emoji": {"id": "333", "name": "pog", "animated": False}},
            {"emoji": {"id": None, "name": "👽"}},
        ],
        "message_snapshots": [{"message": {"content": "<:fwd:444>"}}],
    }
    oncord_api.api = FakeApi({("GET", "/channels/10/messages?limit=1&around=20"): (200, [msg])}, calls)
    turn_on(N)
    got = []
    pl.copy_text = lambda text: got.append(text) or True
    codes = ["<:blob:111>", "<a:dance:222>", "<:pog:333>", "👽", "<:fwd:444>"]
    out = menu("message", N, "copy", "10", "20")
    assert got == [" ".join(codes)], got
    assert out == "Copied `<:blob:111>` `<a:dance:222>` `<:pog:333>` 👽 `<:fwd:444>`", out
    # on one emoji: its id, or the character
    assert menu("emoji", N, "one", "10", "20", target="222") == "Copied `<a:dance:222>`" and got[-1] == "<a:dance:222>"
    assert menu("emoji", N, "one", "10", "20", target="👽") == "Copied 👽" and got[-1] == "👽"
    assert menu("emoji", N, "one", "10", "20", target="999") == "Couldn't read that message."
    set_setting(N, "copyUnicode", False)
    n = len(got)
    assert "built-in" in menu("emoji", N, "one", "10", "20", target="👽") and len(got) == n
    menu("message", N, "copy", "10", "20")
    assert "👽" not in got[-1] and "<:fwd:444>" in got[-1]
    pl.copy_text = lambda text: False
    assert "`<:blob:111>`" in menu("message", N, "copy", "10", "20")
    assert "Couldn't" in menu("message", N, "copy", "10", "99")
    print("CopyEmojiMarkdown ok")


if __name__ == "__main__":
    test_parity_copy_emoji_markdown()
