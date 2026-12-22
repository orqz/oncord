# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, dispatch, load_waiting, send, sent, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_preview_message():
    N = "PreviewMessage"
    pl = load_waiting(N)
    assert pl.DESCRIPTION
    turn_on(N)
    assert "Open the channel" in oncord.plugin_command(N, "hello")
    dispatch("MESSAGE_CREATE", {"id": "1", "channel_id": "50", "guild_id": "5", "author": {"id": "2"}})
    send("GET", "/api/v9/channels/50/messages?limit=50")
    n = len(sent)
    out = oncord.plugin_command(N, "**bold** <:x:1>")
    assert "<#50>" in out and len(sent) == n + 1
    ev, msg = sent[-1]
    assert ev == "MESSAGE_CREATE" and msg["channel_id"] == "50" and msg["guild_id"] == "5"
    assert msg["flags"] == 64 and msg["content"] == "**bold** <:x:1>" and msg["author"]["id"] == ME
    assert int(msg["id"]) >> 22 > 0
    assert "Use" in oncord.plugin_command(N, "")
    f, _ = send("POST", "/api/v9/channels/60/messages", {"content": "real"})
    assert f.response is None
    oncord.plugin_command(N, "x")
    assert sent[-1][1]["channel_id"] == "60"
    print("PreviewMessage ok")


if __name__ == "__main__":
    test_parity_preview_message()
