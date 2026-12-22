# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402

calls = []


import oncord_api  # noqa: E402


def test_parity_expression_manager():
    N = "ExpressionManager"
    pl = P[N]
    assert pl.DESCRIPTION
    turn_on(N)
    oncord_api._guild_names.update(at=time.monotonic() + 10**6, names={"7": "My Server", "8": "Other Server"})
    fetched = []
    pl.download = lambda url, **k: fetched.append(url) or b"PNG"
    msg = {"id": "2", "content": "<:a1:101> and <a:a2:102>", "reactions": [{"emoji": {"id": "101", "name": "a1"}}]}
    oncord_api.api = pl.api = FakeApi(
        {
            ("POST", "/guilds/7/emojis"): (201, {"id": "900", "name": "new"}),
            ("GET", "/channels/1/messages?limit=1&around=2"): (200, [msg]),
            ("PATCH", "/guilds/7/emojis/900"): (200, {"id": "900", "name": "renamed"}),
            ("DELETE", "/guilds/7/emojis/900"): (204, None),
        },
        calls,
    )
    out = oncord.plugin_command(N, "clone <:blob:555> my server cool-name")
    assert "Cloned blob" in out, out
    m, p, body = calls[-1]
    assert (
        (m, p) == ("POST", "/guilds/7/emojis")
        and body["name"] == "cool_name"
        and body["image"] == "data:image/png;base64,UE5H"
    )
    assert fetched[-1].startswith("https://cdn.discordapp.com/emojis/555.png")
    out = oncord.plugin_command(N, "clone https://discord.com/channels/@me/1/2 7")
    assert out.count("Cloned") == 2 and fetched[-1].startswith("https://cdn.discordapp.com/emojis/102.gif"), out
    assert calls[-1][2]["image"].startswith("data:image/gif;base64,") and calls[-1][2]["name"] == "a2"
    assert "Which one" in oncord.plugin_command(N, "clone <:b:5> server")
    assert oncord.plugin_command(N, "rename My Server 900 renamed!") == "Renamed to renamed."
    assert calls[-1][2] == {"name": "renamed_"}
    assert oncord.plugin_command(N, "delete 7 900") == "Deleted."
    set_setting(N, "editAndDelete", False)
    assert "switched off" in oncord.plugin_command(N, "delete 7 900")
    assert "Use" in oncord.plugin_command(N, "")
    print("ExpressionManager ok")


if __name__ == "__main__":
    test_parity_expression_manager()
