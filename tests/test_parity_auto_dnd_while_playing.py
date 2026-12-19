import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch  # noqa: F401
import oncord

N = "AutoDndWhilePlaying"
pl = P[N]
turn_on(N)

assert pl.DESCRIPTION == "Automatically updates your online status (online, idle, dnd) when launching games"
d = pl.SETTINGS.defs["statusToSet"]
assert d["type"] == "select" and d["default"] == "dnd" and d["description"] == "Status to set while playing a game"
assert d["options"] == [("online", "Online"), ("idle", "Idle"), ("dnd", "Do Not Disturb"), ("invisible", "Invisible")]
assert pl.SETTINGS.store.statusToSet == "dnd"

GAME = {"name": "Minecraft", "type": 0}
SONG = {"name": "Spotify", "type": 2}


def phoenix(status, acts=(GAME,), op=3):
    p = {"status": status, "since": 0, "afk": False, "activities": list(acts)}
    d = {"token": "x", "presence": p} if op == 2 else p
    oncord.apply_send(op, d)
    return p["status"]


# default: any status but invisible becomes dnd while a game runs
assert phoenix("online") == "dnd"
assert phoenix("idle") == "dnd"
assert phoenix("dnd") == "dnd"
assert phoenix("invisible") == "invisible"
assert phoenix("online", op=2) == "dnd", "identify's first presence too"
assert phoenix("online", acts=[SONG]) == "online"
assert phoenix("idle", acts=[]) == "idle"

set_setting(N, "statusToSet", "Idle")
assert pl.SETTINGS.store.statusToSet == "idle"
assert phoenix("online") == "idle" and phoenix("dnd") == "idle" and phoenix("invisible") == "invisible"
set_setting(N, "statusToSet", "invisible")
assert phoenix("online") == "invisible" and phoenix("dnd") == "invisible"
set_setting(N, "statusToSet", "online")
assert phoenix("dnd") == "online" and phoenix("idle") == "online" and phoenix("invisible") == "invisible"

turn_on()
assert phoenix("online") == "online", "off: unchanged"
print("AutoDndWhilePlaying parity ok")
