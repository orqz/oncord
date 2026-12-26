# SPDX-License-Identifier: GPL-3.0-or-later
"""ExpressionManager: the menu entry that clones a message's emojis."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import ME, P, dispatch, menu, shows, turn_on  # noqa: E402

import oncord_api  # noqa: E402


def test_parity_expression_manager():
    N = "ExpressionManager"
    pl = P[N]
    turn_on(N)
    fetched, calls = [], []
    pl.download = lambda url, **k: fetched.append(url) or b"PNG"
    msg = {"id": "2", "content": "<:a1:101> and <a:a2:102>", "reactions": [{"emoji": {"id": "101", "name": "a1"}}]}
    have = []
    oncord_api.api = pl.api = FakeApi(
        {
            ("POST", "/guilds/7/emojis"): (201, {"id": "900", "name": "new"}),
            ("GET", "/channels/1/messages?limit=1&around=2"): (200, [msg]),
            ("GET", "/channels/1"): (200, {"id": "1", "guild_id": "7"}),
            ("GET", "/channels/5"): (200, {"id": "5", "type": 1}),
            ("GET", "/guilds/7/emojis"): lambda *_: (200, [{"id": i} for i in have]),
        },
        calls,
    )
    dispatch("GUILD_CREATE", {"id": "7", "name": "Home"})

    def yes():
        return menu("message", N, "clone-yes", "1", "2")

    asked = menu("message", N, "clone", "1", "2")
    assert asked.startswith("Add a1, a2 to Home?") and "Yes, Add 2 Emojis to Home" in asked, asked
    assert not fetched and all(method == "GET" for method, _path, _body in calls), "nothing is added before the yes"
    out = yes()
    assert out == "Cloned a1 as <:new:900>\nCloned a2 as <a:new:900>", out
    first, second = (body for method, path, body in calls if (method, path) == ("POST", "/guilds/7/emojis"))
    assert first == {"name": "a1", "image": "data:image/png;base64,UE5H"}
    assert second["name"] == "a2" and second["image"].startswith("data:image/gif;base64,")
    assert fetched[0].startswith("https://cdn.discordapp.com/emojis/101.png")
    assert fetched[1].startswith("https://cdn.discordapp.com/emojis/102.gif")
    assert pl.clean_name("renamed!") == "renamed_" and pl.clean_name("x") == "x_"

    have[:] = ["101"]
    assert menu("message", N, "clone", "1", "2").startswith("Add a2 to Home?")
    assert yes() == "Cloned a2 as <a:new:900>"
    have[:] = []
    kept, msg["content"] = msg["content"], " ".join(f"<:{'long_name_' * 3}{i}:{200 + i}>" for i in range(12))
    asked = menu("message", N, "clone", "1", "2")
    named = asked.split(" to Home?")[0].count("long_name_long")
    assert 1 < named < 10 and f"({13 - named} more after that)" in asked and len(asked) <= 300, asked
    msg["content"] = kept
    assert yes().count("Cloned") == named
    have[:] = ["101", "102"]
    assert "No custom emoji there" in menu("message", N, "clone", "1", "2")
    assert menu("message", N, "clone", "5", "2") == "That message isn't in a server."
    assert menu("message", N, "clone", "1", "3") == "Couldn't read that message."

    seen = {"id": "2", "channel_id": "1", "guild_id": "7", "author": {"id": "9"}, "content": "<:a1:101>"}
    dispatch("MESSAGE_CREATE", seen)
    assert shows("message", N, "clone", "2")
    dispatch("GUILD_EMOJIS_UPDATE", {"guild_id": "7", "emojis": [{"id": "101"}]})
    assert not shows("message", N, "clone", "2")

    have[:] = []
    assert menu("emoji", N, "here", "1", "2", target="102").startswith("Add a2 to Home?")
    assert menu("emoji", N, "yes-clone-this-emoji", "1", "2", target="102") == "Cloned a2 as <a:new:900>"
    have[:] = ["101"]
    assert menu("emoji", N, "here", "1", "2", target="101") == "Home has that emoji already."
    assert "isn't in a server" in menu("emoji", N, "here", "5", "2", target="101")
    own = {"id": "8", "name": "Mine", "owner_id": ME, "roles": []}
    dispatch("READY", {"user": {"id": ME}, "guilds": [{"id": "7", "name": "Home"}, own]})
    rows = [e[2] for e in oncord_api.menu_entries() if e[0] == N and e[4] == "emoji" and not e[1].startswith("yes-")]
    assert rows == ["Into This Server", "Into Mine"], rows

    import discord_api

    discord_api._guild_names["may"] = {"7": 1 << 10}
    assert not shows("emoji", N, "here", "2") and not shows("message", N, "sticker-here", "2")
    dispatch("GUILD_EMOJIS_UPDATE", {"guild_id": "7", "emojis": []})
    assert not shows("message", N, "clone", "2")
    discord_api._guild_names["may"] = {"7": 1 << 43}
    dispatch("GUILD_EMOJIS_UPDATE", {"guild_id": "7", "emojis": []})
    assert shows("message", N, "clone", "2")
    discord_api._guild_names["may"] = {}
    guilds = [{"id": "7", "name": "Home", "permissions": "8"}, {"id": "9", "permissions": "0"}]
    discord_api.api = lambda method, path: (200, guilds)
    discord_api.guild_names(max_age=0)
    assert pl.may_add("7") and not pl.may_add("9") and pl.may_add("10")  # nobody told oncord about 10
    discord_api._guild_names["may"] = {}

    sticker = {"id": "301", "name": "wave", "format_type": 4}
    dispatch("MESSAGE_CREATE", dict(seen, id="20", content="", sticker_items=[sticker]))
    dispatch("MESSAGE_CREATE", dict(seen, id="21", content="", sticker_items=[dict(sticker, format_type=3)]))
    assert shows("message", N, "sticker-here", "20") and shows("message", N, "sticker-8", "20")
    assert not shows("message", N, "sticker-here", "21") and not shows("message", N, "sticker-8", "2")
    full = dict(sticker, guild_id="7", tags="hand", description="A wave")
    oncord_api.api = pl.api = FakeApi(
        {("GET", "/stickers/301"): (200, full), ("POST", "/guilds/8/stickers"): (201, {"id": "9"})}, calls
    )
    assert menu("message", N, "sticker-here", "1", "20") == "Home has that sticker already."
    fetched.clear()
    asked = menu("message", N, "sticker-8", "1", "20")
    assert asked.startswith("Add the sticker wave to Mine?") and not fetched, asked
    assert menu("message", N, "yes-clone-this-sticker", "1", "20") == "Cloned the sticker wave into Mine."
    assert fetched == ["https://media.discordapp.net/stickers/301.gif"]
    body = calls[-1][2]
    assert body == {"name": "wave", "tags": "hand", "description": "A wave"}, body
    assert body.file == ("sticker.gif", "image/gif", b"PNG")
    pl.download = lambda url, **k: b"x" * (pl.STICKER_BYTES + 1)
    menu("message", N, "sticker-8", "1", "20")
    before = len(calls)
    assert menu("message", N, "yes-clone-this-sticker", "1", "20") == "wave is too big for Discord to take."
    assert len(calls) == before
    print("ExpressionManager ok")


if __name__ == "__main__":
    test_parity_expression_manager()
