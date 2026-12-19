import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
import oncord

NAME = "ReadAllNotifications"
pl = P[NAME]
calls = []
pl.api = lambda m, path, body=None, timeout=10: (calls.append((m, path, body)), (200, {}))[1]
turn_on(NAME)
assert pl.DESCRIPTION == "Read all server notifications with a single button click!"
assert pl.SETTINGS.store.includeDMs is False

dispatch("READY", {"user": {"id": ME}, "guilds": [{"id": "g", "channels": [
    {"id": "cat", "type": 4, "last_message_id": "99"},
    {"id": "c1", "type": 0, "last_message_id": "20"}, {"id": "c2", "type": 0, "last_message_id": "5"},
    {"id": "v1", "type": 2, "last_message_id": "8"}],
    "threads": [{"id": "t1", "type": 11, "last_message_id": "40", "member": {}}]}],
    "private_channels": [{"id": "d1", "type": 1, "last_message_id": "30"}],
    "read_state": {"entries": [{"id": "c1", "last_message_id": "10"}, {"id": "c2", "last_message_id": "5"},
                               {"id": "v1", "last_message_id": "1"}, {"id": "t1", "last_message_id": "1"}]}})
# a thread you're not in, and a joined one later archived
dispatch("THREAD_CREATE", {"id": "t2", "type": 11, "guild_id": "g", "last_message_id": "50", "owner_id": "77"})
dispatch("THREAD_CREATE", {"id": "t3", "type": 11, "guild_id": "g", "last_message_id": "60", "owner_id": ME})
dispatch("MESSAGE_CREATE", {"id": "61", "channel_id": "t3", "guild_id": "g", "author": {"id": "77"}})
assert sorted(c for c, _ in pl.unread()) == ["c1", "t1", "t3", "v1"], pl.unread()
dispatch("THREAD_UPDATE", {"id": "t3", "type": 11, "guild_id": "g", "thread_metadata": {"archived": True}})
assert sorted(c for c, _ in pl.unread()) == ["c1", "t1", "v1"]
dispatch("MESSAGE_ACK", {"channel_id": "v1", "message_id": "8"})
assert "2 channels" in oncord.plugin_command(NAME, "now")
assert calls[0][1] == "/read-states/ack-bulk" and len(calls[0][2]["read_states"]) == 2
assert {r["channel_id"]: r["message_id"] for r in calls[0][2]["read_states"]} == {"c1": "20", "t1": "40"}
assert sum(1 for e, _ in sent if e == "MESSAGE_ACK") == 2
assert oncord.plugin_command(NAME, "now") == "Nothing unread."
# DMs only with the oncord extra
set_setting(NAME, "includeDMs", True)
assert "1 channel" in oncord.plugin_command(NAME, "now")
assert calls[-1][2]["read_states"][0]["channel_id"] == "d1"
dispatch("GUILD_DELETE", {"id": "g"})
dispatch("MESSAGE_CREATE", {"id": "70", "channel_id": "c1", "guild_id": "g", "author": {"id": "77"}})
assert pl.unread() == []
print("ReadAllNotifications parity ok")
