import asyncio
import importlib.util
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
import zlib
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from mitmproxy import ctx, http

try:
    from compression import zstd  # Python 3.14+
except ImportError:  # pragma: no cover
    zstd = None

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
import oncord_api  # noqa: E402
import oncord_dm  # noqa: E402
import oncord_native  # noqa: E402
import launcher  # noqa: E402
import updater  # noqa: E402

DEFAULT_ENABLED = False
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "oncord" / "settings.json"
LOG_FILE = Path.home() / ".local/share/oncord/oncord.log"

log = logging.getLogger("oncord")
if not log.handlers:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    h = logging.FileHandler(LOG_FILE)
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
    log.addHandler(h)
    log.setLevel(logging.INFO)
    log.propagate = False


def load_settings():
    try:
        return json.loads(CONFIG.read_text())
    except FileNotFoundError:
        return {"plugins": {}}
    except Exception as e:
        log.error("settings.json is broken (%s), using defaults", e)
        return {"plugins": {}}


def load_plugins():
    plugins = []
    for path in sorted((ROOT / "plugins").glob("*.py")):
        if path.name.startswith("_"):
            continue
        spec = importlib.util.spec_from_file_location(f"oncord_plugin_{path.stem}", path)
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        except Exception:
            log.exception("plugin %s failed to load", path.name)
            continue
        if not hasattr(mod, "NAME"):
            mod.NAME = path.stem
        plugins.append(mod)
        log.info("plugin loaded: %s - %s", mod.NAME, getattr(mod, "DESCRIPTION", ""))
    return plugins


PLUGINS = load_plugins()

_settings_cache = {"mtime": None, "data": {"plugins": {}}}


def settings():
    try:
        mtime = CONFIG.stat().st_mtime_ns
    except FileNotFoundError:
        mtime = None
    if mtime != _settings_cache["mtime"]:
        _settings_cache["mtime"] = mtime
        _settings_cache["data"] = load_settings()
        on = [p.NAME for p in PLUGINS if is_enabled(p, _settings_cache["data"])]
        log.info("settings loaded, plugins on: %s", ", ".join(on) or "none")
    return _settings_cache["data"]


def is_enabled(plugin, data):
    return bool(data.get("plugins", {}).get(plugin.NAME, getattr(plugin, "ENABLED_BY_DEFAULT", DEFAULT_ENABLED)))


def active_plugins():
    data = settings()
    return [p for p in PLUGINS if is_enabled(p, data)]


def debug():
    return bool(settings().get("debug"))


def set_plugin(name, on):
    data = load_settings()
    data.setdefault("plugins", {})[name] = on
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(CONFIG)
    log.info("%s turned %s", name, "on" if on else "off")
    if any(getattr(p, "NAME", None) == name and hasattr(p, "on_send") for p in PLUGINS):
        resend_presence()


GATEWAYS = set()
INJECT_MARK = b"\x00oncord-inject\x00"


def mitm_loop():
    if LOOP is not None:
        return LOOP
    try:
        return ctx.master.event_loop
    except Exception:
        return None


def send_event(event, data):
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        running = None
    loop = mitm_loop()
    if loop is not None and running is not loop:
        loop.call_soon_threadsafe(send_event, event, data)
        return
    for flow in list(GATEWAYS):
        payload = {"op": 0, "t": event, "s": flow.metadata.get("oncord_seq"), "d": data}
        raw = INJECT_MARK + json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()
        try:
            ctx.master.commands.call("inject.websocket", flow, True, raw, False)
        except Exception:
            log.exception("could not send %s to Phoenix", event)


LAST_PRESENCE = {}


def apply_send(op, d):
    changed = False
    for p in active_plugins():
        if _call(p, "on_send", op, d):
            changed = True
    return changed


LOOP = None


def resend_presence():
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        running = None
    loop = mitm_loop()
    if loop is not None and running is not loop:
        loop.call_soon_threadsafe(_resend_presence)
    else:
        _resend_presence()


def _resend_presence():
    if not LAST_PRESENCE:
        return
    d = json.loads(json.dumps(LAST_PRESENCE))
    apply_send(3, d)
    raw = json.dumps({"op": 3, "d": d}, separators=(",", ":"), ensure_ascii=False).encode()
    for flow in list(GATEWAYS):
        try:
            ctx.master.commands.call("inject.websocket", flow, False, raw, True)
        except Exception:
            log.exception("could not resend presence")


def save_config(name, cfg):
    data = load_settings()
    data.setdefault("config", {})[name] = cfg
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(CONFIG)


def set_ui(key, value):
    data = load_settings()
    data.setdefault("ui", {})[key] = value
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(CONFIG)


