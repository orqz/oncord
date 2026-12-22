# SPDX-License-Identifier: GPL-3.0-or-later
"""SilentTyping, compared with what Vencord's silentTyping does."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, send, set_setting, turn_on

import oncord
from plugin_commands import plugin_command  # noqa: E402


def test_parity_silent_typing():
    stp = P["SilentTyping"]
    turn_on("SilentTyping")
    s = stp.SETTINGS.store
    assert (s.showIcon, s.contextMenu, s.isEnabled, s.showTypingIn) == (False, True, True, "")
    assert stp.DESCRIPTION
    T = "/api/v9/channels/9/typing"
    f, _ = send("POST", T)
    assert f.response is not None and f.response.status_code == 204
    set_setting("SilentTyping", "showTypingIn", "8, 9")
    f, _ = send("POST", T)
    assert f.response is None, "showTypingIn channel: typing goes through"
    f, _ = send("POST", "/api/v9/channels/90/typing")
    assert f.response is not None
    set_setting("SilentTyping", "showTypingIn", "")

    assert plugin_command("SilentTyping", "silenttype") == "Typing shows again."
    assert s.isEnabled is False
    f, _ = send("POST", T)
    assert f.response is None, "isEnabled off: typing goes through"
    assert plugin_command("SilentTyping", "silenttype true") == "Typing is hidden now."
    assert plugin_command("SilentTyping", "silenttype true") == "Typing is hidden now."
    assert plugin_command("SilentTyping", "off") == "Typing shows again."
    assert plugin_command("SilentTyping", "toggle") == "Typing is hidden now."
    assert "Use" in plugin_command("SilentTyping", "blah")
    assert oncord.is_enabled(stp, oncord.settings()), "commands must not toggle the plugin"
    f, _ = send("POST", T)
    assert f.response.status_code == 204
    print("SilentTyping parity ok")


if __name__ == "__main__":
    test_parity_silent_typing()
