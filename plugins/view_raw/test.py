# SPDX-License-Identifier: GPL-3.0-or-later
"""ViewRaw: the menu entries put raw data on the clipboard, without private fields. No network."""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, menu, turn_on


def test_view_raw():
    N, got = "ViewRaw", []
    vr = P[N]
    turn_on(N)
    vr.copy_text = lambda t: got.append(json.loads(t)) or True
    data = {
        "/users/7/profile": {"user": {"id": "7", "email": "a@b.c"}, "badges": []},
        "/guilds/5": {"id": "5", "name": "Home"},
        "/guilds/5/roles": [{"id": "8", "name": "Mod"}],
    }
    vr.api = lambda method, path, *a, **k: (200, data[path]) if path in data else (404, None)
    vr.fetch_message = (
        lambda cid, mid: ({"id": mid, "channel_id": cid, "content": "hé"}, None)
        if mid == "22"
        else (None, "No such message.")
    )

    done = "Copied the raw data."
    assert menu("message", N, "copy", "11", "22") == done and got[-1] == {
        "id": "22",
        "channel_id": "11",
        "content": "hé",
    }
    assert menu("user", N, "copy", "7", "5") == done and got[-1] == {"user": {"id": "7"}, "badges": []}, got[-1]
    assert menu("server", N, "copy", "5") == done and got[-1]["name"] == "Home"
    assert menu("role", N, "copy", "8", "5") == done and got[-1] == {"id": "8", "name": "Mod"}
    n = len(got)
    assert menu("message", N, "copy", "11", "99") == "No such message."
    assert menu("role", N, "copy", "9", "5") == "No such role."
    assert menu("server", N, "copy", "6") == "Discord said 404." and len(got) == n
    vr.copy_text = lambda t: False
    assert menu("server", N, "copy", "5") == "Couldn't reach the clipboard."
    print("ViewRaw ok")


if __name__ == "__main__":
    test_view_raw()
