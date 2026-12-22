# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api


def test_parity_copy_emoji_markdown():
    calls = []

    N = "CopyEmojiMarkdown"
    pl = P[N]
    assert pl.DESCRIPTION
    assert pl.ENABLED_BY_DEFAULT is False and pl.RESTART_NEEDED is False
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
    out = oncord.plugin_command(N, "https://discord.com/channels/1/10/20")
    assert out.split("\n") == ["`<:blob:111>`", "`<a:dance:222>`", "`<:pog:333>`", "👽", "`<:fwd:444>`"], out
    set_setting(N, "copyUnicode", False)
    out = oncord.plugin_command(N, "https://discord.com/channels/1/10/20")
    assert "👽" not in out
    assert oncord.plugin_command(N, "<a:x:5>") == "`<a:x:5>`"
    assert "Use" in oncord.plugin_command(N, "nothing")
    assert "Couldn't" in oncord.plugin_command(N, "https://discord.com/channels/1/10/99")
    print("CopyEmojiMarkdown ok")


if __name__ == "__main__":
    test_parity_copy_emoji_markdown()
