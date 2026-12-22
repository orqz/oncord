# SPDX-License-Identifier: GPL-3.0-or-later
"""GreetStickerPicker: the greet request rewritten. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, send, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api  # noqa: E402


def test_parity_greet_sticker_picker():
    N = "GreetStickerPicker"
    g = P[N]
    assert g.DESCRIPTION
    assert g.ENABLED_BY_DEFAULT is False
    GREET = "/api/v9/channels/9/greet"
    REF = {"channel_id": "9", "message_id": "5", "guild_id": "1"}
    BODY = {
        "sticker_ids": ["754108890559283200"],
        "message_reference": REF,
        "allowed_mentions": {"parse": ["users"], "replied_user": True},
    }

    turn_on()
    f, b = send("POST", GREET, dict(BODY))
    assert b == BODY and f.request.path == GREET

    turn_on(N)
    f, b = send("POST", GREET, dict(BODY))  # client's pick: untouched
    assert b == BODY and f.request.path == GREET

    assert "wumpus" in oncord.plugin_command(N, "wumpus")
    f, b = send("POST", GREET, dict(BODY))
    assert f.request.path == GREET and b["sticker_ids"] == ["749054660769218631"] and b["message_reference"] == REF

    # who had chosen "As a plain message (no limit)" sends a greeting again
    oncord_api.save_config(N, {"sticker": "wumpus", "greetMode": "Message"})
    f, b = send("POST", GREET, dict(BODY))
    assert f.request.path == GREET and b["sticker_ids"] == ["749054660769218631"]
    assert "greetMode" not in g.SETTINGS.defs

    # several at once are a normal reply, at most 3
    assert "Pick 1 to 3" in oncord.plugin_command(N, "multi wumpus,nope")
    assert "Pick 1 to 3" in oncord.plugin_command(N, "multi wumpus,nelly,clyde,choco")
    out = oncord.plugin_command(N, "multi nelly, doggo")
    assert "Multi-Greet: nelly, doggo" in out, out
    f, b = send("POST", GREET, dict(BODY))
    assert f.request.path.endswith("/channels/9/messages") and b["sticker_ids"] == [
        "751606379340365864",
        "816087792291282944",
    ]
    assert b["message_reference"] == REF and b["allowed_mentions"] == BODY["allowed_mentions"], b
    oncord.plugin_command(N, "multi off")
    f, b = send("POST", GREET, dict(BODY))
    assert f.request.path == GREET and b["sticker_ids"] == ["749054660769218631"]

    # other requests untouched
    f, b = send("POST", "/api/v9/channels/9/messages", {"content": "hi"})
    assert b == {"content": "hi"}
    f, b = send("GET", GREET)
    assert f.request.path == GREET
    assert "Use: greet" in oncord.plugin_command(N, "")
    print("GreetStickerPicker ok")


if __name__ == "__main__":
    test_parity_greet_sticker_picker()
