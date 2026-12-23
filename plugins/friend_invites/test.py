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
    assert ids == [ME, ME] and shows("user", N, "make", ME) and not shows("user", N, "cancel", "7"), ids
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
    replies["DELETE"] = (204, None)
    assert menu("user", N, "cancel", ME) == "Every friend invite link is cancelled now."
    assert calls[-1] == ("DELETE", "/users/@me/invites", None)
    replies["DELETE"] = (0, None)
    assert menu("user", N, "cancel", ME) == "Couldn't revoke them (0)."
    turn_on()
    print("FriendInvites parity ok")


if __name__ == "__main__":
    test_parity_friend_invites()
