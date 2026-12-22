# SPDX-License-Identifier: GPL-3.0-or-later
"""MutedServersActivityBadge: the switch, and that Discord's traffic isn't touched."""

import copy
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, dispatch, turn_on  # noqa: E402


def test_parity_muted_servers_activity_badge():
    N = "MutedServersActivityBadge"
    m = P[N]
    turn_on(N)
    assert m.DESCRIPTION
    assert m.NATIVE is True and m.RESTART_NEEDED is True and m.ENABLED_BY_DEFAULT is False
    for hook in ("on_dispatch", "on_request", "on_response", "on_command"):
        assert not hasattr(m, hook), hook
    ev = {"guild_id": "1", "channel_id": "2", "user_id": "3", "self_mute": False}
    assert dispatch("VOICE_STATE_UPDATE", copy.deepcopy(ev)) == ev
    print("MutedServersActivityBadge parity ok")


if __name__ == "__main__":
    test_parity_muted_servers_activity_badge()
