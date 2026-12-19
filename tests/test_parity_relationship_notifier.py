import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch  # noqa: F401
import oncord

RN = "RelationshipNotifier"
rn = P[RN]
turn_on(RN)

assert rn.DESCRIPTION == "Notifies you when a friend, group chat, or server removes you."
want = {"notices": (False, "Also show a notice at the top of your screen when removed (use this if you don't want to miss any notifications)."),
        "offlineRemovals": (True, "Notify you when starting discord if you were removed while offline."),
        "friends": (True, "Notify when a friend removes you"),
        "friendRequestCancels": (True, "Notify when a friend request is cancelled"),
        "servers": (True, "Notify when removed from a server"),
        "groups": (True, "Notify when removed from a group chat")}
assert list(rn.SETTINGS.defs) == list(want)
for k, (default, desc) in want.items():
    d = rn.SETTINGS.defs[k]
    assert d["type"] == "bool" and d["default"] is default and d["description"] == desc and d["label"], k
    assert rn.SETTINGS.get(k) is default

def ready(rels, guilds, groups, users=()):
    notes.clear()
    dispatch("READY", {"user": {"id": ME, "username": "me"}, "users": list(users),
                       "relationships": rels, "guilds": guilds, "private_channels": groups})

USERS = [{"id": "7", "username": "bob1987", "global_name": "Bob", "discriminator": "0"},
         {"id": "8", "username": "amy", "discriminator": "0"},
         {"id": "9", "username": "oldie", "discriminator": "1234"},
         {"id": "10", "username": "req", "discriminator": "0"},
         {"id": "11", "username": "req2", "discriminator": "0"}]
GROUP = {"id": "900", "type": 3, "name": None, "recipient_ids": ["7", "8"]}
ready([{"id": "7", "type": 1}, {"id": "8", "type": 1}, {"id": "9", "type": 1}, {"id": "10", "type": 3}, {"id": "11", "type": 3}],
      [{"id": "500", "properties": {"name": "Gaymer Bears"}}, {"id": "501", "name": "Old"}, {"id": "502", "name": "Gone"}],
      [GROUP, {"id": "901", "type": 3, "name": "squad"}], USERS)
assert notes == [], "first start: nothing saved yet"
assert rn.groups["900"] == "bob1987, amy", "unnamed group = recipient usernames"

# live: friend removes you (username, not display name; no emoji/bold)
dispatch("RELATIONSHIP_REMOVE", {"id": "7", "type": 1})
assert notes == ["bob1987 removed you as a friend."], notes
dispatch("RELATIONSHIP_REMOVE", {"id": "9", "type": 1})
assert notes[-1] == "oldie#1234 removed you as a friend.", notes
# friend request cancelled (type 3)
dispatch("RELATIONSHIP_REMOVE", {"id": "10", "type": 3})
assert notes[-1] == "A friend request from req has been removed.", notes
# you remove someone yourself: nothing
notes.clear()
send("DELETE", "/api/v9/users/@me/relationships/8")
dispatch("RELATIONSHIP_REMOVE", {"id": "8", "type": 1})
assert notes == []
# server: outage is not a removal; leaving yourself is not; a kick is
dispatch("GUILD_DELETE", {"id": "500", "unavailable": True})
send("DELETE", "/api/v9/users/@me/guilds/501")
dispatch("GUILD_DELETE", {"id": "501"})
assert notes == []
dispatch("GUILD_DELETE", {"id": "502"})
assert notes == ["You were removed from the server Gone."], notes
dispatch("CHANNEL_DELETE", {"id": "900", "type": 3})
assert notes[-1] == "You were removed from the group bob1987, amy.", notes

# settings off: no message
set_setting(RN, "friends", False); set_setting(RN, "servers", False); set_setting(RN, "groups", False)
set_setting(RN, "friendRequestCancels", False)
dispatch("RELATIONSHIP_ADD", {"id": "12", "type": 1, "user": {"id": "12", "username": "zed", "discriminator": "0"}})
dispatch("RELATIONSHIP_ADD", {"id": "13", "type": 3, "user": {"id": "13", "username": "rq", "discriminator": "0"}})
dispatch("GUILD_CREATE", {"id": "503", "name": "New"})
dispatch("CHANNEL_CREATE", {"id": "902", "type": 3, "name": "g2"})
notes.clear()
dispatch("RELATIONSHIP_REMOVE", {"id": "12", "type": 1})
dispatch("RELATIONSHIP_REMOVE", {"id": "13", "type": 3})
dispatch("GUILD_DELETE", {"id": "503"})
dispatch("CHANNEL_DELETE", {"id": "902", "type": 3})
assert notes == [], notes
for k in ("friends", "servers", "groups", "friendRequestCancels"):
    set_setting(RN, k, True)

# RELATIONSHIP_UPDATE: an incoming request becomes a friend
dispatch("RELATIONSHIP_ADD", {"id": "14", "type": 3, "user": {"id": "14", "username": "pal", "discriminator": "0"}})
dispatch("RELATIONSHIP_UPDATE", {"id": "14", "type": 1})
assert "14" in rn.friends and "14" not in rn.requests

# offline removals: saved per account in config
known = json.loads(oncord.CONFIG.read_text())["config"][RN]["known"][ME]
assert known["guilds"] == {"500": "Gaymer Bears"} and set(known["friends"]) == {"14"} and known["requests"] == {"11": "req2"}
assert known["groups"] == {"901": "squad"}
dispatch("RELATIONSHIP_ADD", {"id": "15", "type": 3, "user": {"id": "15", "username": "acc", "discriminator": "0"}})
# next start: squad, Gaymer Bears (not in an outage), pal and both requests are gone; 15 is now a friend
ready([{"id": "15", "type": 1}], [], [], [{"id": "15", "username": "acc", "discriminator": "0"}])
assert notes == ["You are no longer in the group squad.", "You are no longer in the server Gaymer Bears.",
                 "You are no longer friends with pal.", "Friend request from req2 has been revoked."], notes
# a server in an outage at READY isn't "gone"
dispatch("GUILD_CREATE", {"id": "600", "name": "Flaky"})
ready([{"id": "15", "type": 1}], [{"id": "600", "unavailable": True}], [])
assert notes == [], notes
# offlineRemovals off: no diff
dispatch("GUILD_CREATE", {"id": "601", "name": "X"})
set_setting(RN, "offlineRemovals", False)
ready([], [], [])
assert notes == [], notes
# another account has its own lists
set_setting(RN, "offlineRemovals", True)
notes.clear()
dispatch("READY", {"user": {"id": "43"}, "relationships": [], "guilds": [], "private_channels": []})
assert notes == []
set_setting(RN, "notices", True)
print("RelationshipNotifier parity ok")
