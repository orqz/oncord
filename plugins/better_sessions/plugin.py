# SPDX-License-Identifier: GPL-3.0-or-later

import datetime
import threading
import time

from oncord_api import api, config, define_settings, hooks, notify, save_config

NAME = "BetterSessions"
DESCRIPTION = "Tells you when a new device logs in to your account"
CATEGORY = "Privacy"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(
    NAME,
    {
        "backgroundCheck": {
            "type": "bool",
            "label": "Watch for new logins",
            "description": "Looks again while Discord runs, not only when it starts",
            "default": False,
        },
        "checkInterval": {
            "type": "number",
            "label": "Check every",
            "description": "Minutes between two looks for new logins",
            "default": 20,
        },
    },
)

SHORT = 8
MIN_INTERVAL = 10  # minutes between two checks, whatever checkInterval says
USAGE = "Use: sessions list · sessions logout <id> · sessions rename <id> <name>"
state = {"current": None, "loop": False, "checked": -1e9}
lock = threading.Lock()


def store():
    cfg = config(NAME)
    names = cfg.get("names") if isinstance(cfg.get("names"), dict) else {}
    known = cfg.get("known") if isinstance(cfg.get("known"), list) else None
    return cfg, names, known


def default_name(s):
    ci = s.get("client_info") or {}
    return f"{ci.get('os') or 'Unknown OS'} · {ci.get('platform') or 'Unknown client'}"


def name_of(s, names):
    custom = names.get(s.get("id_hash"))
    return f"{custom}*" if custom else default_name(s)


def when(s):
    t = s.get("approx_last_used_time")
    try:
        d = datetime.datetime.fromisoformat(str(t).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=datetime.UTC)
        return f"<t:{int(d.timestamp())}:R>"
    except (TypeError, ValueError):
        return "some time ago"


def fetch():
    status, data = api("GET", "/auth/sessions")
    if status != 200 or not isinstance(data, dict):
        return None, f"Couldn't get your sessions (Discord said {status or 'nothing'})."
    return [s for s in data.get("user_sessions") or [] if isinstance(s, dict) and s.get("id_hash")], None


def find(sessions, prefix):
    hits = [s for s in sessions if s["id_hash"].startswith(prefix)]
    if not hits:
        hits = [s for s in sessions if s["id_hash"].lower().startswith(prefix.lower())]
    if not hits:
        return None, f"No session starts with `{prefix}`."
    if len(hits) > 1:
        return None, f"`{prefix}` matches {len(hits)} sessions, type more of the id."
    return hits[0], None


def listing(sessions, names):
    if not sessions:
        return "No sessions."
    sessions = sorted(sessions, key=lambda s: str(s.get("approx_last_used_time") or ""), reverse=True)
    lines = [f"**Sessions** ({len(sessions)})"]
    for s in sessions:
        ci = s.get("client_info") or {}
        here = " · **this one**" if s["id_hash"] == state["current"] else ""
        lines.append(
            f"`{s['id_hash'][:SHORT]}` **{name_of(s, names)}** · {ci.get('location') or 'Unknown location'}"
            f" · {when(s)}{here}"
        )
    lines.append(USAGE)
    return "\n".join(lines)


def logout(sessions, prefix):
    s, err = find(sessions, prefix)
    if err:
        return err
    if s["id_hash"] == state["current"]:
        return "That's the session you're using now. Log out from Discord itself for that one."
    status, data = api("POST", "/auth/sessions/logout", {"session_id_hashes": [s["id_hash"]]})
    if status in (200, 204):
        with lock:
            cfg, names, known = store()
            names.pop(s["id_hash"], None)
            cfg["names"] = names
            if known is not None:
                cfg["known"] = [h for h in known if h != s["id_hash"]]
            save_config(NAME, cfg)
        return f"Logged out **{name_of(s, {})}** (`{s['id_hash'][:SHORT]}`)."
    code = data.get("code") if isinstance(data, dict) else None
    if status == 401 and code in (60003, 60008) or (isinstance(data, dict) and data.get("mfa")):
        return "Discord wants your password or 2FA code for this. Log it out from Discord's Settings > Devices."
    why = data.get("message") if isinstance(data, dict) else None
    return f"Couldn't log it out (Discord said {status or 'nothing'}" + (f": {why})." if why else ").")


def rename(sessions, prefix, new):
    s, err = find(sessions, prefix)
    if err:
        return err
    with lock:
        cfg, names, _known = store()
        if new:
            names[s["id_hash"]] = new
        else:
            names.pop(s["id_hash"], None)
        cfg["names"] = names
        save_config(NAME, cfg)
    return f"`{s['id_hash'][:SHORT]}` is now **{name_of(s, names)}**."


def check():
    sessions, err = fetch()
    if err:
        return
    with lock:
        cfg, names, known = store()
        hashes = [s["id_hash"] for s in sessions]
        new = [] if known is None else [s for s in sessions if s["id_hash"] not in known]
        cfg["known"] = sorted(hashes)  # forgets the ones that are gone
        save_config(NAME, cfg)
    for s in new:
        ci = s.get("client_info") or {}
        notify(
            f"A device logged in to your account: {ci.get('os') or '?'} · {ci.get('platform') or '?'} · "
            f"{ci.get('location') or '?'}. Not you? Log it out in Discord's Settings, under Devices."
        )


def active():
    data = hooks["settings"]()
    return bool(data.get("plugins", {}).get(NAME, ENABLED_BY_DEFAULT))


def loop():
    try:
        while True:
            minutes = SETTINGS.store.checkInterval
            try:
                minutes = max(float(MIN_INTERVAL), float(minutes))
            except (TypeError, ValueError):
                minutes = 20.0
            time.sleep(minutes * 60)
            if not (active() and SETTINGS.store.backgroundCheck):
                return  # switched off: the next READY starts it again
            if time.monotonic() - state["checked"] < MIN_INTERVAL * 60:
                continue  # a READY check just ran
            state["checked"] = time.monotonic()
            check()
    finally:
        with lock:
            state["loop"] = False


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        state["current"] = data.get("auth_session_id_hash") or state["current"]
        if time.monotonic() - state["checked"] >= MIN_INTERVAL * 60:
            state["checked"] = time.monotonic()
            threading.Thread(target=check, daemon=True, name="oncord-bettersessions-check").start()
        with lock:
            start = SETTINGS.store.backgroundCheck and not state["loop"]
            state["loop"] = state["loop"] or start
        if start:
            threading.Thread(target=loop, daemon=True, name="oncord-bettersessions").start()
    return False


def on_command(args):
    words = args.split(maxsplit=2)
    cmd = words[0].lower() if words else ""
    if cmd in ("list", "ls", "show"):
        words, cmd = [], ""
    if cmd not in ("", "logout", "rename"):
        return USAGE
    if cmd and len(words) < 2:
        return USAGE
    sessions, err = fetch()
    if err:
        return err
    if cmd == "logout":
        return logout(sessions, words[1])
    if cmd == "rename":
        return rename(sessions, words[1], words[2].strip() if len(words) > 2 else "")
    _cfg, names, _known = store()
    return listing(sessions, names)
