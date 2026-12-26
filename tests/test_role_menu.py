# SPDX-License-Identifier: GPL-3.0-or-later
"""The role menu (ContextMenuAPI), BetterRoleContext and BetterRoleDot: entries, clicks, and finding the server when
Phoenix doesn't say."""

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import check_native

from parity_common import P, answer, dispatch, notes, turn_on

import oncord_api
import oncord_guilds
import oncord_native
import role_info

TMP = pathlib.Path(tempfile.mkdtemp())
oncord_native.DIR = TMP
oncord_native.REQUESTS = TMP / "native-requests.txt"
calls = []


def threads():
    import threading

    return [t for t in threading.enumerate() if t.name.startswith("oncord-menu-")]


def click(plugin, action, role, guild):
    oncord_native.REQUESTS.write_text(f"?{plugin}\t{action}\t{role}\t{guild}\trole\n")
    del notes[:]
    oncord_native.apply_requests()
    for t in threads():
        t.join(10)
    return list(notes)


entries = {(p, a, m): (label, when, unless) for p, a, label, _i, m, when, unless, *_ in oncord_api.menu_entries()}
assert entries[("BetterRoleContext", "colour", "role")] == ("Copy Role Colour", "show", "BetterRoleDot")
assert entries[("BetterRoleContext", "icon", "role")] == ("Open Role Icon", "hide", "")
assert entries[("BetterRoleDot", "copy", "role")] == ("Copy Role Colour", "show", "")
oncord_native.hooks["menu_entries"] = oncord_api.menu_entries
oncord_native.write_menu()
menu_text = oncord_native.menu_path().read_text(encoding="utf-8")
assert "BetterRoleDot\tcopy\tCopy Role Colour\tCopy\trole\tshow\t\t\ttop\n" in menu_text
assert "BetterRoleContext\tcolour\tCopy Role Colour\tCopy\trole\tshow\tBetterRoleDot\t\ttop\n" in menu_text
try:
    oncord_api.role_menu("TestPlugin", "x", "X", lambda g, r: None, unless="not a name")
    raise AssertionError("accepted a bad unless")
except ValueError:
    pass

# (guild, role)
oncord_guilds.reset()
seen = []
oncord_api.role_menu("TestPlugin", "r", "R", lambda gid, rid: seen.append((gid, rid, oncord_api.user_triggered())))
assert oncord_api.menu_click("role", "TestPlugin", "r", "70", "5", wait=True)  # a mention: the server is known
assert oncord_api.menu_click("role", "TestPlugin", "r", "71", "0", wait=True)  # a profile: never seen
dispatch(
    "MESSAGE_CREATE",
    {
        "id": "900",
        "channel_id": "8",
        "guild_id": "5",
        "content": "hi <@&72>",
        "member": {"roles": ["71"]},
        "mention_roles": ["72"],
    },
)
assert oncord_api.menu_click("role", "TestPlugin", "r", "71", "0", wait=True)
assert oncord_api.menu_click("role", "TestPlugin", "r", "72", "0", wait=True)
assert seen == [("5", "70", True), (None, "71", True), ("5", "71", True), ("5", "72", True)], seen
assert oncord_api.menu_click("role", "TestPlugin", "r", "0", "5") is None
assert oncord_api.menu_click("user", "TestPlugin", "r", "70", "5") is None
oncord_guilds.reset()
turn_on("BetterRoleDot")
answer(
    "/api/v9/users/77/profile?guild_id=6",
    {"user": {"id": "77"}, "guild_member": {"roles": ["81", "82"]}, "guild_member_profile": {"guild_id": "6"}},
)
assert oncord_api.role_guild("82") == "6"

