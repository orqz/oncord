# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from datetime import datetime

from parity_common import ME, P, dispatch, menu, shows, turn_on

import oncord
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

    def cmd(a):
        return oncord.plugin_command("FriendInvites", a)

    INV = {"code": "abc", "uses": 2, "max_uses": 5, "expires_at": "2026-12-25T00:00:00+00:00"}
    T = 1798156800  # 2026-12-25T00:00:00Z
    replies["POST"] = (200, INV)
    assert cmd("create") == f"discord.gg/abc · runs out <t:{T}:R> · up to 5 uses"
    assert calls[-1] == ("POST", "/users/@me/invites", {})
    assert cmd("new").startswith("discord.gg/abc")
    replies["POST"] = (200, dict(INV, expires_at="2026-12-25T00:00:00.000Z"))
    assert f"<t:{T}:R>" in cmd("create")

    replies["GET"] = (200, [INV, dict(INV, code="xyz", uses=0, max_uses=0)])
    assert cmd("list") == (
        f"_discord.gg/abc_ · runs out <t:{T}:R> · used 2 of 5\n_discord.gg/xyz_ · runs out <t:{T}:R> · used 0 of 0"
    )
    assert calls[-1] == ("GET", "/users/@me/invites", None)
    assert cmd("view") == cmd("list")
    replies["GET"] = (200, [])
    assert cmd("list") == "No friend invite links are open right now."

    replies["DELETE"] = (204, None)
    assert cmd("revoke") == "Every friend invite link is cancelled now."
    assert calls[-1] == ("DELETE", "/users/@me/invites", None)
    assert cmd("revoke friend invites") is None
    replies["DELETE"] = (0, None)
    assert "Couldn't" in cmd("revoke")
    assert cmd("something else") is None

    # your own menu, and nobody else's: make a link and copy it, or cancel them all
    N, got = "FriendInvites", []
    fi.copy_text = lambda t: got.append(t) or True
    dispatch("MESSAGE_CREATE", {"id": "1", "channel_id": "2", "content": "x", "author": {"id": "7"}})
    ids = [i for p, _a, m, i in menu_when_lines() if p == N]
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
    replies["POST"] = (200, {"code": "xyz", "max_uses": 0, "expires_at": None})
    assert menu("user", N, "make", ME) == "Copied a new friend invite link."
    fi.copy_text = lambda t: False
    assert "https://discord.gg/xyz" in menu("user", N, "make", ME)
    replies["POST"] = (429, None)
    assert menu("user", N, "make", ME) == "Couldn't make a friend invite link (429)." and len(got) == 2
    replies["DELETE"] = (204, None)
    assert menu("user", N, "cancel", ME) == "Every friend invite link is cancelled now."
    assert calls[-1] == ("DELETE", "/users/@me/invites", None)
    turn_on()
    print("FriendInvites parity ok")


if __name__ == "__main__":
    test_parity_friend_invites()
