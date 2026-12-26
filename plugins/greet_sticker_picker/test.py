# SPDX-License-Identifier: GPL-3.0-or-later
"""GreetStickerPicker: the greet request rewritten."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import ME, P, dispatch, menu, send, set_setting, shows, turn_on  # noqa: E402

import oncord_api  # noqa: E402


def test_parity_greet_sticker_picker():
    N = "GreetStickerPicker"
    g = P[N]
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
    f, b = send("POST", GREET, dict(BODY))
    assert b == BODY and f.request.path == GREET

    set_setting(N, "sticker", "wumpus")
    f, b = send("POST", GREET, dict(BODY))
    assert f.request.path == GREET and b["sticker_ids"] == ["749054660769218631"] and b["message_reference"] == REF

    # an older version's choice
    oncord_api.save_config(N, {"sticker": "wumpus", "greetMode": "Message"})
    f, b = send("POST", GREET, dict(BODY))
    assert f.request.path == GREET and b["sticker_ids"] == ["749054660769218631"]
    assert "greetMode" not in g.SETTINGS.defs

    set_setting(N, "multiGreetChoices", "wumpus,nelly,clyde,choco")
    assert g.multi_choices() == [g.IDS[n] for n in ("wumpus", "nelly", "clyde")]
    set_setting(N, "multiGreetChoices", "nelly, nope, Doggo")
    f, b = send("POST", GREET, dict(BODY))
    assert f.request.path == GREET, "several stickers are switched off"
    set_setting(N, "unholyMultiGreetEnabled", True)
    f, b = send("POST", GREET, dict(BODY))
    assert f.request.path.endswith("/channels/9/messages") and b["sticker_ids"] == [
        "751606379340365864",
        "816087792291282944",
    ]
    assert b["message_reference"] == REF and b["allowed_mentions"] == BODY["allowed_mentions"], b
    set_setting(N, "unholyMultiGreetEnabled", False)
    f, b = send("POST", GREET, dict(BODY))
    assert f.request.path == GREET and b["sticker_ids"] == ["749054660769218631"]

    f, b = send("POST", "/api/v9/channels/9/messages", {"content": "hi"})
    assert b == {"content": "hi"}
    f, b = send("GET", GREET)
    assert f.request.path == GREET
    calls = []
    greet = ("POST", "/channels/9/greet")
    g.api = FakeApi({greet: (200, {"id": "77"})}, calls)
    dispatch("GUILD_CREATE", {"id": "1", "name": "Home", "system_channel_flags": 0})
    joined = {"id": "5", "channel_id": "9", "guild_id": "1", "type": 7, "content": "", "author": {"id": "8"}}
    dispatch("MESSAGE_CREATE", joined)
    dispatch("MESSAGE_CREATE", dict(joined, id="6", type=0, content="hi"))
    dispatch("MESSAGE_CREATE", dict(joined, id="7", author={"id": ME}))
    assert [shows("message", N, "doggo", mid) for mid in ("5", "6", "7")] == [True, False, False]
    assert not calls and menu("message", N, "doggo", "9", "5") is None
    assert calls == [(*greet, {"sticker_ids": [g.IDS["doggo"]], "message_reference": REF})]
    g.api = FakeApi({greet: (403, {"message": "Missing Permissions"})}, calls)
    assert menu("message", N, "nelly", "9", "5") == "Couldn't greet them: Missing Permissions."
    dispatch("GUILD_UPDATE", {"id": "1", "system_channel_flags": 8})
    assert not shows("message", N, "doggo", "5"), "that server wants no greetings"
    print("GreetStickerPicker ok")


if __name__ == "__main__":
    test_parity_greet_sticker_picker()
