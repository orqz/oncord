# SPDX-License-Identifier: GPL-3.0-or-later
"""TypingIndicator: who types where, and the filters. No network."""

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, send, set_setting, turn_on  # noqa: E402


def test_parity_typing_indicator():
    N = "TypingIndicator"
    pl = P[N]
    assert pl.DESCRIPTION
    turn_on(N)
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "relationships": [{"id": "66", "type": 2}],
            "user_guild_settings": {
                "entries": [
                    {"guild_id": "9", "muted": True, "channel_overrides": []},
                    {"guild_id": "1", "channel_overrides": [{"channel_id": "30", "muted": True}]},
                ]
            },
        },
    )

    def ts(cid, uid, gid="1", name=None):
        d = {"channel_id": cid, "user_id": uid, "guild_id": gid, "timestamp": int(time.time())}
        if name:
            d["member"] = {"nick": name, "user": {"id": uid, "username": name.lower()}}
        assert dispatch("TYPING_START", d) is d

    ts("10", "1", name="Ann")
    ts("10", "2", name="Ben")
    ts("10", ME)  # you
    ts("20", "66", name="Blocked")
    ts("30", "3", name="Mute")  # muted channel
    ts("40", "4", gid="9", name="MutedServer")

    def marked():
        return pl.marked(time.time())

    assert marked() == {"10": 2}
    set_setting(N, "includeBlockedUsers", True)
    set_setting(N, "includeMutedChannels", True)
    assert marked() == {"10": 2, "20": 1, "30": 1, "40": 1}
    dispatch("MESSAGE_CREATE", {"id": "5", "channel_id": "10", "author": {"id": "1"}})
    assert marked()["10"] == 1
    send("GET", "/api/v9/channels/10/messages?limit=50")
    set_setting(N, "includeCurrentChannel", False)
    assert "10" not in marked()
    for k in list(pl.typing):
        pl.typing[k] = (time.time() - 1,) + pl.typing[k][1:]
    assert marked() == {}
    print("TypingIndicator ok")


if __name__ == "__main__":
    test_parity_typing_indicator()
