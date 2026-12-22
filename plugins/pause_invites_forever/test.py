# SPDX-License-Identifier: GPL-3.0-or-later
"""PauseInvitesForever's server menu: it changes the server on a click, and only when needed. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, menu, turn_on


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

    assert menu("server", N, "pause", "5") == "Invites to Home are paused until you turn them back on."
    assert calls[-1] == ("PATCH", "/guilds/5", {"features": ["COMMUNITY", pl.FEATURE]})
    n = len(calls)
    assert menu("server", N, "pause", "5") == "Invites to Home are already paused."
    assert [c[0] for c in calls[n:]] == ["GET"], "nothing to change"
    assert menu("server", N, "resume", "5") == "Invites to Home are open again." and server["features"] == ["COMMUNITY"]
    assert menu("server", N, "pause", "6") == "You need Manage Server in Theirs for that."
    print("PauseInvitesForever ok")


if __name__ == "__main__":
    test_pause_invites_forever()
