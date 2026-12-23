# SPDX-License-Identifier: GPL-3.0-or-later
"""BiggerStreamPreview: whose stream is known, and the menu entry. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, dispatch, menu, shows, turn_on  # noqa: E402


def test_parity_bigger_stream_preview():
    calls = []

    N = "BiggerStreamPreview"
    pl = P[N]
    assert pl.DESCRIPTION
    assert pl.RESTART_NEEDED is False
    pl.api = FakeApi(
        {
            ("GET", "/streams/guild:1:2:77/preview"): (200, {"url": "https://media.discordapp.net/p.jpg"}),
            ("GET", "/streams/call:5:88/preview"): (404, None),
        },
        calls,
    )
    turn_on(N)
    dispatch(
        "GUILD_CREATE",
        {
            "id": "1",
            "voice_states": [
                {
                    "user_id": "77",
                    "channel_id": "2",
                    "self_stream": True,
                    "member": {"nick": "Streamer", "user": {"id": "77", "username": "s"}},
                }
            ],
        },
    )
    opened = []
    pl.open_link = lambda url: opened.append(url) or True
    assert shows("user", N, "preview", "77")
    assert menu("user", N, "preview", "77", "1") is None and opened == ["https://media.discordapp.net/p.jpg"]
    pl.open_link = lambda url: False  # no browser: the link itself
    out = menu("user", N, "preview", "77", "1")
    assert out == "Stream preview of Streamer:\nhttps://media.discordapp.net/p.jpg", out
    dispatch("VOICE_STATE_UPDATE", {"user_id": "88", "channel_id": "5", "self_stream": True})  # DM call
    assert "No preview" in menu("user", N, "preview", "88")
    assert calls[-1][1] == "/streams/call:5:88/preview"
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "1", "user_id": "77", "channel_id": "2", "self_stream": False})
    assert "Streamer isn't streaming" in menu("user", N, "preview", "77")
    assert not shows("user", N, "preview", "77")
    # traffic never changed
    d = {"user_id": "9", "channel_id": "2", "self_stream": True}
    assert dispatch("VOICE_STATE_UPDATE", d) == {"user_id": "9", "channel_id": "2", "self_stream": True}
    print("BiggerStreamPreview ok")


if __name__ == "__main__":
    test_parity_bigger_stream_preview()
