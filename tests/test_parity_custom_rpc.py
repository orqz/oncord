import json, sys, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
import oncord, oncord_api

R = P["CustomRPC"]
cmd = lambda a: oncord.plugin_command("CustomRPC", a)


class Msg:
    def __init__(self, payload):
        self.content = json.dumps(payload).encode()


def phoenix_sends(op, d):
    m = Msg({"op": op, "d": d})
    oncord.on_client_message(m)
    return json.loads(m.content)["d"]


def pres(acts=()):
    return {"status": "online", "since": 0, "afk": False, "activities": list(acts)}


def mine():
    acts = phoenix_sends(3, pres())["activities"]
    return acts[0] if acts else None


s = R.SETTINGS
assert s.defs["enablePresence"]["default"] is True
assert s.defs["enablePresence"]["description"] == "Whether to show the presence"
assert R.DESCRIPTION == "Add a fully customisable Rich Presence (Game status) to your Discord profile"
assert dict(s.defs["type"]["options"]) == {0: "Playing", 1: "Streaming", 2: "Listening", 3: "Watching", 5: "Competing"}
assert [l for _v, l in s.defs["timestampMode"]["options"]] == [
    "None", "Since discord open", "Same as your current time (not reset after 24h)", "Custom"]
assert all("label" in d for d in s.defs.values())

calls = []
def fake_api(method, path, body=None, timeout=10):
    calls.append((method, path, body))
    if path.endswith("/external-assets"):
        return 200, [{"url": body["urls"][0], "external_asset_path": "external/abc/" + body["urls"][0][-5:]}]
    if path.endswith("/assets"):
        return 200, [{"id": 777, "name": "logo", "type": 1}]
    return 0, None
oncord_api.api = fake_api
R._run = lambda fn: fn()

turn_on("CustomRPC")
assert mine() is None, "no profile yet"
assert "No custom activity" in cmd("show")

set_setting("CustomRPC", "appName", "Hollow Knight")
assert mine() == {"application_id": "0", "name": "Hollow Knight", "type": 0, "flags": 1}
cfg = oncord_api.config("CustomRPC")
assert len(cfg["profiles"]) == 1 and cfg["profiles"][0]["label"] == "Hollow Knight"
assert cfg["appID"] == ""

# every field
for k, v in [("appID", "1234567890123456789"), ("details", "Path of Pain"), ("detailsURL", "https://a.b/d"),
             ("state", "3rd attempt"), ("stateURL", "https://a.b/s"), ("partySize", "2"), ("partyMaxSize", "4"),
             ("buttonOneText", "Watch"), ("buttonOneURL", "https://twitch.tv/x"),
             ("buttonTwoText", "Wiki"), ("buttonTwoURL", "https://wiki.x"),
             ("imageBig", "https://i.imgur.com/hk.png"), ("imageBigTooltip", "The Knight"),
             ("imageBigURL", "https://hk.com"), ("imageSmall", "logo"), ("imageSmallTooltip", "small")]:
    set_setting("CustomRPC", k, v)
assert oncord_api.config("CustomRPC")["appID"] == "1234567890123456789", "kept in sync for IgnoreActivities"
a = mine()
assert a == {"application_id": "1234567890123456789", "name": "Hollow Knight", "type": 0, "flags": 1,
             "details": "Path of Pain", "details_url": "https://a.b/d", "state": "3rd attempt",
             "state_url": "https://a.b/s", "party": {"size": [2, 4]},
             "buttons": ["Watch", "Wiki"], "metadata": {"button_urls": ["https://twitch.tv/x", "https://wiki.x"]},
             "assets": {"large_image": "mp:external/abc/k.png", "large_text": "The Knight", "large_url": "https://hk.com",
                        "small_image": "777", "small_text": "small"}}, a
assert ("POST", "/applications/1234567890123456789/external-assets", {"urls": ["https://i.imgur.com/hk.png"]}) in calls
assert ("GET", "/oauth2/applications/1234567890123456789/assets", None) in calls
n = len(calls); mine(); assert len(calls) == n, "assets are cached"
# unresolved asset: sent without the image for now, resolved in the background
later = []
R._run = later.append
set_setting("CustomRPC", "imageBig", "https://i.imgur.com/new.png")
assert "large_image" not in mine()["assets"]
later[0]()
assert mine()["assets"]["large_image"] == "mp:external/abc/w.png"
R._run = lambda fn: fn()
# party only with both sizes
set_setting("CustomRPC", "partyMaxSize", "")
assert "party" not in mine()

# streaming url only when type is Streaming
set_setting("CustomRPC", "streamLink", "https://twitch.tv/me")
assert "url" not in mine()
assert "Streaming" in cmd("set type streaming")
assert mine()["type"] == 1 and mine()["url"] == "https://twitch.tv/me"
set_setting("CustomRPC", "type", "listening")
assert mine()["type"] == 2

