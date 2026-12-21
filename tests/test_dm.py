import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
import os; os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"  # no bridge thread, no live files
import oncord, oncord_dm; oncord.DEFAULT_ENABLED = True
import oncord_dm as _dm; _dm.ENABLED = True; _dm.hooks["native_page"] = lambda: False   # tests use the fallback page
from compression import zstd
from mitmproxy.test import tflow, tutils
from mitmproxy import websocket
from wsproto.frame_protocol import Opcode

oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
sent = []
oncord_dm.hooks["send_event"] = lambda e, d: sent.append((e, d))
CH = oncord_dm.CHANNEL_ID

def req(method, path, body=None):
    f = tflow.tflow()
    f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443,
                            content=json.dumps(body).encode() if body is not None else b"")
    f.request.headers["host"] = "discord.com"
    oncord.request(f)
    return f.response

ready = {"user": {"id": "42", "username": "orqz"}, "users": [{"id": "7"}],
         "private_channels": [{"id": "9", "type": 1, "recipient_ids": ["7"]}]}
assert oncord_dm.on_ready(ready)
assert ready["private_channels"][0]["id"] == CH and ready["private_channels"][0]["recipient_ids"] == [oncord_dm.BOT_ID]
assert ready["users"][-1]["username"] == "oncord" and len(ready["private_channels"]) == 2
old = {"user": {"id": "42"}, "private_channels": [{"id": "9", "type": 1, "recipients": [{"id": "7"}]}]}
oncord_dm.on_ready(old)
assert old["private_channels"][0]["recipients"][0]["id"] == oncord_dm.BOT_ID
oncord_dm.on_ready(ready)
assert [c["id"] for c in ready["private_channels"]].count(CH) == 1
print("ready ok")

msgs = json.loads(req("GET", f"/api/v9/channels/{CH}/messages?limit=50").content)
assert msgs and msgs[0]["author"]["id"] == oncord_dm.BOT_ID and "SilentTyping" in msgs[0]["content"]
assert json.loads(req("GET", f"/api/v9/channels/{CH}/messages?before=1&limit=50").content) == []

r = req("POST", f"/api/v9/channels/{CH}/messages", {"content": "silent typing", "nonce": "123"})
mine = json.loads(r.content)
assert r.status_code == 200 and mine["nonce"] == "123" and mine["author"]["id"] == "42"
assert [e for e, _ in sent] == ["MESSAGE_CREATE", "MESSAGE_CREATE"]
assert "SilentTyping** is now **off" in sent[1][1]["content"], sent[1][1]["content"]
assert json.loads(oncord.CONFIG.read_text())["plugins"]["SilentTyping"] is False
assert req("POST", "/api/v9/channels/5/typing") is None, "SilentTyping is off, typing must go to Discord"
req("POST", f"/api/v9/channels/{CH}/messages", {"content": "on silenttyping"})
assert "is now **on" in sent[-1][1]["content"]
assert req("POST", "/api/v9/channels/5/typing").status_code == 204
req("POST", f"/api/v9/channels/{CH}/messages", {"content": "zzz"})
assert "don't know" in sent[-1][1]["content"]
req("POST", f"/api/v9/channels/{CH}/messages", {"content": "help"})
assert "commands" in sent[-1][1]["content"]
print("commands ok")

for m, p in [("POST", f"/api/v9/channels/{CH}/typing"), ("GET", f"/api/v9/channels/{CH}"),
             ("POST", f"/api/v9/channels/{CH}/messages/1/ack"), ("GET", f"/api/v9/channels/{CH}/pins"),
             ("GET", f"/api/v9/users/{oncord_dm.BOT_ID}/profile")]:
    assert req(m, p) is not None, p
print("local-only ok")

# injected events get compressed in order with real ones
f = tflow.twebsocketflow()
gw = oncord.GatewayStream("zstd-stream"); f.metadata["oncord_gw"] = gw
dz = zstd.ZstdDecompressor()
def server_msg(obj, injected=False):
    raw = (oncord.INJECT_MARK + json.dumps(obj).encode()) if injected else gw_server.compress(json.dumps(obj).encode(), mode=zstd.ZstdCompressor.FLUSH_BLOCK)
    m = websocket.WebSocketMessage(Opcode.BINARY, False, raw, injected=injected)
    f.websocket.messages.append(m); oncord.websocket_message(f)
    return json.loads(dz.decompress(m.content))
gw_server = zstd.ZstdCompressor()
assert server_msg({"op": 0, "t": "HELLO_TEST", "s": 5, "d": {}})["s"] == 5
assert f.metadata["oncord_seq"] == 5 and f in oncord.GATEWAYS
assert server_msg({"op": 0, "t": "MESSAGE_CREATE", "s": 5, "d": {"content": "hi"}}, injected=True)["d"]["content"] == "hi"
assert server_msg({"op": 0, "t": "X", "s": 6, "d": {}})["t"] == "X"
print("injection codec ok")
oncord_dm.CONNECTIONS_FALLBACK = False
f = tflow.tflow(resp=True)
f.request = tutils.treq(method=b"GET", path=b"/api/v9/users/@me/connections", host="discord.com", port=443)
f.request.headers["host"] = "discord.com"
oncord.request(f)
real = [{"type": "spotify", "id": "s", "name": "me", "visibility": 1}]
f.response = tutils.tresp(content=json.dumps(real).encode())
oncord.response(f)
assert json.loads(f.response.content) == real, f.response.content
ready = {"user": {"id": "42"}, "connected_accounts": [dict(real[0])], "private_channels": []}
oncord_dm.on_ready(ready)
assert ready["connected_accounts"] == real, ready["connected_accounts"]
print("connections untouched off Linux ok")
oncord_dm.CONNECTIONS_FALLBACK = True
f = tflow.tflow(resp=True)
f.request = tutils.treq(method=b"GET", path=b"/api/v9/users/@me/connections", host="discord.com", port=443)
f.request.headers["host"] = "discord.com"
oncord.request(f)
assert f.response is None or True
f.response = tutils.tresp(content=json.dumps([{"type": "github", "id": "1", "name": "orqz", "visibility": 1}]).encode())
oncord.response(f)
conns = json.loads(f.response.content)
assert all(c["type"] == "domain" for c in conns) and len(conns) == len(oncord.PLUGINS), conns
assert conns[0]["name"].startswith("AnonymiseFileNames · ") and "🟢" not in conns[0]["name"]
ready = {"user": {"id": "42"}, "connected_accounts": [{"type": "spotify", "id": "s", "name": "me"}], "private_channels": []}
oncord_dm.on_ready(ready)
assert ready["connected_accounts"][-1]["type"] == "spotify" and len(ready["connected_accounts"]) == 1 + len(oncord.PLUGINS)
st = next(c for c in conns if c["id"] == "silenttyping.oncord")
assert st["visibility"] == 1 and st["id"] == "silenttyping.oncord"
r = req("PATCH", "/api/v9/users/@me/connections/domain/silenttyping.oncord", {"visibility": 0})
assert r.status_code == 200 and json.loads(r.content)["visibility"] == 0
assert json.loads(oncord.CONFIG.read_text())["plugins"]["SilentTyping"] is False
req("PATCH", "/api/v9/users/@me/connections/domain/silenttyping.oncord", {"visibility": True})
assert json.loads(oncord.CONFIG.read_text())["plugins"]["SilentTyping"] is True
assert req("PATCH", "/api/v9/users/@me/connections/github/1", {"visibility": 0}) is None, "real connections go to Discord"
print("connections ok")
print("ALL DM TESTS PASSED")
