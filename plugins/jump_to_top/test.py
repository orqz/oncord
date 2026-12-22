# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, menu, send, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_jump_to_top():
    calls = []

    N = "JumpToTop"
    pl = P[N]
    assert pl.DESCRIPTION
    turn_on(N)
    pl.api = FakeApi(
        {
            ("GET", "/channels/50"): (200, {"id": "50", "guild_id": "5", "type": 0}),
            ("GET", "/channels/50/messages?after=0&limit=1"): (200, [{"id": "51"}]),
            ("GET", "/channels/60"): (200, {"id": "60", "type": 15}),
            ("GET", "/channels/70"): (200, {"id": "70", "type": 1}),
            ("GET", "/channels/70/messages?after=0&limit=1"): (403, None),
        },
        calls,
    )
    assert oncord.plugin_command(N, "50").endswith("https://discord.com/channels/5/50/51")
    assert "Forum" in oncord.plugin_command(N, "<#60>")
    assert oncord.plugin_command(N, "70").endswith("https://discord.com/channels/@me/70/70")  # the channel's own id
    assert "open a channel" in oncord.plugin_command(N, "")
    send("GET", "/api/v9/channels/50/messages?limit=50")
    assert oncord.plugin_command(N, "").endswith("/5/50/51")
    calls.clear()
    out = oncord.plugin_command(N, "https://discord.com/channels/5/50/999")
    assert out.endswith("/5/50/51") and ("GET", "/channels/50", None) not in calls

    # the menu entry copies it
    got = []
    pl.copy_text = lambda t: got.append(t) or True
    assert menu("message", N, "top", "50", "999") == "Copied the link to this channel's first message."
    assert got == ["https://discord.com/channels/5/50/51"]
    assert "Forum" in menu("message", N, "top", "60", "999") and len(got) == 1
    print("JumpToTop ok")


if __name__ == "__main__":
    test_parity_jump_to_top()
