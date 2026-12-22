# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, answer, dispatch, set_setting, turn_on  # noqa: E402

import oncord
import oncord_api  # noqa: E402


def test_parity_view_icons():
    calls = []

    N = "ViewIcons"
    pl = P[N]
    assert pl.DESCRIPTION
    turn_on(N)
    oncord_api.api = pl.api = FakeApi(
        {
            ("GET", "/users/500/profile"): (
                200,
                {"user": {"id": "500", "username": "far", "avatar": None, "discriminator": "0"}},
            ),
            ("GET", "/guilds/9"): (200, {"id": "9", "name": "Nine", "icon": "ic9", "banner": None}),
        },
        calls,
    )
    dispatch(
        "MESSAGE_CREATE",
        {
            "id": "1",
            "channel_id": "2",
            "guild_id": "3",
            "author": {"id": "100", "username": "bob", "avatar": "a_anim", "banner": "bn"},
            "member": {"nick": "B", "avatar": "srv", "joined_at": "x"},
        },
    )
    answer(
        "/api/v9/users/100/profile",
        {
            "user": {"id": "100", "username": "bob", "avatar": "a_anim"},
            "user_profile": {"banner": "b2"},
            "guild_member": {"avatar": "gav"},
            "guild_member_profile": {"guild_id": "3", "banner": "gbn"},
        },
    )
    out = oncord.plugin_command(N, "user <@100>")
    assert "https://cdn.discordapp.com/avatars/100/a_anim.webp?size=1024&animated=true" in out, out
    assert "https://cdn.discordapp.com/banners/100/b2.webp?size=1024" in out
    assert "guilds/3/users/100/avatars/gav.webp" in out and "guilds/3/users/100/banners/gbn.webp" in out
    set_setting(N, "format", "png")
    set_setting(N, "imgSize", "4096")
    out = oncord.plugin_command(N, "user 100")
    assert "banners/100/b2.png?size=4096" in out
    out = oncord.plugin_command(N, "user 500")  # not seen: asked of Discord
    assert "embed/avatars/" in out and calls[-1][1] == "/users/500/profile"
    dispatch("GUILD_CREATE", {"id": "3", "properties": {"name": "Three", "icon": "a_gic", "banner": "gb"}})
    out = oncord.plugin_command(N, "server 3")
    assert "icons/3/a_gic.webp?size=4096&animated=true" in out and "banners/3/gb.png" in out, out
    assert "icons/9/ic9.png" in oncord.plugin_command(N, "server 9")
    dispatch("CHANNEL_CREATE", {"id": "70", "type": 3, "recipients": [], "icon": "gi", "name": "pals"})
    assert "channel-icons/70/gi.png" in oncord.plugin_command(N, "group 70")
    assert "Use" in oncord.plugin_command(N, "")
    print("ViewIcons ok")


if __name__ == "__main__":
    test_parity_view_icons()
