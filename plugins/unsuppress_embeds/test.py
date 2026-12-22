# SPDX-License-Identifier: GPL-3.0-or-later
"""UnsuppressEmbeds, with no network (api faked)."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, menu, shows, turn_on

import oncord


def test_parity_unsuppress_embeds():
    ue = P["UnsuppressEmbeds"]
    turn_on("UnsuppressEmbeds")
    assert ue.DESCRIPTION and ue.ENABLED_BY_DEFAULT is False

    msgs = {
        "22": {"id": "22", "flags": 4 | 1 << 12, "author": {"id": ME}, "embeds": []},
        "23": {"id": "23", "flags": 0, "author": {"id": ME}, "embeds": [{"type": "link"}]},
        "24": {"id": "24", "flags": 4, "author": {"id": "9"}, "embeds": []},
        "25": {"id": "25", "flags": 0, "author": {"id": ME}, "embeds": []},
    }
    asked = []

    def fake(method, path, body=None, timeout=10):
        asked.append((method, path, body))
        if method == "GET":
            mid = path.rsplit("=", 1)[1]
            return (200, [dict(msgs[mid])]) if mid in msgs else (200, [{"id": "1"}])
        mid = path.rsplit("/", 1)[1]
        if msgs[mid]["author"]["id"] != ME:
            return 403, {"message": "Missing Permissions", "code": 50013}
        msgs[mid]["flags"] = body["flags"]
        return 200, dict(msgs[mid])

    ue.api = fake

    def cmd(a):
        return oncord.plugin_command("UnsuppressEmbeds", a)

    out = cmd("https://discord.com/channels/5/11/22")
    assert out == "Embeds unsuppressed." and asked[-1] == ("PATCH", "/channels/11/messages/22", {"flags": 1 << 12}), (
        out,
        asked[-1],
    )
    assert asked[-2][:2] == ("GET", "/channels/11/messages?limit=1&around=22")
    assert "aren't suppressed" in cmd("https://canary.discord.com/channels/@me/11/22")
    assert cmd("suppress https://discord.com/channels/5/11/23") == "Embeds suppressed." and msgs["23"]["flags"] == 4
    assert "no embeds" in cmd("suppress https://discord.com/channels/5/11/25")
    out = cmd("https://discord.com/channels/5/11/24")  # someone else's: Discord decides
    assert asked[-1][0] == "PATCH" and "won't let you" in out and msgs["24"]["flags"] == 4, out
    assert "Couldn't find" in cmd("https://discord.com/channels/5/11/99")
    assert cmd("") is None and "Use:" in cmd("nonsense")

    msgs["23"].update(flags=0)
    assert menu("message", "UnsuppressEmbeds", "toggle", "11", "23") is None and msgs["23"]["flags"] == 4
    assert menu("message", "UnsuppressEmbeds", "toggle", "11", "23") is None and msgs["23"]["flags"] == 0
    assert "won't let you" in menu("message", "UnsuppressEmbeds", "toggle", "11", "24")
    assert "no embeds" in menu("message", "UnsuppressEmbeds", "toggle", "11", "25")
    for m in msgs.values():
        dispatch("MESSAGE_CREATE", {"channel_id": "11", "content": "x", **m})
    assert [m for m in msgs if shows("message", "UnsuppressEmbeds", "toggle", m)] == ["23", "24"]
    print("UnsuppressEmbeds ok")


if __name__ == "__main__":
    test_parity_unsuppress_embeds()
