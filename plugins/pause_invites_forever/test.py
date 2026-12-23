# SPDX-License-Identifier: GPL-3.0-or-later
"""PauseInvitesForever's server menu: it changes the server on a click, and only when needed. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, menu, oncord_guilds, shows, turn_on

import menus


def test_pause_invites_forever():
    N, calls = "PauseInvitesForever", []
    pl = P[N]
    turn_on(N)
    server = {"id": "5", "name": "Home", "features": ["COMMUNITY"]}

    def api(method, path, body=None, **_k):
        calls.append((method, path, body))
        if path != "/guilds/5":
            return (200, {"id": "6", "name": "Theirs", "features": []}) if method == "GET" else (403, None)
        if method == "PATCH":
            server.update(body)
        return 200, dict(server)

    pl.api = api

    oncord_guilds.on_dispatch("GUILD_CREATE", {"id": "5", "name": "Home"})
    oncord_guilds.on_dispatch("GUILD_CREATE", {"id": "6", "name": "Theirs"})
    asked = menu("server", N, "pause", "5")
    assert asked.startswith("Pause invites to Home?") and "until you pick Allow Invites Again" in asked, asked
    assert "Yes, Pause Invites to Home" in asked
    assert calls == [("GET", "/guilds/5", None)], "not known, so it's looked up; nothing changes before the yes"
    assert menu("server", N, "pause-yes", "5") == "Invites to Home are paused until you turn them back on."
    assert calls[-1] == ("PATCH", "/guilds/5", {"features": ["COMMUNITY", pl.FEATURE]})
    menu("server", N, "resume", "5")
    menu("server", N, "pause", "5")
    server["features"] = ["COMMUNITY", pl.FEATURE]  # someone else was faster
    n = len(calls)
    assert menu("server", N, "pause-yes", "5") == "Invites to Home are already paused."
    assert [c[0] for c in calls[n:]] == ["GET"], "nothing to change"
    assert menu("server", N, "resume", "5") == "Invites to Home are open again." and server["features"] == ["COMMUNITY"]
    menu("server", N, "pause", "6")
    assert menu("server", N, "pause-yes", "6") == "You need Manage Server in Theirs for that."

    # who sees which entry: Manage Server is bit 5
    def rows(gid):
        return [a for a in ("pause", "resume") if shows("server", N, a, gid)]

    dispatch("READY", {"user": {"id": ME}, "guilds": [{"id": "7"}], "merged_members": [[{"user_id": ME, "roles": []}]]})
    everyone = {"id": "7", "permissions": "0"}
    mods = {"id": "70", "permissions": str(1 << 5)}
    dispatch("GUILD_CREATE", {"id": "7", "owner_id": "1", "features": [], "roles": [everyone, mods]})
    assert rows("7") == []
    dispatch("GUILD_MEMBER_UPDATE", {"guild_id": "7", "user": {"id": ME}, "roles": ["70"]})
    assert rows("7") == ["pause"]
    dispatch("GUILD_CREATE", {"id": "8", "owner_id": ME, "features": [], "roles": []})
    assert rows("8") == ["pause"]
    dispatch("GUILD_UPDATE", {"id": "8", "owner_id": ME, "features": [pl.FEATURE]})
    assert rows("8") == ["resume"]
    assert rows("999") == ["pause"], "not known: one entry, and Phoenix's Server Settings row decides"

    # not known, and they turn out to be paused: the click looks it up and offers the other way
    server.update(id="5", features=[pl.FEATURE])
    pl.paused.pop("5")
    n = len(calls)
    assert "already paused. Allow them again?" in menu("server", N, "pause", "5") and len(calls) == n + 1
    assert rows("5") == ["resume"]
    assert menu("server", N, "pause-yes", "5") == "Invites to Home are open again."
    assert rows("5") == ["pause"]
    for e in menus.menu_entries():
        if e[0] == N and not e[1].endswith("-yes"):
            assert e[7:] == ("manage", "by/guild-lockdown"), e
    print("PauseInvitesForever ok")


if __name__ == "__main__":
    test_pause_invites_forever()
