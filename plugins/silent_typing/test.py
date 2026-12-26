# SPDX-License-Identifier: GPL-3.0-or-later
"""SilentTyping, compared with what Vencord's silentTyping does."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, send, set_setting, turn_on


def test_parity_silent_typing():
    stp = P["SilentTyping"]
    turn_on("SilentTyping")
    s = stp.SETTINGS.store
    assert (s.isEnabled, s.showTypingIn) == (True, "")
    T = "/api/v9/channels/9/typing"
    f, _ = send("POST", T)
    assert f.response is not None and f.response.status_code == 204
    set_setting("SilentTyping", "showTypingIn", "8, 9")
    f, _ = send("POST", T)
    assert f.response is None, "showTypingIn channel: typing goes through"
    f, _ = send("POST", "/api/v9/channels/90/typing")
    assert f.response is not None
    set_setting("SilentTyping", "showTypingIn", "")

    set_setting("SilentTyping", "isEnabled", False)
    f, _ = send("POST", T)
    assert f.response is None, "isEnabled off: typing goes through"
    set_setting("SilentTyping", "isEnabled", True)
    f, _ = send("POST", T)
    assert f.response.status_code == 204
    print("SilentTyping parity ok")


def test_chat_bar_button():
    p = P["SilentTyping"]
    for args, want in (("on", True), ("off", False), ("", False), ("on", True)):
        p.on_command(args)
        assert p.SETTINGS.store.isEnabled is want, args


def test_command():
    p = P["SilentTyping"]
    (command,) = p.slash_commands()
    for values, want in (({"value": False}, False), ({}, True), ({}, False), ({"value": True}, True)):
        assert command.run("9", values) and p.SETTINGS.store.isEnabled is want, values


if __name__ == "__main__":
    test_parity_silent_typing()
    test_chat_bar_button()
    test_command()
