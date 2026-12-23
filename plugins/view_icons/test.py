# SPDX-License-Identifier: GPL-3.0-or-later
"""ViewIcons: links from collected hashes, answered when no browser opens. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, answer, dispatch, menu, set_setting, turn_on  # noqa: E402

import discord_users  # noqa: E402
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
            ("GET", "/channels/2/messages?limit=1&around=1"): (
                200,
                [{"id": "1", "author": {"id": "100", "username": "bob", "avatar": "a_anim"}}],
            ),
            ("GET", "/guilds/9"): (200, {"id": "9", "name": "Nine", "icon": "ic9", "banner": None}),
        },
        calls,
    )
    pl.open_link = lambda url: False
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
    out = menu("message", N, "avatar", "2", "1")
    assert "https://cdn.discordapp.com/avatars/100/a_anim.webp?size=1024&animated=true" in out, out
    assert "https://cdn.discordapp.com/banners/100/b2.webp?size=1024" in out
    assert "guilds/3/users/100/avatars/gav.webp" in out and "guilds/3/users/100/banners/gbn.webp" in out
    set_setting(N, "format", "png")
    set_setting(N, "imgSize", "4096")
    assert "banners/100/b2.png?size=4096" in pl.user_icons("100")
    assert "guilds/3/users/100/banners/gbn.png?size=4096" in menu("user", N, "banner", "100", "3")
    out = menu("user", N, "avatar", "500")  # not seen: asked of Discord
    assert "embed/avatars/" in out and calls[-1][1] == "/users/500/profile"
    dispatch("GUILD_CREATE", {"id": "3", "properties": {"name": "Three", "icon": "a_gic", "banner": "gb"}})
    out = menu("server", N, "icon", "3")
    assert out == "Icon of Three: https://cdn.discordapp.com/icons/3/a_gic.webp?size=4096&animated=true", out
    assert "banners/3/gb.png" in menu("server", N, "banner", "3")
    assert "icons/9/ic9.png" in menu("server", N, "icon", "9")  # not seen: asked of Discord
    assert menu("server", N, "banner", "9") == "Nine has no banner."

    # group chats and what someone wears here
    answer(
        "/api/v9/users/100/profile",
        {"user": {"id": "100", "username": "bob", "avatar_decoration_data": {"asset": "a_deco"}}},
    )
    assert "avatar-decoration-presets/a_deco.png" in menu("user", N, "decoration", "100", "3")
    assert "guilds/3/users/100/avatars/gav" in menu("user", N, "server-avatar", "100", "9"), "the one that is known"
    assert "no server avatar" in menu("user", N, "server-avatar", "500")
    dispatch("CHANNEL_CREATE", {"id": "70", "type": 3, "name": "trio", "icon": "gi"})
    dispatch("CHANNEL_UPDATE", {"id": "71", "type": 0, "name": "text", "icon": "no"})
    assert pl.group_has_icon("70") and not pl.group_has_icon("71")
    assert menu("group", N, "group-icon", "70").startswith(
        "Icon of trio: https://cdn.discordapp.com/channel-icons/70/gi."
    )

    # the dialog, when a Phoenix draws it: no browser, no text
    shown, links = [], []
    pl.dialogs.show = lambda *a, **k: shown.append((a, k)) or True
    assert not menu("server", N, "banner", "3") and shown[0][0] == (N, "Banner of Three")
    look = shown[0][1]
    assert look["height"] < 100 and look["buttons"][0] == ("Open Original", f"open {look['picture']}"), look
    pl.open_link = lambda link: links.append(link) or True
    pl.on_command(look["buttons"][0][1])
    assert links == [look["picture"]]
    pl.dialogs.show = lambda *a, **k: False

    # many people: only server pictures are kept, and not without end
    def member(uid, avatar=None):
        return {"user": {"id": str(uid), "username": "u", "banner": None}, "avatar": avatar, "joined_at": "x"}

    kept = len(pl.member_avatars)
    dispatch("GUILD_MEMBERS_CHUNK", {"guild_id": "3", "members": [member(uid) for uid in range(1000, 2000)]})
    assert len(pl.member_avatars) == kept
    pl.users.keep = pl.member_avatars.keep = 50
    dispatch("GUILD_MEMBERS_CHUNK", {"guild_id": "3", "members": [member(uid, "av") for uid in range(3000, 4000)]})
    assert len(pl.member_avatars) == 50 and len(pl.users) == 50
    newest = next(reversed(pl.member_avatars))
    dispatch("GUILD_MEMBER_UPDATE", dict(member(newest), guild_id="3"))  # took it off
    assert newest not in pl.member_avatars

    # someone changed with EditUsers: the pictures Discord has, as nobody else can open the made-up ones
    turn_on(N, "EditUsers")
    oncord_api.save_config("EditUsers", {"users": {"600": {"avatarUrl": "https://example.invalid/a.png"}}})
    bot = {"id": "600", "username": "bot", "avatar": "real", "bot": True}
    discord_users.learn(bot)
    changed = dispatch("GUILD_MEMBERS_CHUNK", {"guild_id": "3", "members": [{**member(600), "roles": [], "user": bot}]})
    made_up = changed["members"][0]["avatar"]
    assert made_up and changed["members"][0]["user"]["avatar"] == made_up
    assert not pl.has_server_avatar("600") and pl.users["600"]["avatar"] == "real"
    assert not menu("user", N, "avatar", "600", "3") and "/avatars/600/real." in links[-1], links
    print("ViewIcons ok")


if __name__ == "__main__":
    test_parity_view_icons()
