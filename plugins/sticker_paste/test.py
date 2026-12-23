# SPDX-License-Identifier: GPL-3.0-or-later
"""StickerPaste: a picked sticker waits for the next message. No network."""

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, send, sent, turn_on  # noqa: E402


def test_parity_sticker_paste():
    N = "StickerPaste"
    sp = P[N]
    assert sp.DESCRIPTION
    assert sp.RESTART_NEEDED is False
    MSG = "/api/v9/channels/9/messages"
    PICK = {"content": "", "nonce": "77", "sticker_ids": ["111"], "tts": False}

    turn_on()
    f, b = send("POST", MSG, dict(PICK))
    assert f.response is None and b == PICK

    turn_on(N)
    n = len(sent)
    f, _ = send("POST", MSG, dict(PICK))
    assert f.response is not None and f.response.status_code == 200
    ev, msg = sent[n]
    assert ev == "MESSAGE_CREATE" and msg["channel_id"] == "9" and msg["nonce"] == "77" and msg["flags"] == 64
    assert sp.held["9"][0] == ["111"] and "3 minutes" in msg["content"]

    # another channel isn't affected
    _, b = send("POST", "/api/v9/channels/8/messages", {"content": "hi"})
    assert "sticker_ids" not in b
    # the next message here carries it
    _, b = send("POST", MSG, {"content": "hey", "nonce": "78"})
    assert b == {"content": "hey", "nonce": "78", "sticker_ids": ["111"]}, b
    _, b = send("POST", MSG, {"content": "again"})
    assert "sticker_ids" not in b

    # picking again replaces; at most 3 with the message's own
    send("POST", MSG, {"sticker_ids": ["1"]})
    send("POST", MSG, {"sticker_ids": ["2"]})
    _, b = send("POST", MSG, {"content": "x", "sticker_ids": ["3", "4"]})
    assert b["sticker_ids"] == ["3", "4", "2"], b

    # not held: a sticker with text, a poll, files, edits
    for body in (
        {"content": "hey", "sticker_ids": ["1"]},
        {"sticker_ids": ["1"], "poll": {}},
        {"sticker_ids": ["1"], "attachments": [{"id": "0"}]},
        {"sticker_ids": []},
    ):
        f, b = send("POST", MSG, dict(body))
        assert f.response is None and b == body, body
    f, b = send("PATCH", MSG + "/5", {"sticker_ids": ["1"]})
    assert f.response is None

    # picked too long ago
    send("POST", MSG, dict(PICK))
    sp.held["9"] = (["111"], time.monotonic() - sp.HOLD_FOR - 1)
    _, b = send("POST", MSG, {"content": "later"})
    assert b == {"content": "later"} and not sp.held, b
    # switched off in between
    send("POST", MSG, dict(PICK))
    turn_on()
    send("GET", "/api/v9/users/@me")
    turn_on(N)
    _, b = send("POST", MSG, {"content": "back on"})
    assert b == {"content": "back on"}, b

    print("StickerPaste ok")


if __name__ == "__main__":
    test_parity_sticker_paste()
