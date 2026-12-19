import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch  # noqa: F401

SM = "ShowMeYourName"
sm = P[SM]
turn_on(SM)
S = sm.SETTINGS

assert sm.DESCRIPTION == "Display usernames next to nicks, or no nicks at all"
assert S.store.mode == "user-nick" and S.store.friendNicknames == "dms"
assert S.store.displayNames is False and S.store.inReplies is False
assert dict(S.defs["mode"]["options"])["user-nick"] == "Username then nickname"
assert S.defs["friendNicknames"]["description"] == "How to prioritise friend nicknames over server nicknames"


def gmsg(uid="7", nick="Bobby", username="bob1987", global_name="Bob", mid="1", **kw):
    return {"id": mid, "channel_id": "5", "guild_id": "3", "content": "x",
            "author": {"id": uid, "username": username, "global_name": global_name, **kw},
            "member": {"roles": [], "nick": nick}}


def dm(uid="7", global_name="Bob", username="bob1987", channel="50"):
    return {"id": "2", "channel_id": channel, "content": "x",
            "author": {"id": uid, "username": username, "global_name": global_name}}


# default: "username (nick)", no @, in the member nick for server messages
m = dispatch("MESSAGE_CREATE", gmsg())
assert m["member"]["nick"] == "bob1987 (Bobby)" and m["author"]["global_name"] == "Bob", m
# no nick: display name is the nick
m = dispatch("MESSAGE_CREATE", gmsg(nick=None))
assert m["member"]["nick"] == "bob1987 (Bob)"
# same name (case-insensitive): left alone
m = dispatch("MESSAGE_CREATE", gmsg(nick="BOB1987"))
assert m["member"]["nick"] == "BOB1987"
assert dispatch("MESSAGE_CREATE", gmsg(uid=ME, username="orqz", nick="Orqz!"))["member"]["nick"] == "orqz (Orqz!)"
assert dispatch("MESSAGE_CREATE", gmsg(bot=True))["member"]["nick"] == "bob1987 (Bobby)"
assert dispatch("MESSAGE_CREATE", dm())["author"]["global_name"] == "bob1987 (Bob)"

# modes
set_setting(SM, "mode", "nick-user")
assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "Bobby (bob1987)"
set_setting(SM, "mode", "Username only")
assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "bob1987"
assert dispatch("MESSAGE_CREATE", gmsg(nick="BOB1987"))["member"]["nick"] == "bob1987", "user mode even when equal"
set_setting(SM, "mode", "nick")
assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "Bobby"
set_setting(SM, "mode", "user-nick")

# displayNames
set_setting(SM, "displayNames", True)
assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "Bob (Bobby)"
set_setting(SM, "displayNames", False)

# only messages: members/users elsewhere are untouched
mem = {"user": {"id": "7", "username": "bob1987", "global_name": "Bob"}, "roles": [], "nick": "Bobby"}
assert not dispatch("GUILD_MEMBER_UPDATE", mem) is None and mem["nick"] == "Bobby"
ready_user = {"id": "7", "username": "bob1987", "global_name": "Bob"}
dispatch("READY", {"users": [ready_user], "relationships": [{"id": "7", "type": 1, "nickname": "Bestie"}],
                   "private_channels": [{"id": "50", "type": 1}]})
assert ready_user["global_name"] == "Bob"
prof = answer("/api/v9/users/7/profile", {"user": {"id": "7", "username": "bob1987", "global_name": "Bob"}})
assert prof["user"]["global_name"] == "Bob"

# friend nicknames (relationship nickname)
assert dispatch("MESSAGE_CREATE", dm())["author"]["global_name"] == "bob1987 (Bestie)", "dms: in a DM"
assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "bob1987 (Bobby)", "dms: not in a server"
set_setting(SM, "friendNicknames", "always")
assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "bob1987 (Bestie)"
set_setting(SM, "friendNicknames", "fallback")
assert dispatch("MESSAGE_CREATE", gmsg())["member"]["nick"] == "bob1987 (Bobby)"
assert dispatch("MESSAGE_CREATE", gmsg(nick=None))["member"]["nick"] == "bob1987 (Bestie)"
set_setting(SM, "friendNicknames", "dms")
dispatch("RELATIONSHIP_UPDATE", {"id": "7", "type": 1, "nickname": None})
assert dispatch("MESSAGE_CREATE", dm())["author"]["global_name"] == "bob1987 (Bob)"
answer("/api/v9/users/@me/relationships", [{"id": "7", "type": 1, "nickname": "Pal"}])
assert dispatch("MESSAGE_CREATE", dm())["author"]["global_name"] == "bob1987 (Pal)"
dispatch("RELATIONSHIP_REMOVE", {"id": "7", "type": 1})

# history (REST), search, replies
reply = gmsg(mid="3")
reply["referenced_message"] = gmsg(uid="8", username="al", global_name="Alice", mid="2")
del reply["referenced_message"]["member"]
hist = answer("/api/v9/channels/5/messages?limit=50", [reply])
assert hist[0]["member"]["nick"] == "bob1987 (Bobby)"
assert hist[0]["referenced_message"]["author"]["global_name"] == "Alice", "inReplies off: reply preview untouched"
set_setting(SM, "inReplies", True)
hist = answer("/api/v9/channels/5/messages?limit=50", [reply])
assert hist[0]["referenced_message"]["author"]["global_name"] == "al (Alice)"
set_setting(SM, "inReplies", False)
found = answer("/api/v9/guilds/3/messages/search?content=x", {"messages": [[gmsg()]], "total_results": 1})
assert found["messages"][0][0]["member"]["nick"] == "bob1987 (Bobby)"
# not message answers: untouched
other = answer("/api/v9/guilds/3/members/7", {"user": {"id": "7", "username": "bob1987", "global_name": "Bob"},
                                              "roles": [], "nick": "Bobby"})
assert other["nick"] == "Bobby"
print("ShowMeYourName parity ok")
