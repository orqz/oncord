# SPDX-License-Identifier: GPL-3.0-or-later
"""UnsuppressEmbeds, with no network (api faked)."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, menu, shows, turn_on


def test_parity_unsuppress_embeds():
    ue = P["UnsuppressEmbeds"]
    turn_on("UnsuppressEmbeds")
    assert ue.DESCRIPTION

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

    def toggle(mid):
        return menu("message", "UnsuppressEmbeds", "toggle", "11", mid)

    # quiet when it worked
    assert toggle("22") is None and asked[-1] == ("PATCH", "/channels/11/messages/22", {"flags": 1 << 12}), asked[-1]
    assert asked[-2][:2] == ("GET", "/channels/11/messages?limit=1&around=22")
    assert toggle("23") is None and msgs["23"]["flags"] == 4
    assert toggle("23") is None and msgs["23"]["flags"] == 0
    assert "no embeds" in toggle("25") and asked[-1][0] == "GET"
    out = toggle("24")  # someone else's: Discord decides
    assert asked[-1][0] == "PATCH" and "won't let you" in out and msgs["24"]["flags"] == 4, out
    assert "Couldn't find" in toggle("99")
    for m in msgs.values():
        dispatch("MESSAGE_CREATE", {"channel_id": "11", "content": "x", **m})
    # in the menu itself where Discord lets you, else under oncord
    assert [m for m in msgs if shows("message", "UnsuppressEmbeds", "own", m)] == ["23"]
    assert [m for m in msgs if shows("message", "UnsuppressEmbeds", "toggle", m)] == ["24"]
    dispatch("READY", {"user": {"id": ME}, "guilds": []})
    dispatch("GUILD_CREATE", {"id": "5", "owner_id": ME, "channels": [{"id": "12", "type": 0}], "roles": []})
    dispatch("MESSAGE_CREATE", {**msgs["24"], "id": "26", "channel_id": "12", "content": "x"})
    assert shows("message", "UnsuppressEmbeds", "own", "26"), "your server"
    print("UnsuppressEmbeds ok")


if __name__ == "__main__":
    test_parity_unsuppress_embeds()
