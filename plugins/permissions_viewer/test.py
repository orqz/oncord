# SPDX-License-Identifier: GPL-3.0-or-later
"""PermissionsViewer, with no network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, menu, set_setting, turn_on

import oncord


def test_parity_permissions_viewer():
    pv = P["PermissionsViewer"]
    turn_on("PermissionsViewer")
    assert pv.NAME == "PermissionsViewer" and pv.ENABLED_BY_DEFAULT is False
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [{"id": "5", "properties": {"name": "No Matter What"}}, {"id": "6", "name": "Server 2"}],
            "merged_members": [[{"user_id": ME, "roles": []}], []],
        },
    )
    assert pv.names == {"5": "No Matter What", "6": "Server 2"}

    SEND, VIEW, MANAGE_MSG, KICK, ADMIN = 1 << 11, 1 << 10, 1 << 13, 1 << 1, 1 << 3
    GUILD = {
        "id": "5",
        "name": "No Matter What",
        "owner_id": "1",
        "roles": [
            {"id": "5", "name": "@everyone", "position": 0, "permissions": str(VIEW | SEND)},
            {"id": "r1", "name": "Mod", "position": 2, "permissions": str(MANAGE_MSG | KICK | SEND)},
            {"id": "r2", "name": "Helper", "position": 1, "permissions": str(MANAGE_MSG)},
            {"id": "r3", "name": "Admin", "position": 3, "permissions": str(ADMIN)},
        ],
    }
    members = {ME: ["r2", "r1"], "77": ["r3"], "1": []}
    CHANNELS = {
        "900": {
            "id": "900",
            "guild_id": "5",
            "permission_overwrites": [
                {"id": "5", "type": 0, "allow": "0", "deny": str(SEND)},
                {"id": "r2", "type": 0, "allow": "0", "deny": str(MANAGE_MSG)},
                {"id": "r1", "type": 0, "allow": str(SEND), "deny": "0"},
            ],
        },
        "901": {
            "id": "901",
            "guild_id": "5",
            "permission_overwrites": [{"id": ME, "type": 1, "allow": "0", "deny": str(VIEW)}],
        },
    }
    asked = []

    def fake(m, path, body=None, timeout=10):
        asked.append(path)
        parts = path.split("/")
        if path.startswith("/guilds/5/members/"):
            return (
                (200, {"roles": members[parts[-1]]}) if parts[-1] in members else (404, {"message": "Unknown Member"})
            )
        if path == "/guilds/5":
            return 200, GUILD
        if path.startswith("/channels/"):
            return (200, CHANNELS[parts[-1]]) if parts[-1] in CHANNELS else (404, None)
        return 404, None

    pv.api = fake

    out = oncord.plugin_command("PermissionsViewer", "no matter")  # you
    assert asked[:2] == ["/guilds/5", "/guilds/5/members/" + ME], asked
    assert "**Roles (3):** Mod, Helper, @everyone" in out, out
    assert "- Manage Messages (Mod)" in out and "- Kick, Approve, and Reject Members (Mod)" in out
    assert (
        "- View Channels (@everyone)" in out
        and "- Send Messages and Create Posts (Mod)" in out
        and "Administrator" not in out
    )
    assert "**Permissions (4):**" in out, out
    set_setting("PermissionsViewer", "permissionsSortOrder", "Lowest Role")
    out = oncord.plugin_command("PermissionsViewer", "No Matter What")
    assert "- Manage Messages (Helper)" in out and "- Send Messages and Create Posts (@everyone)" in out, out
    set_setting("PermissionsViewer", "permissionsSortOrder", "0")

    out = oncord.plugin_command("PermissionsViewer", "5 <@77>")
    assert "<@77>" in out and "Every permission** (Administrator)" in out, out
    out = oncord.plugin_command("PermissionsViewer", "no matter <@!1>")
    assert "server owner" in out, out
    out = oncord.plugin_command("PermissionsViewer", "5 1234")
    assert "isn't in that server" in out, out

    out = oncord.plugin_command("PermissionsViewer", "no matter <#900>")
    assert "in <#900>" in out and "Send Messages and Create Posts" in out and "Manage Messages" not in out, out
    out = oncord.plugin_command("PermissionsViewer", "5 900")
    assert "in <#900>" in out and "<@" + ME + ">" in out, out
    out = oncord.plugin_command("PermissionsViewer", "5 channel 901")
    assert "can't see this channel" in out, out
    out = oncord.plugin_command("PermissionsViewer", "5 <@77> <#901>")
    assert "Administrator" in out, out

    assert pv.parse("Server 2")[0] == "Server"
    asked.clear()
    oncord.plugin_command("PermissionsViewer", "Server 2")
    assert asked and asked[0] == "/guilds/6", asked
    assert "No server" in oncord.plugin_command("PermissionsViewer", "nope")
    assert oncord.plugin_command("PermissionsViewer", "") is None

    got = []
    pv.copy_text = lambda t: got.append(t) or True
    out = menu("user", "PermissionsViewer", "copy", ME, "5")
    assert out.startswith("Copied: ") and out.endswith("has 4 permissions here."), out
    assert "- Manage Messages (Mod)" in got[-1] and "**" not in got[-1] and "<@" not in got[-1], got
    assert "has every permission here" in menu("user", "PermissionsViewer", "copy", "77", "5") and "Admin" in got[-1]
    n = len(got)
    assert menu("user", "PermissionsViewer", "copy", "1234", "5") == "That person isn't in that server."
    assert "belong to a server" in menu("user", "PermissionsViewer", "copy", "77") and len(got) == n
    print("PermissionsViewer ok")


if __name__ == "__main__":
    test_parity_permissions_viewer()
