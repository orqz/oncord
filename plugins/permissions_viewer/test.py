# SPDX-License-Identifier: GPL-3.0-or-later
"""PermissionsViewer, with no network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, menu, set_setting, turn_on


def test_parity_permissions_viewer():
    pv = P["PermissionsViewer"]
    turn_on("PermissionsViewer")
    assert pv.NAME == "PermissionsViewer"
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [{"id": "5", "properties": {"name": "No Matter What"}}],
            "merged_members": [[{"user_id": ME, "roles": []}]],
        },
    )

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
        return 404, None

    pv.api = fake

    got = []
    pv.copy_text = lambda t: got.append(t) or True

    def copy(uid):
        """What the entry says, and what it copied."""
        return menu("user", "PermissionsViewer", "copy", uid, "5"), got[-1]

    out, text = copy(ME)
    assert asked == ["/guilds/5", "/guilds/5/members/" + ME], asked
    assert out.startswith("Copied: ") and out.endswith("has 4 permissions here."), out
    assert "in No Matter What\n" in text and "**" not in text and "<@" not in text, text
    assert "Roles (3): Mod, Helper, @everyone" in text and "Permissions (4):" in text, text
    assert "- Manage Messages (Mod)" in text and "- Kick, Approve, and Reject Members (Mod)" in text
    assert "- View Channels (@everyone)" in text and "- Send Messages and Create Posts (Mod)" in text
    assert "Administrator" not in text
    set_setting("PermissionsViewer", "permissionsSortOrder", "Lowest Role")
    text = copy(ME)[1]
    assert "- Manage Messages (Helper)" in text and "- Send Messages and Create Posts (@everyone)" in text, text
    set_setting("PermissionsViewer", "permissionsSortOrder", "0")

    out, text = copy("77")
    assert "has every permission here" in out and "Every permission (Administrator)" in text, text
    assert "Every permission (server owner)" in copy("1")[1]

    n = len(got)
    assert menu("user", "PermissionsViewer", "copy", "1234", "5") == "That person isn't in that server."
    assert menu("user", "PermissionsViewer", "copy", ME, "6") == "Couldn't read the server (404)."
    assert "belong to a server" in menu("user", "PermissionsViewer", "copy", "77") and len(got) == n
    print("PermissionsViewer ok")


if __name__ == "__main__":
    test_parity_permissions_viewer()