for k, v in [("appID", "12"), ("detailsURL", "nope"), ("streamLink", "https://example.com/x"),
             ("imageBig", "https://cdn.discordapp.com/a.png"), ("imageBig", "https://imgur.com/abc"),
             ("buttonOneText", "x" * 32), ("details", "x" * 129), ("partySize", "-1"), ("appName", "")]:
    assert "must be" in cmd(f"set {k} {v}"), (k, v)
assert "must be one of" in cmd("set type eating")

R.SETTINGS.set("timestampMode", "now")
assert abs(mine()["timestamps"]["start"] - time.time() * 1000) < 5000
t1 = mine()["timestamps"]["start"]; assert mine()["timestamps"]["start"] == t1, "stable between sends"
set_setting("CustomRPC", "timestampMode", "Same as your current time (not reset after 24h)")
st = mine()["timestamps"]["start"]; lt = time.localtime(st / 1000)
assert (lt.tm_hour, lt.tm_min, lt.tm_sec) == (0, 0, 0)
set_setting("CustomRPC", "timestampMode", "custom")
assert "timestamps" not in mine()
set_setting("CustomRPC", "startTime", "1000"); set_setting("CustomRPC", "endTime", "9000")
assert mine()["timestamps"] == {"start": 1000, "end": 9000}
set_setting("CustomRPC", "timestampMode", "none")
assert "timestamps" not in mine()
cmd("timer on"); assert "start" in mine()["timestamps"]
cmd("timer off"); assert "timestamps" not in mine()

set_setting("CustomRPC", "enablePresence", False)
assert mine() is None and "hidden" in cmd("show")
set_setting("CustomRPC", "enablePresence", True)
assert mine()["name"] == "Hollow Knight"

# activity replaces Phoenix's own copy, others kept
other = {"name": "Spotify", "type": 2}
acts = phoenix_sends(3, pres([{"name": "Hollow Knight", "type": 2}, other]))["activities"]
assert len(acts) == 2 and acts[0]["flags"] == 1 and acts[1] == other
# identify (op 2) too
assert phoenix_sends(2, {"token": "x", "presence": pres()})["presence"]["activities"][0]["name"] == "Hollow Knight"

assert "Profile **Celeste** added" in cmd("profile add Celeste")
assert mine() is None, "new profile is empty and selected"
cmd("set appName Celeste")
assert mine()["name"] == "Celeste" and oncord_api.config("CustomRPC")["appID"] == ""
listing = cmd("profiles"); assert "1. Hollow Knight" in listing and "> 2. Celeste" in listing, listing
assert "Hollow Knight" in cmd("profile 1") and mine()["name"] == "Hollow Knight"
assert oncord_api.config("CustomRPC")["appID"] == "1234567890123456789"
cmd("profile celeste"); assert mine()["name"] == "Celeste"
assert "renamed" in cmd("profile rename Madeline")
assert ("add", "Add profile") in s.items()[1][1]["options"]
ids = dict((l, v) for v, l in s.defs["selectedProfileId"]["options"])
set_setting("CustomRPC", "selectedProfileId", ids["Hollow Knight"]); assert mine()["name"] == "Hollow Knight"
set_setting("CustomRPC", "selectedProfileId", "Madeline"); assert mine()["name"] == "Celeste"
set_setting("CustomRPC", "selectedProfileId", "add"); assert mine() is None and len(oncord_api.config("CustomRPC")["profiles"]) == 3
assert "deleted" in cmd("profile delete")
assert mine()["name"] == "Hollow Knight", "falls back to the first profile"
assert "deleted" in cmd("profile delete 2")
assert len(oncord_api.config("CustomRPC")["profiles"]) == 1
assert "No such profile" in cmd("profile 9")

cmd("unset details"); assert "details" not in mine()
cmd("unset url"); assert "streamLink" not in R.selected_profile()
assert "No field" in cmd("unset bogus")
assert "removed" in cmd("clear") and mine() is None

oncord_api.save_config("CustomRPC", {"name": "Old Game", "type": "watching", "details": "d",
                                     "url": "https://twitch.tv/o", "timer": True, "since": 5000})
a = mine()
assert a["name"] == "Old Game" and a["type"] == 3 and a["details"] == "d" and a["timestamps"] == {"start": 5000}, a
cfg = oncord_api.config("CustomRPC")
assert "name" not in cfg and cfg["profiles"][0]["streamLink"] == "https://twitch.tv/o"

assert "appName" in cmd("settings") and "enablePresence" in cmd("settings")
assert cmd("set name x").startswith("CustomRPC has no setting")
turn_on()
print("CustomRPC parity ok")
