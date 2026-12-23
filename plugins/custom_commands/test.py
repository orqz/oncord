# SPDX-License-Identifier: GPL-3.0-or-later
"""CustomCommands: the messages from the setting and saved ones, and how they are filled in. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, send, sent, set_setting, turn_on  # noqa: E402

import oncord_api  # noqa: E402


def test_parity_custom_commands():
    N = "CustomCommands"
    cc = P[N]
    assert cc.DESCRIPTION
    assert cc.RESTART_NEEDED is False
    MSG = "/api/v9/channels/9/messages"

    assert cc.blanks("hi {{who}} {{ Mood = happy }} {{who}} {{}} {{ }}") == {"who": None, "mood": "happy"}
    # a default may hold a "=", and counts for the same name elsewhere unless that has its own
    assert cc.fill("{{a=x=1}} {{A}} {{a=y}} {{b}} {{ }}", {}) == "x=1 x=1 y {{b}} {{ }}"
    assert cc.fill("{{a=x}} {{A}} {{a=y}} {{b=}}!", {"a": "z"}) == "z z z !"

    turn_on()
    _, b = send("POST", MSG, {"content": "/greet"})
    assert b["content"] == "/greet"

    turn_on(N)

    def save_tag(name, message):
        """As older versions saved them."""
        oncord_api.save_config(N, {"tagsList": {name: {"name": name, "message": message}}})

    save_tag("greet", "Hello {{who}}, you seem {{mood=fine}}.\\nBye")

    # /tag with arguments
    _, b = send("POST", MSG, {"content": "/greet who=Ven"})
    assert b["content"] == "Hello Ven, you seem fine.\nBye", b
    _, b = send("POST", MSG, {"content": "/greet who=Ven; mood=happy", "nonce": "1"})
    assert b == {"content": "Hello Ven, you seem happy.\nBye", "nonce": "1"}, b
    _, b = send("POST", MSG, {"content": "/greet"})
    assert b["content"] == "Hello {{who}}, you seem fine.\nBye"
    _, b = send("POST", MSG, {"content": "/GREET Ven"})  # one required arg: the whole rest
    assert b["content"] == "Hello Ven, you seem fine.\nBye", b
    # the dot form
    _, b = send("POST", MSG, {"content": ".greet who=Ven"})
    assert b["content"] == "Hello Ven, you seem fine.\nBye", b
    _, b = send("POST", MSG, {"content": ".greet Ven"})
    assert b["content"] == "Hello Ven, you seem fine.\nBye", b
    for other in ("/greets", "greet", "hi /greet", "/track", ".greets", ".hi there", "...", ". greet", "..greet"):
        _, b = send("POST", MSG, {"content": other})
        assert b["content"] == other, other
    _, b = send("PATCH", MSG + "/5", {"content": "/greet"})  # edits aren't touched
    assert b["content"] == "/greet"

    # ephemeral: answered locally, nothing reaches Discord
    n = len(sent)
    f, _ = send("POST", MSG, {"content": "/greet who=me; ephemeral=true", "nonce": "77"})
    assert f.response is not None and f.response.status_code == 200
    ev, msg = sent[n]
    assert ev == "MESSAGE_CREATE" and msg["channel_id"] == "9" and msg["flags"] == 64 and msg["nonce"] == "77"
    assert msg["content"] == "Hello me, you seem fine.\nBye"

    # the Messages setting: "name = message" parts, others passed over; it wins over a stored tag
    save_tag("hi", "stored")
    assert send("POST", MSG, {"content": ".hi"})[1]["content"] == "stored"
    assert send("POST", MSG, {"content": "/greet who=Ven"})[1]["content"] == "/greet who=Ven"
    set_setting(N, "messages", "hi = Hello all; bye=See you, {{who=friend}}; nonsense ;two words = no")
    for typed, out in (
        (".hi", "Hello all"),
        (".bye", "See you, friend"),
        (".bye Ann", "See you, Ann"),
        (".nonsense", ".nonsense"),
        (".two", ".two"),
    ):
        assert send("POST", MSG, {"content": typed})[1]["content"] == out, typed
    print("CustomCommands ok")


if __name__ == "__main__":
    test_parity_custom_commands()