R = role_info
assert R.spell(0x3498DB) == "#3498db" and R.spell(0x3498DB, "rgb") == "rgb(52, 152, 219)"
assert R.spell(0x3498DB, "hsl") == "hsl(204, 70%, 53%)"
assert R.spell(0x000001) == "#000001"
copied = []
role_info.copy_text = lambda text: copied.append(text) or True
oncord_guilds.reset()
dispatch(
    "GUILD_ROLE_CREATE",
    {"guild_id": "5", "role": {"id": "70", "name": "Blue", "color": 0x3498DB, "icon": "abc", "position": 1}},
)
dispatch(
    "GUILD_ROLE_CREATE",
    {
        "guild_id": "5",
        "role": {
            "id": "73",
            "name": "Grad",
            "color": 0x111111,
            "colors": {"primary_color": 0xFF0000, "secondary_color": 0x00FF00, "tertiary_color": None},
        },
    },
)
dispatch(
    "GUILD_ROLE_CREATE",
    {"guild_id": "5", "role": {"id": "74", "name": "Plain", "color": 0, "unicode_emoji": "\N{WHITE MEDIUM STAR}"}},
)
turn_on("ContextMenuAPI", "BetterRoleDot", "BetterRoleContext")
assert click("BetterRoleDot", "copy", "70", "0") == ["Copied #3498db"] and copied[-1] == "#3498db"
P["BetterRoleDot"].SETTINGS.set("format", "rgb")
assert click("BetterRoleDot", "copy", "73", "5") == ["Copied rgb(255, 0, 0) rgb(0, 255, 0)"]
P["BetterRoleDot"].SETTINGS.set("format", "hex")
assert click("BetterRoleDot", "copy", "74", "5") == ["Plain has no colour."]
assert click("BetterRoleContext", "colour", "70", "5") == ["Copied #3498db"]
opened = []
P["BetterRoleContext"].open_link = lambda url: opened.append(url) or True
assert click("BetterRoleContext", "icon", "70", "0") == []
assert opened == ["https://cdn.discordapp.com/role-icons/70/abc.png?size=512"], opened
P["BetterRoleContext"].SETTINGS.set("roleIconFileFormat", "webp")
click("BetterRoleContext", "icon", "70", "0")
assert opened[-1].endswith("/abc.webp?size=512")
assert click("BetterRoleContext", "icon", "74", "5") == ["Plain's icon is \N{WHITE MEDIUM STAR}"]
assert click("BetterRoleContext", "icon", "73", "5") == ["Grad has no icon."]
real_api = oncord_api.api
oncord_api.api = lambda m, p, body=None, timeout=10: calls.append((m, p, oncord_api.user_triggered())) or (404, None)
oncord_guilds._asked.clear()
assert click("BetterRoleDot", "copy", "99", "9") == ["Couldn't find that role."]
assert calls == [("GET", "/guilds/9", True)], calls
oncord_api.api = real_api
assert P["BetterRoleDot"]._coloured("74") is False and P["BetterRoleDot"]._coloured("70") is True
assert P["BetterRoleDot"]._coloured("12345") is None
has_icon = P["BetterRoleContext"].has_icon
assert [has_icon(r) for r in ("70", "73", "74", "12345")] == [True, False, True, False]
dispatch("GUILD_UPDATE", {"id": "5", "features": ["COMMUNITY"], "premium_tier": 1})
assert has_icon("70") is False, "the server lost its boosts"
dispatch("GUILD_UPDATE", {"id": "5", "features": ["ROLE_ICONS"], "premium_tier": 2})
assert has_icon("70") is True

asked = []
kept, role_info.menu_update = role_info.menu_update, lambda menu, *ids: asked.append((menu, *ids))
role_info.on_dispatch("READY", {"guilds": [{"id": "5", "roles": [{"id": "75"}, {"id": "76"}]}, None]})
role_info.on_dispatch("GUILD_CREATE", {"id": "6", "roles": [{"id": "77"}]})
role_info.menu_update = kept
assert asked == [("role", "75", "76"), ("role", "77")], asked

for name in ("BetterRoleContext", "BetterRoleDot"):
    asked = []
    role_info.menu_update = lambda menu, *ids: asked.append((menu, *ids))
    P[name].on_switch(False)
    assert not asked
    P[name].on_switch(True)
    assert asked[0][0] == "role" and {"70", "73", "74"} <= set(asked[0]), asked
    assert asked[0].index("73") < asked[0].index("70"), asked
role_info.menu_update = kept

p = check_native.native_plugins()["context_menu_api"]
for osname in ("linux", "windows"):
    t = p["os"][osname]["2.0.101989"]
    for name in ("CM_RMENU", "CM_RPROFILE", "CM_RDEPLOY"):
        assert name in t["fn"] and name in t["start"], (osname, name)
    assert "CMD_RPROFILE_SITE" in t["data"], osname
print("role menu ok")
