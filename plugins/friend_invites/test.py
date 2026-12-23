# SPDX-License-Identifier: GPL-3.0-or-later
"""FriendInvites: the entries in your own menu. api() is faked."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from datetime import datetime

from parity_common import ME, P, menu, shows, turn_on

import account
import gateway
from menus import menu_when_lines


def test_parity_friend_invites():
    fi = P["FriendInvites"]
    assert fi.DESCRIPTION
    calls = []
    replies = {}

    def fake_api(method, path, body=None, timeout=10):
        calls.append((method, path, body))
        return replies[method]

    fi.api = fake_api
    turn_on("FriendInvites")

    INV = {"code": "abc", "uses": 2, "max_uses": 5, "expires_at": "2026-12-25T00:00:00+00:00"}
    T = 1798156800  # 2026-12-25T00:00:00Z

    # your own menu, and nobody else's: make a link and copy it, or cancel them all
    N, got = "FriendInvites", []
    fi.copy_text = lambda t: got.append(t) or True
    # known from the start, so they are there the moment the plugin is switched on
    turn_on()
    account.me["id"] = "41"
    for uid in ("41", ME):  # another account signs in
        gateway._on_ready({"user": {"id": uid}})
    ids = [i for p, _a, m, i in menu_when_lines() if p == N]
    turn_on(N)
    assert ids == [ME] * 3 and shows("user", N, "make", ME) and not shows("user", N, "cancel", "7"), ids
    calls.clear()
    replies["POST"] = (200, INV)
    out = menu("user", N, "make", ME)
    when = datetime.fromtimestamp(T)
    assert (
        out
        == f"Copied a new friend invite link. It runs out on {when.day} {when.strftime('%b at %H:%M')}, or after 5 uses."
    ), out
    assert got == ["https://discord.gg/abc"] and calls == [("POST", "/users/@me/invites", {})]
    replies["POST"] = (200, dict(INV, expires_at="2026-12-25T00:00:00.000Z", max_uses=1))
    assert menu("user", N, "make", ME).endswith(f"{when.strftime('%b at %H:%M')}, or after 1 use.")
    replies["POST"] = (200, {"code": "xyz", "max_uses": 0, "expires_at": None})
    assert menu("user", N, "make", ME) == "Copied a new friend invite link."
    fi.copy_text = lambda t: False
    assert "https://discord.gg/xyz" in menu("user", N, "make", ME)
    replies["POST"] = (429, None)
    assert menu("user", N, "make", ME) == "Couldn't make a friend invite link (429)." and len(got) == 3

    # the list: a dialog, or a notice where none can be drawn
    shown = []
    fi.dialogs.show = lambda *a, **k: shown.append((a, k)) or True
    replies["GET"] = (200, [INV, {"code": "def", "uses": 1, "max_uses": 0, "expires_at": None}, {"uses": 1}])
    assert not menu("user", N, "view", ME) and calls[-1] == ("GET", "/users/@me/invites", None)
    (_args, look) = shown[0]
    until = f"{when.day} {when.strftime('%b at %H:%M')}"
    assert look["fields"] == [
        ("discord.gg/abc", f"Used 2 of 5 times, runs out on {until}"),
        ("discord.gg/def", "Used 1 time"),
    ], look
    assert look["buttons"][0] == ("Copy discord.gg/abc", "copy https://discord.gg/abc")
    copied = []
    fi.copy_text = lambda t: copied.append(t) or True
    fi.notify = lambda t: copied.append(t)
    fi.on_command("copy https://discord.gg/abc")
    assert copied == ["https://discord.gg/abc", "Copied: https://discord.gg/abc"]
    fi.dialogs.show = lambda *a, **k: False
    assert menu("user", N, "view", ME).endswith("discord.gg/def: Used 1 time")
    replies["GET"] = (200, [])
    assert menu("user", N, "view", ME) == "You have no friend invite links."
    replies["GET"] = (500, None)
    assert menu("user", N, "view", ME) == "Couldn't read your friend invite links (500)."

    replies["DELETE"] = (204, None)
    assert menu("user", N, "cancel", ME) == "Every friend invite link is cancelled now."
    assert calls[-1] == ("DELETE", "/users/@me/invites", None)
    replies["DELETE"] = (0, None)
    assert menu("user", N, "cancel", ME) == "Couldn't revoke them (0)."
    turn_on()
    print("FriendInvites parity ok")


if __name__ == "__main__":
    test_parity_friend_invites()
