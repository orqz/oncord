# SPDX-License-Identifier: GPL-3.0-or-later
"""NewGuildSettings: what it sends, and which joins it runs for. No network."""

import pathlib
import sys
import threading

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, menu, notes, set_setting, turn_on


def test_parity_new_guild_settings():
    ng = P["NewGuildSettings"]
    calls = []
    ng.api = lambda m, path, body=None, timeout=10: (calls.append((m, path, body)), (200, {}))[1]

    def settle():
        for th in threading.enumerate():
            if th is not threading.current_thread() and th.daemon and th.name.startswith("Thread"):
                th.join(2)

    turn_on("NewGuildSettings")
    assert "Mutes" in ng.DESCRIPTION and "account" in ng.DESCRIPTION
    d = ng.SETTINGS.defs
    want = {
        "guild": ("bool", True, "Mutes the server"),
        "messages": ("select", 3, "Which messages notify you"),
        "everyone": ("bool", True, "Silences pings to @everyone and @here"),
        "role": ("bool", True, "Silences pings to your roles"),
        "highlights": ("bool", True, "Turns highlights off"),
        "events": ("bool", True, "Silences new events"),
    }
    assert list(d) == list(want)
    for k, (t, default, desc) in want.items():
        assert (d[k]["type"], d[k]["default"], d[k]["description"]) == (t, default, desc), k
        assert d[k]["label"]
    assert d["messages"]["options"] == [
        (0, "All messages"),
        (1, "Only @mentions"),
        (2, "Nothing"),
        (3, "Server default"),
    ]

    S = "/users/@me/guilds/555/settings"
    ALL_ON = {
        "muted": True,
        "suppress_everyone": True,
        "suppress_roles": True,
        "mute_scheduled_events": True,
        "notify_highlights": 1,
    }

    # invite accepted, defaults: one PATCH, no message_notifications, no mobile_push
    answer("/api/v9/invites/abc", {"guild_id": "555", "guild": {"id": "555", "name": "Home"}}, method="POST")
    settle()
    assert calls == [("PATCH", S, ALL_ON)], calls
    assert ng.settings_body() == ALL_ON
    assert len(notes) == 1 and notes[0].startswith("Muted Home.") and "account" in notes[0], notes

    # already a member: nothing
    calls.clear()
    answer("/api/v9/invites/abc", {"guild_id": "555", "new_member": False}, method="POST")
    settle()
    assert calls == []

    # every setting off is sent explicitly; messages only when it isn't the server's default
    for k in ("guild", "everyone", "role", "highlights", "events"):
        set_setting("NewGuildSettings", k, False)
    set_setting("NewGuildSettings", "messages", "Only @mentions")
    answer("/api/v9/guilds/555/members/@me", {"id": "555"}, method="PUT")
    settle()
    assert calls == [
        (
            "PATCH",
            S,
            {
                "muted": False,
                "suppress_everyone": False,
                "suppress_roles": False,
                "mute_scheduled_events": False,
                "notify_highlights": 0,
                "message_notifications": 1,
            },
        ),
    ], calls
    assert notes[-1].startswith("Changed the notifications of the new server."), notes
    for k in ("guild", "everyone", "role", "highlights", "events"):
        set_setting("NewGuildSettings", k, True)
    for v, label in ((0, "All messages"), (2, "Nothing")):
        calls.clear()
        set_setting("NewGuildSettings", "messages", label)
        ng.apply("555")
        assert calls == [("PATCH", S, {**ALL_ON, "message_notifications": v})], calls
    set_setting("NewGuildSettings", "messages", 3)

    # Discord said no: nothing changed, so no notice
    kept, ng.api, n = ng.api, lambda *a, **k: (403, None), len(notes)
    ng.apply("555")
    assert len(notes) == n
    ng.api = kept

    # lurker join (query or body): nothing
    calls.clear()
    answer("/api/v9/guilds/555/members/@me?lurker=true", {"id": "555"}, method="PUT")
    settle()
    assert calls == [], calls

    # an approved join request comes later and without a click: nothing
    calls.clear()
    dispatch("GUILD_JOIN_REQUEST_UPDATE", {"guild_id": "555", "status": "APPROVED", "request": {"user_id": ME}})
    dispatch("GUILD_CREATE", {"id": "555", "name": "Joined elsewhere"})
    settle()
    assert calls == [], calls

    # the log doesn't say which server
    lines = []
    ng.log_line = lines.append
    ng.apply("555")
    assert len(lines) == 1 and "555" not in lines[0], lines
    calls.clear()

    # a server you're in: asks first
    asked = menu("server", "NewGuildSettings", "apply", "556")
    assert "mute it, silence @everyone, roles, events?" in asked and calls == [], asked
    assert menu("server", "NewGuildSettings", "apply-yes", "556").startswith("Muted ")
    assert calls == [("PATCH", "/users/@me/guilds/556/settings", ALL_ON)], calls
    calls.clear()

    # @me / null ignored
    assert ng.apply("@me") is None and ng.apply("null") is None and ng.apply(None) is None and calls == []

    # off: nothing
    turn_on()
    calls.clear()
    answer("/api/v9/invites/abc", {"guild_id": "555"}, method="POST")
    settle()
    assert calls == []
    print("NewGuildSettings parity ok")


if __name__ == "__main__":
    test_parity_new_guild_settings()
