# SPDX-License-Identifier: GPL-3.0-or-later
"""Tells you when a new device logs in to your account.

A reconnect sends READY again, so two checks are always MIN_INTERVAL apart: it mustn't look like polling. The very
first check only learns what is there. `known` in the config has the id hashes of the sessions seen last.
"""

import threading
import time

from oncord_api import api, config, define_settings, hooks, notify, save_config

NAME = "BetterSessions"
DESCRIPTION = "Tells you when a new device logs in to your account"
CATEGORY = "Privacy"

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

MIN_INTERVAL = 10  # minutes between two checks, whatever checkInterval says
state = {"loop": False, "checked": -1e9}  # checked: when, in time.monotonic()
lock = threading.Lock()


def fetch():
    """Your sessions, or None if Discord didn't tell."""
    status, data = api("GET", "/auth/sessions")
    if status != 200 or not isinstance(data, dict):
        return None
    return [s for s in data.get("user_sessions") or [] if isinstance(s, dict) and s.get("id_hash")]


def check():
    sessions = fetch()
    if sessions is None:
        return
    with lock:
        cfg = config(NAME)
        known = cfg.get("known")
        new = [s for s in sessions if s["id_hash"] not in known] if isinstance(known, list) else []
        cfg["known"] = sorted(s["id_hash"] for s in sessions)  # forgets the ones that are gone
        save_config(NAME, cfg)
    for s in new:
        ci = s.get("client_info") or {}
        notify(
            f"A device logged in to your account: {ci.get('os') or '?'} · {ci.get('platform') or '?'} · "
            f"{ci.get('location') or '?'}. Not you? Log it out in Discord's Settings, under Devices."
        )


def loop():
    try:
        while True:
            time.sleep(max(MIN_INTERVAL, SETTINGS.store.checkInterval) * 60)
            if not (hooks["plugin_enabled"](NAME) and SETTINGS.store.backgroundCheck):
                return  # switched off: the next READY starts it again
            if time.monotonic() - state["checked"] < MIN_INTERVAL * 60:
                continue  # a READY check just ran
            state["checked"] = time.monotonic()
            check()
    finally:
        with lock:
            state["loop"] = False


def on_dispatch(event, data):
    if event == "READY":
        if time.monotonic() - state["checked"] >= MIN_INTERVAL * 60:
            state["checked"] = time.monotonic()
            threading.Thread(target=check, daemon=True, name="oncord-bettersessions-check").start()
        with lock:
            start = SETTINGS.store.backgroundCheck and not state["loop"]
            state["loop"] = state["loop"] or start
        if start:
            threading.Thread(target=loop, daemon=True, name="oncord-bettersessions").start()
    return False
