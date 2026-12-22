# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi  # noqa: E402

from parity_common import ME, P, dispatch, menu, turn_on  # noqa: E402

import oncord  # noqa: E402
from plugin_commands import plugin_command  # noqa: E402


def test_parity_member_count():
    N = "MemberCount"
    mc = P[N]
    assert mc.DESCRIPTION
    assert mc.ENABLED_BY_DEFAULT is False
    turn_on(N)
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [{"id": "5", "properties": {"name": "No Matter What"}}, {"id": "6", "name": "No Other"}],
        },
    )
    asked = []
    mc.api = FakeApi(
        {
            "/guilds/5*": (
                200,
                {
                    "id": "5",
                    "name": "No Matter What",
                    "approximate_member_count": 12345,
                    "approximate_presence_count": 678,
                },
            )
        },
        asked,
        record=METHOD_PATH,
        miss=(403, {"message": "Missing Access"}),
        fresh=True,
    )

    def cmd(a):
        return oncord.plugin_command(N, a)

    out = cmd("no matter what")
    assert asked[-1] == ("GET", "/guilds/5?with_counts=true") and out == "No Matter What: 678 online, 12,345 members", (
        out
    )
    assert cmd("5") == out
    assert cmd("no").startswith("Which one?")
    assert cmd("nope") == "No server called that."
    assert "403" in cmd("6")
    assert cmd("").startswith("Use:")
    dispatch("GUILD_DELETE", {"id": "6"})
    assert cmd("no other") == "No server called that."
    assert plugin_command("MemberCount", "no matter what") == out

    assert menu("server", N, "count", "5") == "No Matter What: 678 online, 12,345 members"
    print("MemberCount ok")


if __name__ == "__main__":
    test_parity_member_count()
