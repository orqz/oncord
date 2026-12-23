# SPDX-License-Identifier: GPL-3.0-or-later
"""SilentMessages: when the switch goes off by itself, and when it stays on."""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, oncord, send, set_setting, turn_on


def test_parity_silent_messages():
    sm = P["SilentMessages"]
    turn_on("SilentMessages")
    assert sm.SETTINGS.store.persistState is True and sm.SETTINGS.store.autoDisable is True
    A, B = "/api/v9/channels/9/messages", "/api/v9/channels/10/messages"

    def silent(b):
        return bool((b.get("flags") or 0) & 4096)

    _, b = send("POST", A, {"content": "hi"})
    assert not silent(b), "the toggle starts off"
    for channel in (A, B):  # one message in any channel, each time it's switched on
        set_setting("SilentMessages", "silent", True)
        assert silent(send("POST", channel, {"content": "shh"})[1])
        assert not silent(send("POST", channel, {"content": "loud"})[1])
    # set to stay on: it does
    set_setting("SilentMessages", "autoDisable", False)
    set_setting("SilentMessages", "silent", True)
    for channel in (A, B, A):
        assert silent(send("POST", channel, {"content": "shh"})[1])
    set_setting("SilentMessages", "silent", False)
    assert not silent(send("POST", A, {"content": "loud"})[1])
    # switched on in an older oncord, where it stayed on: it still does
    old = {"plugins": {"SilentMessages": True}, "config": {"SilentMessages": {"silent": True}}}
    oncord.CONFIG.write_text(json.dumps(old))
    for channel in (A, B, A):
        assert silent(send("POST", channel, {"content": "shh"})[1])
    assert sm.SETTINGS.store.autoDisable is False, "and the page says so"
    # Vencord's button: off again after one message, or in another channel
    set_setting("SilentMessages", "autoDisable", True)
    set_setting("SilentMessages", "persistState", False)
    set_setting("SilentMessages", "silent", True)
    _, b = send("POST", A, {"content": "shh"})
    assert silent(b) and b["content"] == "shh"
    _, b = send("POST", A, {"content": "loud"})
    assert not silent(b), "autoDisable: off after one message"
    _, b = send("PATCH", A + "/5", {"content": "edit"})
    assert not silent(b)

    # autoDisable off: stays on in the same channel
    set_setting("SilentMessages", "autoDisable", False)
    set_setting("SilentMessages", "silent", True)
    assert silent(send("POST", A, {"content": "1"})[1]) and silent(send("POST", A, {"content": "2"})[1])
    # persistState off: another channel resets it
    _, b = send("POST", B, {"content": "elsewhere"})
    assert not silent(b) and not sm.SETTINGS.store.silent
    # persistState on: follows you
    set_setting("SilentMessages", "persistState", True)
    set_setting("SilentMessages", "silent", True)
    assert silent(send("POST", A, {"content": "1"})[1]) and silent(send("POST", B, {"content": "2"})[1])
    # flag already set is kept
    assert send("POST", A, {"content": "x", "flags": 4096 | 4})[1]["flags"] == 4096 | 4
    print("SilentMessages parity ok")


def test_sent_again():
    """No answer came, so Phoenix sends the same message again: the switch is off by then, the message still silent."""
    A = "/api/v9/channels/9/messages"
    set_setting("SilentMessages", "autoDisable", True)
    set_setting("SilentMessages", "silent", True)
    for _ in range(2):
        assert send("POST", A, {"content": "shh", "nonce": "77"})[1]["flags"] & 4096
    assert not (send("POST", A, {"content": "loud", "nonce": "78"})[1].get("flags") or 0) & 4096


def test_chat_bar_button():
    p = P["SilentMessages"]
    assert p.NATIVE and p.PARTLY_NATIVE
    for args, want in (("on", True), ("off", False), ("", False), ("on", True)):
        p.on_command(args)
        assert p.SETTINGS.store.silent is want, args


if __name__ == "__main__":
    test_parity_silent_messages()
    test_sent_again()
    test_chat_bar_button()