def plugin_settings(plugin):
    s = getattr(plugin, "SETTINGS", None)
    return s if isinstance(s, oncord_api.PluginSettings) else None


def show_value(d, value):
    if d["type"] == "bool":
        return "on" if value else "off"
    if d["type"] == "select":
        return dict(d["options"]).get(value, value)
    return value if value != "" else "(empty)"


def settings_text(plugin, s):
    lines = [f"**{plugin.NAME} settings**"]
    for key, d, value in s.items():
        extra = ""
        if d["type"] == "select":
            extra = " (" + ", ".join(f"`{v}`" for v, _l in d["options"]) + ")"
        lines.append(f"`{key}` = **{show_value(d, value)}**{extra}: {d.get('description', '')}")
    lines.append(f"Change one with `{plugin.NAME.lower()} set <setting> <value>`.")
    return "\n".join(lines)


def settings_command(plugin, args):
    s = plugin_settings(plugin)
    words = args.strip().split(maxsplit=2)
    if s is None or not words or words[0].lower() not in ("settings", "set", "options"):
        return None
    if words[0].lower() != "set":
        return settings_text(plugin, s)
    if len(words) < 2:
        return f"Use `{plugin.NAME.lower()} set <setting> <value>`."
    key = next((k for k in s.defs if k.lower() == words[1].lower()), None)
    if key is None:
        if hasattr(plugin, "on_command"):
            answer = _call(plugin, "on_command", args)
            if answer is not None:
                return answer
        return f"{plugin.NAME} has no setting `{words[1]}`. " + ", ".join(f"`{k}`" for k in s.defs)
    try:
        value = s.set(key, words[2] if len(words) > 2 else "")
    except ValueError as e:
        return f"`{key}` must be {e}."
    log.info("%s.%s set to %r", plugin.NAME, key, value)
    return f"**{plugin.NAME}** `{key}` is now **{show_value(s.defs[key], value)}**."


def plugin_command(name, args):
    for p in PLUGINS:
        if p.NAME != name:
            continue
        answer = settings_command(p, args)
        if answer is not None:
            return answer
        if hasattr(p, "on_command"):
            return _call(p, "on_command", args)
    return None


def plugin_setting_rows():
    rows = []
    for p in PLUGINS:
        s = plugin_settings(p)
        if s is None:
            continue
        for key, d, value in s.items():
            rows.append((p.NAME, key, d["type"], value, d.get("label", key), d.get("description", ""),
                         d.get("options", [])))
    return rows


def set_plugin_setting(name, key, value):
    for p in PLUGINS:
        s = plugin_settings(p)
        if p.NAME == name and s is not None and key in s.defs:
            try:
                s.set(key, value)
                log.info("%s.%s set to %r", name, key, value)
            except ValueError as e:
                log.warning("%s.%s: bad value %r (%s)", name, key, value, e)
            return


oncord_dm.hooks.update(
    plugins=lambda: [(p.NAME, getattr(p, "DESCRIPTION", ""), is_enabled(p, settings())) for p in PLUGINS],
    set_plugin=set_plugin,
    send_event=send_event,
    command=plugin_command,
    ui=lambda: settings().get("ui", {}),
    set_ui=set_ui,
)


def settings_mtime():
    try:
        return CONFIG.stat().st_mtime_ns
    except FileNotFoundError:
        return None


oncord_native.hooks.update(plugins=oncord_dm.hooks["plugins"], set_plugin=set_plugin, log=log)
oncord_dm.hooks["native_page"] = oncord_native.active


def options():
    data = settings()
    return [
        ("auto_update", "Update oncord automatically",
         "Download new oncord versions by itself; they're used the next time you start oncord",
         bool(data.get("auto_update", True))),
        ("launcher", "Open oncord when I start Discord",
         "Your normal Discord shortcut opens Discord with oncord. Off puts it back as it was",
         launcher.enabled()),
        ("debug", "Debug logging", "Log every request and gateway event name to oncord.log",
         bool(data.get("debug"))),
    ]


def set_option(key, on):
    if key == "animated_logo":
        oncord_dm.logo_command(on)
    elif key == "launcher":
        try:
            for line in (launcher.inject() if on else launcher.uninject()):
                log.info("launcher: %s", line)
        except Exception as e:
            log.warning("launcher: couldn't %s: %s", "inject" if on else "uninject", e)
    elif key in ("debug", "auto_update"):
        data = load_settings()
        data[key] = on
        tmp = CONFIG.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        tmp.replace(CONFIG)
    log.info("option %s turned %s", key, "on" if on else "off")
    if key == "auto_update" and on:
        threading.Thread(target=updater.check_once, daemon=True).start()


