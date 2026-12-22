# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, send, set_setting, turn_on

from plugin_commands import plugin_command  # noqa: E402


def test_parity_silent_messages():
    sm = P["SilentMessages"]
    turn_on("SilentMessages")
    assert sm.SETTINGS.store.persistState is True and sm.SETTINGS.store.autoDisable is False
    A, B = "/api/v9/channels/9/messages", "/api/v9/channels/10/messages"

    def silent(b):
        return bool((b.get("flags") or 0) & 4096)

    _, b = send("POST", A, {"content": "hi"})
    assert not silent(b), "the toggle starts off"
    set_setting("SilentMessages", "silent", True)
    for channel in (A, B, A):
        assert silent(send("POST", channel, {"content": "shh"})[1])
    set_setting("SilentMessages", "silent", False)
    assert not silent(send("POST", A, {"content": "loud"})[1])
    # Vencord's button: off again after one message, or in another channel
    set_setting("SilentMessages", "autoDisable", True)
    set_setting("SilentMessages", "persistState", False)
    assert "silently" in plugin_command("SilentMessages", "on")
    assert sm.SETTINGS.store.silent
    _, b = send("POST", A, {"content": "shh"})
    assert silent(b) and b["content"] == "shh"
    _, b = send("POST", A, {"content": "loud"})
    assert not silent(b), "autoDisable: off after one message"
    _, b = send("PATCH", A + "/5", {"content": "edit"})
    assert not silent(b)

    # autoDisable off: stays on in the same channel
    set_setting("SilentMessages", "autoDisable", False)
    plugin_command("SilentMessages", "on")
    assert silent(send("POST", A, {"content": "1"})[1]) and silent(send("POST", A, {"content": "2"})[1])
    # persistState off: another channel resets it
    _, b = send("POST", B, {"content": "elsewhere"})
    assert not silent(b) and not sm.SETTINGS.store.silent
    # persistState on: follows you
    set_setting("SilentMessages", "persistState", True)
    plugin_command("SilentMessages", "on")
    assert silent(send("POST", A, {"content": "1"})[1]) and silent(send("POST", B, {"content": "2"})[1])
    assert "as usual" in plugin_command("SilentMessages", "off")
    assert not silent(send("POST", A, {"content": "3"})[1])
    assert "silently" in plugin_command("SilentMessages", "toggle") and sm.SETTINGS.store.silent
    assert "silently" in plugin_command("SilentMessages", "status")
    plugin_command("SilentMessages", "off")
    assert "Use" in plugin_command("SilentMessages", "blah")
    import oncord

    assert oncord.is_enabled(sm, oncord.settings()), "commands must not toggle the plugin"
    # flag already set is kept
    plugin_command("SilentMessages", "on")
    assert send("POST", A, {"content": "x", "flags": 4096 | 4})[1]["flags"] == 4096 | 4
    print("SilentMessages parity ok")


if __name__ == "__main__":
    test_parity_silent_messages()
