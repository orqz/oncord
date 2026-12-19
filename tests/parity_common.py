import json, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
import oncord  # noqa: E402
oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
import oncord_api, oncord_dm  # noqa: E402
oncord_dm.ENABLED = True
oncord_dm.hooks["native_page"] = lambda: False
from mitmproxy.test import tflow, tutils  # noqa: E402

P = {p.NAME: p for p in oncord.PLUGINS}
ME = "42"
oncord_dm.me["id"] = ME
sent = []    # events pushed to Phoenix: (event, data)
notes = []
oncord_api.hooks["send_event"] = lambda e, d: sent.append((e, d))
oncord_api.hooks["notify"] = notes.append


def _touch():
    t = time.time_ns() + 10**9
    os.utime(oncord.CONFIG, ns=(t, t))


def turn_on(*names):
    """Only these plugins on; plugin settings are reset to their defaults."""
    oncord.CONFIG.write_text(json.dumps({"plugins": {n: True for n in names}}))
    _touch()


def set_setting(plugin, key, value):
    P[plugin].SETTINGS.set(key, value)
    _touch()


def send(method, path, body=None):
    """Run a request through the whole proxy; returns (flow, body Discord would get)."""
    f = tflow.tflow()
    f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443)
    f.request.headers["host"] = "discord.com"
    f.request.content = b""
    if body is not None:
        f.request.headers["content-type"] = "application/json"
        f.request.content = json.dumps(body).encode()
    oncord.request(f)
    out = json.loads(f.request.content) if f.request.content else None
    return f, out


def answer(path, data, method="GET"):
    """Run a Discord answer through the proxy's response hook; returns what Phoenix gets."""
    f = tflow.tflow(resp=True)
    f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443)
    f.request.headers["host"] = "discord.com"
    oncord.request(f)
    f.response = tutils.tresp(status_code=200, content=json.dumps(data).encode())
    f.response.headers["content-type"] = "application/json"
    oncord.response(f)
    return json.loads(f.response.content)


def dispatch(event, data):
    for p in oncord.active_plugins():
        if oncord._call(p, "on_dispatch", event, data) is oncord_api.DROP:
            return oncord_api.DROP
    return data