def open_path(target):
    target = str(target)
    if os.name == "nt":
        os.startfile(target)  # noqa: S606
    else:
        import subprocess
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", target],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def restart_discord():
    root = updater.ROOT
    if os.name == "nt":
        exe = root / "oncord.exe"
        # a fresh PyInstaller environment for it (see windows/oncord.py)
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        subprocess.Popen([str(exe), "restart"], close_fds=True, env=env,
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW)
    else:
        subprocess.Popen(["bash", str(root / "oncord"), "--restart", str(os.getpid())],
                         start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


PAGE_ACTIONS = {
    "open_settings": lambda: open_path(CONFIG.parent),
    "open_logs": lambda: open_path(LOG_FILE.parent),
    "open_source": lambda: open_path("https://github.com/orqz/oncord"),
    "check_updates": lambda: threading.Thread(target=updater.check_once, daemon=True).start(),
    "apply_update": lambda: threading.Thread(target=updater.apply_now, daemon=True).start(),
}


def page_action(name):
    run = PAGE_ACTIONS.get(name)
    if not run:
        return
    try:
        run()
        log.info("page: %s", name)
    except Exception as e:
        log.warning("page: couldn't %s: %s", name, e)


oncord_native.hooks.update(options=options, set_option=set_option, about=updater.about_lines,
                           plugin_settings=plugin_setting_rows, set_plugin_setting=set_plugin_setting,
                           plugin_action=plugin_command, action=page_action)
if "pytest" not in sys.modules and not os.environ.get("ONCORD_NO_NATIVE_BRIDGE"):
    oncord_native.start(settings_mtime)

updater.hooks.update(
    enabled=lambda: bool(settings().get("auto_update", True)),
    notify=lambda text: oncord_dm.notify(text),
    restart=restart_discord,
    changed=lambda: oncord_native.write_state(),
    log=log,
)
if "pytest" not in sys.modules and not os.environ.get("ONCORD_NO_NATIVE_BRIDGE"):
    updater.start()
    log.info("oncord v%s (%s install)", updater.current_version(), updater.install_kind())

oncord_api.hooks.update(
    send_event=send_event,
    notify=oncord_dm.notify,
    settings=settings,
    save_config=save_config,
    my_id=lambda: oncord_dm.me.get("id") if oncord_dm.me.get("id") != "0" else None,
    resend_presence=lambda: resend_presence(),
    log=lambda text: log.info("%s", text),
)


def _call(plugin, fn, *args):
    f = getattr(plugin, fn, None)
    if f is None:
        return None
    try:
        return f(*args)
    except Exception:
        log.exception("plugin %s crashed in %s", getattr(plugin, "NAME", plugin), fn)
        return None


class GatewayStream:

    def __init__(self, compress):
        self.compress = compress
        if compress == "zlib-stream":
            self.inflate = zlib.decompressobj()
            self.deflate = zlib.compressobj()
        elif compress == "zstd-stream":
            self.inflate = zstd.ZstdDecompressor()
            self.deflate = zstd.ZstdCompressor()
        self.buf = b""

    def decode(self, data: bytes):
        if self.compress is None:
            return data
        if self.compress == "zlib-stream":
            self.buf += data
            if not self.buf.endswith(b"\x00\x00\xff\xff"):
                return None
            out = self.inflate.decompress(self.buf)
            self.buf = b""
            return out
        return self.inflate.decompress(data)

    def encode(self, text: bytes) -> bytes:
        if self.compress is None:
            return text
        if self.compress == "zlib-stream":
            return self.deflate.compress(text) + self.deflate.flush(zlib.Z_SYNC_FLUSH)
        return self.deflate.compress(text, mode=zstd.ZstdCompressor.FLUSH_BLOCK)


def is_gateway(flow: http.HTTPFlow) -> bool:
    return flow.request.host.startswith("gateway") and flow.request.host.endswith(".discord.gg")


API_RE = re.compile(r"^/api/v\d+")


def request(flow: http.HTTPFlow):
    host = flow.request.host_header
    if host:
        flow.request.host = host.split(":")[0]
        flow.request.port = 443
        flow.request.scheme = "https"

    if is_gateway(flow):
        q = parse_qs(urlparse(flow.request.path).query)
        compress = (q.get("compress") or [None])[0]
        if compress in (None, "zlib-stream") or (compress == "zstd-stream" and zstd):
            flow.metadata["oncord_gw"] = GatewayStream(compress)
        else:
            log.error("unsupported gateway compression %s; gateway plugins off", compress)
        log.info("gateway connect %s (compress=%s)", flow.request.pretty_url, compress)
        return

    req = flow.request
    if req.host != "discord.com" and not req.host.endswith(".discord.com"):
        res = oncord_dm.on_cdn_request(req)
        for p in active_plugins() if res is None else ():
            res = _call(p, "on_cdn", req)
            if res is not None:
                break
        if res is not None:
            flow.response = res
        return
    req.oncord_path = API_RE.sub("", req.path.split("?")[0])  # "/channels/123/typing"
    oncord_api.remember_headers(req)
    if debug():
        log.info("REQ %s %s %s", req.method, req.host, req.path.split("?")[0])
    try:
        res = oncord_dm.on_request(req)
    except Exception:
        log.exception("oncord DM crashed on %s %s", req.method, req.path)
        res = None
    if res is not None:
        flow.response = res
        return
    for p in active_plugins():
        res = _call(p, "on_request", req)
        if res is not None:
            log.info("%s answered %s %s -> %s", getattr(p, "NAME", "?"), req.method, req.path, res.status_code)
            flow.response = res
            return


def response(flow: http.HTTPFlow):
    req = flow.request
    if (req.method == "GET" and getattr(req, "oncord_path", None) == "/users/@me/connections"
            and flow.response.status_code == 200):
        try:
            conns = flow.response.json()
            if oncord_dm.on_connections_response(conns, only_plugins=True):
                flow.response.text = json.dumps(conns)
        except Exception:
            log.exception("could not add oncord switches to Connections")

    res = flow.response
    if (res is None or getattr(req, "oncord_path", None) is None or res.status_code >= 300
            or "json" not in res.headers.get("content-type", "")):
        return
    wanted = [p for p in active_plugins() if hasattr(p, "on_response")]
    if not wanted:
        return
    try:
        data = res.json()
    except Exception:
        return
    changed = False
    for p in wanted:
        if _call(p, "on_response", req, data):
            changed = True
    if changed:
        res.text = json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def responseheaders(flow: http.HTTPFlow):
    if flow.response:
        flow.response.headers.pop("alt-svc", None)
        if not flow.request.host.endswith("discord.com"):
            flow.response.stream = True


def websocket_message(flow: http.HTTPFlow):
    gw = flow.metadata.get("oncord_gw")
    msg = flow.websocket.messages[-1]
    if msg.from_client and gw is not None and debug():
        try:
            log.info("GW client->discord op=%s", json.loads(msg.content).get("op"))
        except Exception:
            log.info("GW client->discord (%d bytes, not json)", len(msg.content))
    global LOOP
    if LOOP is None:
        try:
            LOOP = asyncio.get_running_loop()
        except RuntimeError:
            pass
    if gw is not None and msg.from_client and not msg.injected:
        on_client_message(msg)
    if gw is None or msg.from_client:
        return
    if msg.injected:
        if msg.content.startswith(INJECT_MARK):
            msg.content = gw.encode(msg.content[len(INJECT_MARK):])
        return
    GATEWAYS.add(flow)
    try:
        text = gw.decode(msg.content)
    except Exception:
        log.exception("gateway decode failed; connection will likely break")
        return
    if text is None:
        msg.content = b""
        msg.drop()
        return

    out = text
    try:
        payload = json.loads(text)
    except Exception:
        payload = None
    if isinstance(payload, dict) and payload.get("op") == 0:
        event = payload.get("t")
        if payload.get("s") is not None:
            flow.metadata["oncord_seq"] = payload["s"]
        changed = False
        if event == "READY":
            try:
                changed = oncord_dm.on_ready(payload.get("d"))
            except Exception:
                log.exception("oncord DM could not add itself to READY")
        if event == "RESUMED":
            try:
                oncord_dm.push_logo()
            except Exception:
                log.exception("could not send oncord's logo")
        for p in active_plugins():
            r = _call(p, "on_dispatch", event, payload.get("d"))
            if r is oncord_api.DROP:
                log.info("%s dropped %s", getattr(p, "NAME", "?"), event)
                msg.drop()
                return
            if r:
                changed = True
        if debug():
            log.info("GW event %s%s", event, " (changed by plugin)" if changed else "")
        if changed:
            out = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()

    msg.content = gw.encode(out)


def on_client_message(msg):
    try:
        payload = json.loads(msg.content)
    except Exception:
        return
    if not isinstance(payload, dict) or not isinstance(payload.get("d"), dict):
        return
    op, d = payload.get("op"), payload["d"]
    presence = oncord_api.presence_of(op, d)
    if presence is not None:
        LAST_PRESENCE.clear()
        LAST_PRESENCE.update(json.loads(json.dumps(presence)))
    if apply_send(op, d):
        msg.content = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()


def websocket_end(flow: http.HTTPFlow):
    GATEWAYS.discard(flow)
