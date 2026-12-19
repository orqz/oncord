import sys, pathlib, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch  # noqa: F401

PI = "PlatformIndicators"
pi = P[PI]
pi.FILE = pathlib.Path(tempfile.mkdtemp()) / "native-platforms.txt"   # never your real file
turn_on(PI)

assert pi.DESCRIPTION == "Adds platform indicators (Desktop, Mobile, Web...) to users"
d = pi.SETTINGS.defs
assert d["list"]["description"] == "Show indicators in the member list"
assert d["badges"]["description"] == "Show indicators in user profiles, as badges"
assert d["messages"]["description"] == "Show indicators inside messages"
assert d["colorMobileIndicator"]["description"] == "Whether to make the mobile indicator match the color of the user status."
assert all(pi.SETTINGS.get(k) is True for k in d) and all(v["type"] == "bool" and v["label"] for v in d.values())

# READY: you, a friend, a bot; your sessions give your own icons
dispatch("READY", {
    "user": {"id": ME, "username": "me"},
    "users": [{"id": "7", "username": "bob"}, {"id": "8", "username": "robo", "bot": True}],
    "private_channels": [{"id": "50", "type": 1, "recipient_ids": ["7"]}, {"id": "51", "type": 1, "recipient_ids": ["8"]}],
    "merged_presences": {"friends": [
        {"user_id": "7", "status": "online", "client_status": {"desktop": "online", "mobile": "idle"}},
        {"user_id": "8", "status": "online", "client_status": {"desktop": "online"}},
        {"user_id": ME, "status": "dnd", "client_status": {"web": "dnd"}},   # ignored: sessions win
    ]},
    "sessions": [
        {"session_id": "all", "status": "online", "client_info": {"client": "unknown", "os": "unknown"}},
        {"session_id": "a", "status": "online", "client_info": {"client": "desktop", "os": "linux"}},
        {"session_id": "b", "status": "idle", "client_info": {"client": "desktop", "os": "windows"}},
        {"session_id": "c", "status": "dnd", "client_info": {"client": "mobile", "os": "android"}},
        {"session_id": "d", "status": "idle", "client_info": {"client": "mobile", "os": "ios"}},
    ],
})
text = pi.FILE.read_text().splitlines()
assert "7\tdesktop:online mobile:idle" in text and "50\tdesktop:online mobile:idle" in text, text
assert not any(l.startswith(("8\t", "51\t")) for l in text), "bots get no icons"
assert f"{ME}\tdesktop:online mobile:idle" in text, text   # online beats idle, idle beats dnd; unknown skipped

# SESSIONS_REPLACE: your sessions change
dispatch("SESSIONS_REPLACE", [{"session_id": "x", "status": "idle", "client_info": {"client": "web", "os": "linux"}}])
assert f"{ME}\tweb:idle" in pi.FILE.read_text().splitlines()
# a presence for yourself doesn't override them
dispatch("PRESENCE_UPDATE", {"user": {"id": ME}, "status": "online", "client_status": {"desktop": "online"}})
assert f"{ME}\tweb:idle" in pi.FILE.read_text().splitlines()

# a bot learned later (member list) loses its icons
dispatch("PRESENCE_UPDATE", {"user": {"id": "9"}, "status": "online", "client_status": {"web": "online"}})
assert "9\tweb:online" in pi.FILE.read_text().splitlines()
dispatch("GUILD_MEMBER_LIST_UPDATE", {"ops": [{"op": "SYNC", "items": [{"member": {
    "user": {"id": "9", "username": "hook", "bot": True}, "presence": {"status": "online", "client_status": {"web": "online"}}}}]}]})
assert not any(l.startswith("9\t") for l in pi.FILE.read_text().splitlines())

# all three places off: nothing drawn (file empty); back on: written again
for k in ("list", "badges", "messages"):
    set_setting(PI, k, False)
assert pi.FILE.read_text() == ""
set_setting(PI, "messages", True)
assert "7\tdesktop:online mobile:idle" in pi.FILE.read_text().splitlines()
set_setting(PI, "colorMobileIndicator", False)
assert pi.SETTINGS.store.colorMobileIndicator is False

# the file format is unchanged: "id<TAB>device:status ..." with only the four known devices
for line in pi.FILE.read_text().splitlines():
    key, rest = line.split("\t")
    assert key.isdigit() and all(w.split(":")[0] in pi.DEVICES for w in rest.split())
print("PlatformIndicators parity ok")
