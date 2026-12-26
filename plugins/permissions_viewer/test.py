# SPDX-License-Identifier: GPL-3.0-or-later
"""PermissionsViewer, with no network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, menu, set_setting, turn_on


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


def test_profile():
    pv = P["PermissionsViewer"]
    turn_on("PermissionsViewer")
    pv.sections.clear()
    asked = []
    pv.api = lambda *a, **k: asked.append(a) or (404, None)
    roles = [
        {"id": "5", "name": "@everyone", "position": 0, "permissions": str(1 << 10)},
        {"id": "r1", "name": "Mod", "position": 1, "permissions": str(1 << 13), "color": 0x112233},
    ]
    dispatch("GUILD_CREATE", {"id": "5", "name": "S", "owner_id": "1", "roles": roles, "channels": []})

    def section(uid, gid="5"):
        path = f"/api/v9/users/{uid}/profile?guild_id={gid}"
        answer(path, {"user": {"id": uid}, "guild_member": {"roles": ["r1"]}})
        for line in pv.sections.path.read_text(encoding="utf-8").splitlines():
            if line.startswith(f"{uid}\t{gid}\t"):
                return [i.split("\x1f") for i in line.split("\t")[5:]]
        return None

    items = section("77")
    assert [i[0] for i in items] == ["Manage Messages", "View Channels"], items
    assert items[0][4] == "112233" and items[1][4] == "99aab5"
    assert section("1") == [["Everything (owner)", "", "", "", ""]]
    (ask,) = section("77", "6")
    assert ask[0] == "Show Permissions" and ask[2] == "show 77 6" and not asked
    pv.fetch("77", "6")
    assert asked == [("GET", "/guilds/6")]
    answer("/api/v9/users/78/profile", {"user": {"id": "78"}})
    assert "78" not in pv.sections.people() and "78" not in pv.sections.path.read_text(encoding="utf-8")


def test_window():
    pv = P["PermissionsViewer"]
    turn_on("PermissionsViewer")
    mod, talk = 1 << 13, 1 << 11
    roles = [{"id": "5", "name": "@everyone", "position": 0, "permissions": str(talk)}]
    roles += [{"id": "r1", "name": "Mod", "position": 2, "permissions": str(mod | talk)}]
    roles += [{"id": "r2", "name": "Boss", "position": 3, "permissions": "8"}]
    roles += [{"id": "r3", "name": "Blue", "position": 1, "permissions": str(talk)}]
    changes = [
        {"id": "5", "type": 0, "allow": "0", "deny": str(talk)},
        {"id": "r1", "type": 0, "allow": str(mod), "deny": "0"},
        {"id": "r3", "type": 0, "allow": "0", "deny": "0"},
        {"id": "77", "type": 1, "allow": str(talk), "deny": str(1 << 6)},
    ]
    dispatch("GUILD_CREATE", {"id": "5", "name": "S", "owner_id": "1", "roles": roles, "channels": []})
    answers = {
        "/guilds/5": {"id": "5", "name": "S", "owner_id": "1", "roles": roles},
        "/guilds/5/members/77": {"roles": ["r1"]},
        "/channels/9": {"id": "9", "name": "talk", "guild_id": "5", "permission_overwrites": changes},
        "/channels/10": {"id": "10", "name": "plain", "guild_id": "5", "permission_overwrites": []},
        "/channels/11": {"id": "11", "type": 1},
    }
    pv.api = lambda method, path, *a, **k: (200, answers[path]) if path in answers else (404, None)
    shown, kept = [], pv.dialogs.show
    pv.dialogs.show = lambda *a, **k: shown.append((a, k)) or True
    try:
        assert menu("server", "PermissionsViewer", "view", "5") is None
        (_n, title, text), more = shown[-1]
        assert (title, text) == ("Roles of S", "4 roles") and not more["buttons"]
        assert [(r[1], r[3]) for r in more["rows"]] == [
            ("Boss", "Everything (Administrator)"),
            ("Mod", "Manage Messages"),
            ("Blue", "Nothing more than @everyone"),
            ("@everyone", "Send Messages and Create Posts"),
        ]
        assert menu("user", "PermissionsViewer", "view", "77", "5") is None
        assert [r[1] for r in shown[-1][1]["rows"]] == ["Mod", "@everyone"]
        (command,) = pv.slash_commands()
        assert command.name == "permissions" and command.run("9", {}) is None
        rows = shown[-1][1]["rows"]
        assert [r[1] for r in rows] == ["Mod", "@everyone", "77"], rows
        assert rows[2][2:] == ("Person", "Allowed: Send Messages and Create Posts. Denied: Add Reactions")
        n = len(shown)
        assert "changes nothing" in command.run("10", {}) and "belong to a server" in command.run("11", {})
        assert "Couldn't read" in command.run("12", {}) and len(shown) == n
        answers["/guilds/5"]["roles"] = roles + [{"id": f"x{i}", "name": f"x{i}", "position": 9} for i in range(30)]
        pv.page_of("5", 1)
        assert len(shown[-1][1]["rows"]) == 9 and shown[-1][1]["buttons"] == [("Previous", "roles 5 0")]
        pv.dialogs.show = lambda *a, **k: False
        assert "can't draw a window" in menu("server", "PermissionsViewer", "view", "5")
    finally:
        pv.dialogs.show = kept


if __name__ == "__main__":
    test_profile()
    test_window()
    test_parity_permissions_viewer()
