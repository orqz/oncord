"""The bridge between the proxy and the native oncord page (core/oncord_native.py)."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
import oncord_native as n

d = Path(tempfile.mkdtemp())
n.DIR, n.STATE, n.REQUESTS, n.ACTIVE = d, d / "native-state.txt", d / "native-requests.txt", d / "native-active"
state = {"ClearURLs": False, "SilentTyping": True}
n.hooks.update(plugins=lambda: [(k, "does\tthings\nwell", v) for k, v in state.items()],
               set_plugin=lambda name, on: state.__setitem__(name, on))

n.write_state()
assert n.STATE.read_text() == "ClearURLs\t0\tdoes things well\nSilentTyping\t1\tdoes things well\n", n.STATE.read_text()

# a click from the page, plus junk that must be ignored
n.REQUESTS.write_text("ClearURLs\t1\nNoSuchPlugin\t1\nSilentTyping\tmaybe\n")
assert n.apply_requests() is True
assert state == {"ClearURLs": True, "SilentTyping": True}, state
assert not n.REQUESTS.exists() and not n.REQUESTS.with_suffix(".work").exists()
assert n.apply_requests() is False          # nothing new

# the marker: only a live pid counts
assert n.active() is False
n.ACTIVE.write_text(f"{os.getpid()}\n")
assert n.active() is True
n.ACTIVE.write_text("999999999\n")
assert n.active() is False
# oncord's own settings travel as "@key" lines
opts = {"debug": False}
n.hooks.update(options=lambda: [("debug", "Debug logging", "logs\tmore", opts["debug"])],
               set_option=lambda key, on: opts.__setitem__(key, on))
n.write_state()
assert n.STATE.read_text().endswith("@debug\t0\tDebug logging\tlogs more\n"), n.STATE.read_text()
n.REQUESTS.write_text("@debug\t1\n@nosuch\t1\n")
assert n.apply_requests() is True and opts == {"debug": True}, opts

# the page's buttons: "*action"
acts = []
n.hooks.update(action=acts.append)
n.REQUESTS.write_text("*open_logs\n*check_updates\n")
assert n.apply_requests() is True and acts == ["open_logs", "check_updates"], acts
print("native bridge ok")
