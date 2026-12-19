import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
import oncord, oncord_api

I = P["CustomIdle"]
cmd = lambda a: oncord.plugin_command("CustomIdle", a)


class Msg:
    def __init__(self, payload):
        self.content = json.dumps(payload).encode()


def phoenix_sends(op, d):
    m = Msg({"op": op, "d": d})
    oncord.on_client_message(m)
    return json.loads(m.content)["d"]


def pres(status="online", **kw):
    return dict({"status": status, "since": 0, "afk": False, "activities": []}, **kw)


AWAY = dict(afk=True, since=123)

d = I.SETTINGS.defs
assert d["idleTimeout"]["type"] == "number" and d["idleTimeout"]["default"] == 10
assert d["idleTimeout"]["description"] == "Minutes before Discord goes idle (0 to disable auto-idle)"
assert d["remainInIdle"]["type"] == "bool" and d["remainInIdle"]["default"] is True
assert d["remainInIdle"]["description"] == \
    "When you come back to Discord, remain idle until you confirm you want to go online"
assert I.DESCRIPTION == "Allows you to set the time before Discord goes idle (or disable auto-idle)"

# timers never really fire in the test
started = []
class FakeTimer:
    def __init__(self, secs, fn):
        self.secs, self.fn, self.cancelled = secs, fn, False
        started.append(self)
    def start(self): pass
    def cancel(self): self.cancelled = True
I.threading.Timer = FakeTimer

turn_on("CustomIdle")
# default 10 minutes == Phoenix's own: idle goes through as Phoenix sends it
phoenix_sends(3, pres("dnd"))
assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "idle" and not started
notes.clear()
back = phoenix_sends(3, pres("dnd"))
assert back["status"] == "idle" and back["since"] == 123 and back["afk"] is True, back
assert phoenix_sends(3, pres("dnd"))["status"] == "idle"
assert len(notes) == 1 and notes[0].startswith("Welcome back!") and "customidle back" in notes[0]
assert "online again" in cmd("back")
assert phoenix_sends(3, pres("dnd"))["status"] == "dnd"
assert "not being kept idle" in cmd("back")
# picking a different status yourself ends it
phoenix_sends(3, pres("idle", **AWAY))
assert phoenix_sends(3, pres("online"))["status"] == "online"
phoenix_sends(3, pres("online")); phoenix_sends(3, pres("idle", **AWAY))
assert phoenix_sends(3, pres("online"))["status"] == "idle"
assert phoenix_sends(2, {"token": "x", "presence": pres("online")})["presence"]["status"] == "online"

# remainInIdle off: back online straight away
set_setting("CustomIdle", "remainInIdle", False)
phoenix_sends(3, pres("online")); phoenix_sends(3, pres("idle", **AWAY))
assert phoenix_sends(3, pres("online"))["status"] == "online"
set_setting("CustomIdle", "remainInIdle", True)

# idleTimeout 30: hidden for 20 more minutes after Phoenix's 10
assert "30 minutes" in cmd("30") and I.SETTINGS.store.idleTimeout == 30
phoenix_sends(3, pres("dnd"))
away = phoenix_sends(3, pres("idle", **AWAY))
assert away["status"] == "dnd" and away["afk"] is False and away["since"] == 0, away
assert len(started) == 1 and started[0].secs == 20 * 60
phoenix_sends(3, pres("idle", **AWAY)); assert len(started) == 1, "one timer"
started[0].fn()
assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "idle"
assert phoenix_sends(3, pres("dnd"))["status"] == "idle", "remainInIdle"
cmd("back")
phoenix_sends(3, pres("idle", **AWAY))
t = started[-1]
assert phoenix_sends(3, pres("dnd"))["status"] == "dnd" and t.cancelled
assert phoenix_sends(3, pres("idle"))["status"] == "idle"

assert "won't go idle" in cmd("never") and I.SETTINGS.store.idleTimeout == 0
phoenix_sends(3, pres("online"))
assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "online"
set_setting("CustomIdle", "idleTimeout", 5)   # shorter than Phoenix: idle at Phoenix's time
assert phoenix_sends(3, pres("idle", **AWAY))["status"] == "idle"
cmd("back")

oncord_api.save_config("CustomIdle", {"minutes": 0})
phoenix_sends(3, pres("online"))
assert I.SETTINGS.store.idleTimeout == 0 and "minutes" not in oncord_api.config("CustomIdle")
oncord_api.save_config("CustomIdle", {"minutes": 15})
phoenix_sends(3, pres("online"))
assert I.SETTINGS.store.idleTimeout == 25
turn_on()
print("CustomIdle parity ok")
