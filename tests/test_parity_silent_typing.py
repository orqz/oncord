import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
import oncord, oncord_dm

stp = P["SilentTyping"]
turn_on("SilentTyping")
s = stp.SETTINGS.store
assert (s.showIcon, s.contextMenu, s.isEnabled, s.showTypingIn) == (False, True, True, "")
assert stp.DESCRIPTION == "Hide that you are typing"
T = "/api/v9/channels/9/typing"
f, _ = send("POST", T)
assert f.response is not None and f.response.status_code == 204
set_setting("SilentTyping", "showTypingIn", "8, 9")
f, _ = send("POST", T)
assert f.response is None, "showTypingIn channel: typing goes through"
f, _ = send("POST", "/api/v9/channels/90/typing")
assert f.response is not None
set_setting("SilentTyping", "showTypingIn", "")

assert oncord_dm.run_command("silenttyping silenttype") == "Silent typing disabled!"
assert s.isEnabled is False
f, _ = send("POST", T)
assert f.response is None, "isEnabled off: typing goes through"
assert oncord_dm.run_command("silenttyping silenttype true") == "Silent typing enabled!"
assert oncord_dm.run_command("silenttyping silenttype true") == "Silent typing enabled!"
assert oncord_dm.run_command("silenttyping off") == "Silent typing disabled!"
assert oncord_dm.run_command("silenttyping toggle") == "Silent typing enabled!"
assert "Use" in oncord_dm.run_command("silenttyping blah")
assert oncord.is_enabled(stp, oncord.settings()), "commands must not toggle the plugin"
f, _ = send("POST", T)
assert f.response.status_code == 204
print("SilentTyping parity ok")
