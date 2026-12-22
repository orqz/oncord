# SPDX-License-Identifier: GPL-3.0-or-later
"""BetterGifAltText: alt text from the words in a GIF's file name. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, answer, dispatch, turn_on  # noqa: E402


def test_parity_better_gif_alt_text():
    N = "BetterGifAltText"
    g = P[N]
    assert g.DESCRIPTION
    assert g.ENABLED_BY_DEFAULT is False and g.RESTART_NEEDED is False

    assert g.gif_words("happy-cat_dance.party2024.gif") == "happy cat dance party"
    assert g.gif_words("SPOILER_Don't_Panic.GIF") == "Don't Panic"
    assert g.gif_words("123.gif") == g.gif_words("") == ""
    assert g.gif_words("a3f9bc21e_" + "x" * 60 + ".gif") == ""  # ids
    assert g.gif_words("χαρούμενη-γάτα.gif") == "χαρούμενη γάτα"
    long = g.gif_words("-".join(["word"] * 80) + ".gif")
    assert len(long) <= 120 and long.endswith("word…"), long

    def msg():
        return {
            "id": "1",
            "channel_id": "2",
            "author": {"id": "3", "username": "a"},
            "content": "",
            "attachments": [
                {"filename": "happy_cat.gif", "content_type": "image/gif", "url": "https://cdn/a/happy_cat.gif?ex=1"},
                {
                    "filename": "own.gif",
                    "content_type": "image/gif",
                    "url": "https://cdn/own.gif",
                    "description": "my alt",
                },
                {"filename": "p.png", "content_type": "image/png", "url": "https://cdn/p.png"},
                {"filename": "1234.gif", "content_type": "image/gif", "url": "https://cdn/1234.gif"},
            ],
        }

    turn_on()
    assert "description" not in dispatch("MESSAGE_CREATE", msg())["attachments"][0]
    turn_on(N)
    a = dispatch("MESSAGE_CREATE", msg())["attachments"]
    assert a[0]["description"] == "GIF: happy cat"
    assert a[1]["description"] == "my alt"
    assert "description" not in a[2]
    assert a[3]["description"] == "GIF"
    h = answer("/api/v9/channels/2/messages", [msg()])
    assert h[0]["attachments"][0]["description"] == "GIF: happy cat"
    print("BetterGifAltText ok")


if __name__ == "__main__":
    test_parity_better_gif_alt_text()
