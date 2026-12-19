import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch

NAME = "NoReplyMention"
pl = P[NAME]
MSG = "/api/v9/channels/9/messages"
turn_on(NAME)
d = dict((k, v) for k, v, _ in [(k, d["default"], 0) for k, d in pl.SETTINGS.defs.items()])
assert d == {"userList": "1234567890123445,1234567890123445", "roleList": "1234567890123445,1234567890123445",
             "shouldPingListed": True, "inverseShiftReply": False}, d
assert pl.DESCRIPTION == "Disables reply pings by default"


def reply(mid, replied=None, ch="9", guild=None):
    am = None if replied is None else {"parse": ["users"], "replied_user": replied}
    ref = {"message_id": mid, "channel_id": ch}
    if guild:
        ref["guild_id"] = guild
    body = {"content": "hi", "message_reference": ref}
    if am:
        body["allowed_mentions"] = am
    _, b = send("POST", f"/api/v9/channels/{ch}/messages", body)
    return b["allowed_mentions"]["replied_user"]


# learn authors: gateway, message list, guild member roles
dispatch("READY", {"user": {"id": ME}, "guilds": [{"id": "g1", "channels": [{"id": "50", "type": 0}],
                                                   "members": [{"user": {"id": "300"}, "roles": ["r9"]}]}]})
dispatch("MESSAGE_CREATE", {"id": "1", "channel_id": "9", "author": {"id": "100"}, "content": "a"})
answer(MSG, [{"id": "2", "channel_id": "9", "author": {"id": "200"}, "content": "b"}])
dispatch("MESSAGE_CREATE", {"id": "3", "channel_id": "50", "guild_id": "g1", "author": {"id": "300"},
                            "member": {"roles": ["r1"]}, "content": "c"})
answer("/api/v9/channels/50/messages", [{"id": "4", "channel_id": "50", "author": {"id": "400"}}])
dispatch("GUILD_MEMBER_UPDATE", {"guild_id": "g1", "user": {"id": "400"}, "roles": ["r2"]})

assert reply("1") is False and reply("2", True) is False and reply("unknown") is False
set_setting(NAME, "userList", "100 200")
assert reply("1") is True and reply("2", True) is True
assert reply("1", False) is False              # shift-reply (Phoenix sent false) -> no ping
assert reply("3", ch="50") is False
set_setting(NAME, "roleList", "r1, r2")
assert reply("3", ch="50") is True and reply("4", ch="50", guild="g1") is True
set_setting(NAME, "shouldPingListed", "Do not ping the listed users / roles")
assert pl.SETTINGS.store.shouldPingListed is False
assert reply("1") is False and reply("3", ch="50") is False and reply("unknown") is True
assert reply("unknown", False) is False
# inverse shift reply
set_setting(NAME, "inverseShiftReply", True)
assert reply("unknown") is True and reply("unknown", False) is False   # unlisted exempt=true: shift != exempt
assert reply("1") is False and reply("1", False) is True               # listed: exempt false; shift pings
set_setting(NAME, "shouldPingListed", "true")
assert reply("1") is True and reply("1", False) is False
# non-replies and forwards untouched
_, b = send("POST", MSG, {"content": "x"})
assert "allowed_mentions" not in b
_, b = send("POST", MSG, {"content": "", "message_reference": {"type": 1, "message_id": "1", "channel_id": "9"}})
assert "allowed_mentions" not in b
print("NoReplyMention parity ok")
