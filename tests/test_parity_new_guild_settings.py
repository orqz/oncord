import sys, pathlib, threading
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
import oncord

ng = P["NewGuildSettings"]
calls = []
ng.api = lambda m, path, body=None, timeout=10: (calls.append((m, path, body)), (200, {}))[1]


def settle():
    for th in threading.enumerate():
        if th is not threading.current_thread() and th.daemon and th.name.startswith("Thread"):
            th.join(2)


turn_on("NewGuildSettings")
assert ng.DESCRIPTION == "Automatically mute new servers and change various other settings upon joining"
d = ng.SETTINGS.defs
want = {"guild": ("bool", True, "Mute Guild automatically"),
        "messages": ("select", 3, "Server Notification Settings"),
        "everyone": ("bool", True, "Suppress @everyone and @here"),
        "role": ("bool", True, "Suppress All Role @mentions"),
        "highlights": ("bool", True, "Suppress Highlights automatically"),
        "events": ("bool", True, "Mute New Events automatically"),
        "showAllChannels": ("bool", True, "Show all channels automatically")}
assert list(d) == list(want)
for k, (t, default, desc) in want.items():
    assert (d[k]["type"], d[k]["default"], d[k]["description"]) == (t, default, desc), k
    assert d[k]["label"]
assert d["messages"]["options"] == [(0, "All messages"), (1, "Only @mentions"), (2, "Nothing"), (3, "Server default")]

S = "/users/@me/guilds/555/settings"
ALL_ON = {"muted": True, "suppress_everyone": True, "suppress_roles": True,
          "mute_scheduled_events": True, "notify_highlights": 1}

# invite accepted, defaults: one PATCH, no message_notifications, no mobile_push
answer("/api/v9/invites/abc", {"guild_id": "555", "guild": {"id": "555"}}, method="POST")
settle()
assert calls == [("PATCH", S, ALL_ON)], calls
assert ng.settings_body() == ALL_ON

# already a member: nothing
calls.clear()
answer("/api/v9/invites/abc", {"guild_id": "555", "new_member": False}, method="POST")
settle()
assert calls == []

for k in ("guild", "everyone", "role", "highlights", "events"):
    set_setting("NewGuildSettings", k, False)
set_setting("NewGuildSettings", "messages", "Only @mentions")
answer("/api/v9/guilds/555/members/@me", {"id": "555"}, method="PUT")
settle()
assert calls == [("PATCH", S, {"muted": False, "suppress_everyone": False, "suppress_roles": False,
                               "mute_scheduled_events": False, "notify_highlights": 0}),
                 ("PATCH", S, {"message_notifications": 1})], calls
for k in ("guild", "everyone", "role", "highlights", "events"):
    set_setting("NewGuildSettings", k, True)
for v, label in ((0, "All messages"), (2, "Nothing")):
    calls.clear(); set_setting("NewGuildSettings", "messages", label)
    ng.apply("555")
    assert calls[-1] == ("PATCH", S, {"message_notifications": v}), calls
set_setting("NewGuildSettings", "messages", 3)

# lurker join (query or body): nothing
calls.clear()
answer("/api/v9/guilds/555/members/@me?lurker=true", {"id": "555"}, method="PUT")
settle()
assert calls == [], calls

calls.clear()
dispatch("GUILD_JOIN_REQUEST_UPDATE", {"guild_id": "555", "status": "APPROVED", "request": {"user_id": ME}})
settle()
assert calls == [("PATCH", S, ALL_ON)], calls
calls.clear()
dispatch("GUILD_JOIN_REQUEST_UPDATE", {"guild_id": "555", "status": "APPROVED", "request": {"user_id": "7"}})
dispatch("GUILD_JOIN_REQUEST_UPDATE", {"guild_id": "555", "status": "SUBMITTED", "request": {"user_id": ME}})
settle()
assert calls == [], calls

# @me / null ignored
assert ng.apply("@me") == [] and ng.apply("null") == [] and calls == []

out = oncord.plugin_command("NewGuildSettings", "apply 555")
assert "555" in out and "Applied" in out, out
assert calls == [("PATCH", S, ALL_ON)], calls
assert "Usage" in oncord.plugin_command("NewGuildSettings", "apply nope")

# off: nothing
turn_on()
calls.clear()
answer("/api/v9/invites/abc", {"guild_id": "555"}, method="POST")
settle()
assert calls == []
print("NewGuildSettings parity ok")
