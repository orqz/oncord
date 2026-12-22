# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import temp_xdg  # noqa: E402

XDG = temp_xdg()  # before the plugins load, so their native-*.txt go here
from parity_common import ME, P, dispatch, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_server_list_indicators():
    N = "ServerListIndicators"
    pl = P[N]
    assert pl.DESCRIPTION
    turn_on(N)
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [{"id": "1"}, {"id": "2"}],
            "relationships": [{"id": "10", "type": 1}, {"id": "11", "type": 1}, {"id": "12", "type": 2}],
            "merged_presences": {
                "friends": [{"user_id": "10", "status": "online"}, {"user_id": "12", "status": "online"}]
            },
        },
    )
    assert oncord.plugin_command(N, "") == "1 online"
    dispatch("PRESENCE_UPDATE", {"user": {"id": "11"}, "status": "dnd"})
    dispatch("PRESENCE_UPDATE", {"user": {"id": "10"}, "status": "online", "guild_id": "1"})  # server presence: ignored
    assert oncord.plugin_command(N, "") == "2 online"
    dispatch("RELATIONSHIP_REMOVE", {"id": "11", "type": 1})
    assert oncord.plugin_command(N, "") == "1 online"
    set_setting(N, "mode", "3")
    dispatch("GUILD_CREATE", {"id": "3"})
    dispatch("GUILD_DELETE", {"id": "1", "unavailable": True})
    dispatch("GUILD_DELETE", {"id": "2"})
    assert oncord.plugin_command(N, "") == "1 online\n2 servers"
    set_setting(N, "mode", "Servers")
    assert oncord.plugin_command(N, "") == "2 servers"
    f = XDG / "oncord" / "native-server-list-indicators.txt"
    assert "@text\t2 servers" in f.read_text(encoding="utf-8")
    set_setting(N, "mode", "3")
    dispatch("GUILD_CREATE", {"id": "4"})
    assert "@text\t1 online · 3 servers" in f.read_text(encoding="utf-8")
    assert pl.NATIVE is True and pl.RESTART_NEEDED is False
    print("ServerListIndicators ok")


if __name__ == "__main__":
    test_parity_server_list_indicators()
