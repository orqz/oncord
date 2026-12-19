import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
import oncord_dm

sm = P["SilentMessages"]
turn_on("SilentMessages")
assert sm.SETTINGS.store.persistState is False and sm.SETTINGS.store.autoDisable is True
A, B = "/api/v9/channels/9/messages", "/api/v9/channels/10/messages"
silent = lambda b: bool((b.get("flags") or 0) & 4096)

_, b = send("POST", A, {"content": "hi"})
assert not silent(b), "the toggle starts off"
assert "on" in oncord_dm.run_command("silentmessages on")
assert sm.state["on"]
_, b = send("POST", A, {"content": "shh"})
assert silent(b) and b["content"] == "shh"
_, b = send("POST", A, {"content": "loud"})
assert not silent(b), "autoDisable: off after one message"
_, b = send("PATCH", A + "/5", {"content": "edit"})
assert not silent(b)

# autoDisable off: stays on in the same channel
set_setting("SilentMessages", "autoDisable", False)
oncord_dm.run_command("silentmessages on")
assert silent(send("POST", A, {"content": "1"})[1]) and silent(send("POST", A, {"content": "2"})[1])
# persistState off: another channel resets it
_, b = send("POST", B, {"content": "elsewhere"})
assert not silent(b) and not sm.state["on"]
# persistState on: follows you
set_setting("SilentMessages", "persistState", True)
oncord_dm.run_command("silentmessages on")
assert silent(send("POST", A, {"content": "1"})[1]) and silent(send("POST", B, {"content": "2"})[1])
assert "off" in oncord_dm.run_command("silentmessages off")
assert not silent(send("POST", A, {"content": "3"})[1])
assert "on" in oncord_dm.run_command("silentmessages toggle") and sm.state["on"]
assert "on" in oncord_dm.run_command("silentmessages status")
oncord_dm.run_command("silentmessages off")
assert "Use" in oncord_dm.run_command("silentmessages blah")
import oncord
assert oncord.is_enabled(sm, oncord.settings()), "commands must not toggle the plugin"
# flag already set is kept
oncord_dm.run_command("silentmessages on")
assert send("POST", A, {"content": "x", "flags": 4096 | 4})[1]["flags"] == 4096 | 4
print("SilentMessages parity ok")
