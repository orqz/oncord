# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, answer, set_setting, turn_on

import oncord_api
import plugin_commands

NAME = "SlashCommandPriority"
INDEX = "/api/v9/users/@me/application-command-index"


def payload():
    def app(app_id, icon=None):
        return {"id": app_id, "name": f"Bot {app_id}", "description": "", "icon": icon, "flags": "0"}

    def command(command_id, app_id, name):
        return {
            "id": command_id,
            "application_id": app_id,
            "version": "1",
            "type": 1,
            "name": name,
            "description": name,
            "options": [],
        }

    return {
        "applications": [app("100"), app("200"), app("300", "hash300"), app("400")],
        "application_commands": [
            command("11", "100", "a1"),
            command("12", "100", "a2"),
            command("21", "200", "b1"),
            command("22", "200", "b2"),
            command("31", "300", "c1"),
            command("41", "400", "d1"),
        ],
        "version": "7",
    }


def ids(data, key, field="id"):
    return [item[field] for item in data[key]]


def test_parity_slash_command_priority():
    turn_on(NAME)
    oncord_api.save_config(NAME, {})
    assert answer(INDEX, payload()) == payload()

    oncord_api.save_config(
        NAME,
        {
            "priorityApps": [
                {"id": "300", "name": "Bot 300", "icon": None},
                {"id": "100", "name": "Bot 100", "icon": "hash"},
            ],
            "hiddenApps": [{"id": "200", "name": "Bot 200", "icon": None}],
        },
    )
    got = answer(INDEX, payload())
    assert ids(got, "applications") == ["300", "100", "400"]
    assert ids(got, "application_commands", "application_id") == ["300", "100", "100", "400"]
    assert ids(got, "application_commands") == ["31", "11", "12", "41"]
    assert got["version"] == "7"

    oncord_api.save_config(
        NAME,
        {
            "sortResults": False,
            "priorityApps": ["300", "100"],
            "hiddenApps": [],
        },
    )
    got = answer("/api/v9/channels/12/application-command-index", payload())
    assert ids(got, "applications") == ["300", "100", "200", "400"]
    assert ids(got, "application_commands") == ["11", "12", "21", "22", "31", "41"]

    oncord_api.save_config(NAME, {"hiddenApps": ["200", "400"]})
    got = answer("/api/v9/guilds/9/application-command-index", payload())
    assert ids(got, "applications") == ["100", "300"]
    assert ids(got, "application_commands") == ["11", "12", "31"]

    plugin = P[NAME]
    oncord_api.save_config(NAME, {})
    req = SimpleNamespace(method="GET", oncord_path="/users/@me/application-command-index")
    data = payload()
    assert plugin.on_response(req, data) is False
    assert not plugin.on_response(SimpleNamespace(method="POST", oncord_path=req.oncord_path), payload())
    assert not plugin.on_response(SimpleNamespace(method="GET", oncord_path="/channels/1/messages"), payload())
    assert not plugin.on_response(req, [])
    assert not plugin.on_response(req, {"version": "7"})
    oncord_api.save_config(NAME, {"hiddenApps": ["999"]})
    assert not plugin.on_response(req, payload())

    oncord_api.save_config(
        NAME,
        {"priorityApps": [{"id": "300", "name": "Admin", "icon": "abc"}]},
    )
    set_setting(NAME, "priorityApps", "300, 500, 300")
    assert plugin.SETTINGS.store.priorityApps == "300, 500"
    assert oncord_api.config(NAME)["priorityApps"] == [
        {"id": "300", "name": "Admin", "icon": "abc"},
        {"id": "500", "name": "App 500", "icon": None},
    ]
    set_setting(NAME, "hiddenApps", "200 600")
    assert plugin.SETTINGS.store.hiddenApps == "200, 600"
    assert [entry["id"] for entry in oncord_api.config(NAME)["hiddenApps"]] == ["200", "600"]
    set_setting(NAME, "hiddenApps", "")
    assert oncord_api.config(NAME)["hiddenApps"] == []
    print("SlashCommandPriority ok")


def test_authorized_bots():
    turn_on(NAME)
    oncord_api.save_config(NAME, {})

    def row(key):
        return next(row for row in plugin_commands.plugin_setting_rows() if row[0] == NAME and row[1] == key)

    assert row("priorityApps")[2:4] == ("picker", "")
    assert row("priorityApps")[6] == []
    assert row("hiddenApps")[6] == []

    answer(INDEX, payload())
    saved = oncord_api.config(NAME)["authorizedApps"]
    assert [(entry["id"], entry["name"]) for entry in saved] == [
        ("100", "Bot 100"),
        ("200", "Bot 200"),
        ("300", "Bot 300"),
        ("400", "Bot 400"),
    ]
    options = row("priorityApps")[6]
    assert [(value, label) for value, label, _icon in options] == [
        ("100", "Bot 100"),
        ("200", "Bot 200"),
        ("300", "Bot 300"),
        ("400", "Bot 400"),
    ]
    assert options[2][2] == "https://cdn.discordapp.com/app-icons/300/hash300.webp?size=64"
    assert options[0][2].startswith("https://cdn.discordapp.com/embed/avatars/")
    assert row("hiddenApps")[6] == options

    plugin_commands.set_plugin_setting(NAME, "priorityApps", "300")
    assert oncord_api.config(NAME)["priorityApps"] == [{"id": "300", "name": "Bot 300", "icon": "hash300"}]
    assert row("priorityApps")[3] == "300"
    plugin_commands.set_plugin_setting(NAME, "hiddenApps", "200")
    assert oncord_api.config(NAME)["hiddenApps"] == [{"id": "200", "name": "Bot 200", "icon": None}]
    assert row("hiddenApps")[3] == "200"

    got = answer(INDEX, payload())
    assert ids(got, "applications") == ["300", "100", "400"]
    assert ids(got, "application_commands") == ["31", "11", "12", "41"]

    plugin_commands.set_plugin_setting(NAME, "priorityApps", "")
    assert row("priorityApps")[3] == ""
    plugin_commands.set_plugin_setting(NAME, "priorityApps", "500")
    assert [(entry["id"], entry["name"]) for entry in oncord_api.config(NAME)["priorityApps"]] == [("500", "App 500")]
    assert ("500", "App 500") in [(value, label) for value, label, _icon in row("priorityApps")[6]]

    oncord_api.save_config(NAME, {"authorizedApps": [{"id": "700", "name": "Bad|Name=Here", "icon": None}]})
    options = row("priorityApps")[6]
    assert [(value, label) for value, label, _icon in options] == [("700", "Bad\uff5cName\uff1dHere")]


if __name__ == "__main__":
    test_parity_slash_command_priority()
    test_authorized_bots()
