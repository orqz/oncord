# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows a small Spotify player above the account row.

The song comes from the Spotify activity Discord already sends. Discord drops it on pause, so the player then stays for
PAUSED_FOR. Only a click ("panel next") asks Spotify for something, and Discord for the token of your connected account.
The player API needs Spotify Premium.
"""

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import chat_rows
from logs import log, what
from oncord_api import api, define_settings, my_id, notify, presence_of, spotify_in, user_action

NAME = "SpotifyControls"
DESCRIPTION = "Shows a small Spotify player above your account"
SETUP = "connect Spotify to your Discord account"
CATEGORY = "Utility"
NATIVE = True
RESTART_NEEDED = False

API_BASE = "https://api.spotify.com/v1/me/player"
TIMEOUT = 10
TOKEN_TTL = 50 * 60
BUTTONS = ("prev", "toggle", "next", "shuffle", "repeat")
REPEAT_NEXT = {"off": "context", "context": "track", "track": "off"}


def _fold(on):
    FILE.option("folded", int(on))
    FILE.write()


SETTINGS = define_settings(
    NAME,
    {
        "folded": {
            "type": "bool",
            "label": "Small player",
            "description": "Shows one slim line, like clicking the arrow on the player",
            "default": False,
            "on_change": _fold,
        },
        "previousButtonRestartsTrack": {
            "type": "bool",
            "label": "Back restarts the song first",
            "description": "Starts the song over when you press back after the first 3 seconds",
            "default": True,
        },
    },
)

MAX_ERROR = 65536  # bytes of an error's text that are read
_told = {"premium": False}  # the notice was shown
token = {"account": None, "value": None, "at": 0.0}


def spotify(method, url, bearer):
    """(status, parsed JSON or None), of an error too. Status 0: no answer."""
    r = urllib.request.Request(
        url,
        method=method,
        data=b"" if method in ("PUT", "POST") else None,
        headers={"authorization": "Bearer " + bearer, "content-length": "0"},
    )
    try:
        with urllib.request.urlopen(r, timeout=TIMEOUT) as res:
            raw = res.read()
            if method != "GET":  # those answer with text that isn't JSON, if anything
                return res.status, None
            return res.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read(MAX_ERROR))
        except (OSError, ValueError):
            return e.code, None
    except (OSError, ValueError) as e:
        log.warning("SpotifyControls: no answer from Spotify (%s)", what(e))
        return 0, None


def access_token(fresh=False):
    """The token Discord keeps for your connected Spotify account: (token, None) or (None, why).
    SpotifyShareCommands uses it too."""
    if not fresh and token["value"] and time.monotonic() - token["at"] < TOKEN_TTL:
        return token["value"], None
    if not token["account"]:
        status, conns = api("GET", "/users/@me/connections")
        if status != 200 or not isinstance(conns, list):
            return None, "Couldn't read your connections ({}).".format(status or "no answer")
        acc = next((c for c in conns if isinstance(c, dict) and c.get("type") == "spotify"), None)
        if not acc:
            return None, "No Spotify account is connected to Discord."
        token["account"] = acc["id"]
    status, data = api("GET", "/users/@me/connections/spotify/{}/access-token".format(token["account"]))
    if status != 200 or not isinstance(data, dict) or not data.get("access_token"):
        token["account"] = None
        return None, "Discord didn't give a Spotify token ({}). Reconnect Spotify in Settings > Connections.".format(
            status or "no answer"
        )
    token.update(value=data["access_token"], at=time.monotonic())
    return token["value"], None


def call(method, route, query=None):
    """Call Spotify's player API; on a 401, once more with a new token."""
    url = API_BASE + route + ("?" + urllib.parse.urlencode(query) if query else "")
    for fresh in (False, True):
        bearer, why = access_token(fresh)
        if not bearer:
            log.warning("SpotifyControls: %s", why)
            return 0, None
        status, data = spotify(method, url, bearer)
        if status != 401:
            break
    if status and not 200 <= status < 300:  # 403: no Premium, or not possible now; 404: no device is playing
        log.warning("SpotifyControls: Spotify said %s to %s %s", status, method, route or "/")
        if status == 403 and needs_premium(data) and not _told["premium"]:
            _told["premium"] = True
            notify("Spotify only lets Premium accounts use the player's buttons.")
    return status, data


def needs_premium(answer):
    """Does Spotify's error say that the account isn't Premium?"""
    error = answer.get("error") if isinstance(answer, dict) else None
    return isinstance(error, dict) and "premium" in f"{error.get('reason')} {error.get('message')}".lower()


def player():
    """Spotify's player state, {} for nothing, None if it couldn't be asked."""
    status, data = call("GET", "")
    if status == 204 or (status == 200 and not data):
        return {}
    return data if status == 200 and isinstance(data, dict) else None


def press(button):
    st = player()
    if st is None:
        return
    device = st.get("device") or {}
    q = {"device_id": device["id"]} if device.get("is_active") and device.get("id") else {}
    if button == "toggle":
        call("PUT", "/pause" if st.get("is_playing") else "/play", q)
    elif button == "next":
        call("POST", "/next", q)
    elif button == "prev":
        if SETTINGS.store.previousButtonRestartsTrack and (st.get("progress_ms") or 0) > 3000:
            call("PUT", "/seek", dict(q, position_ms=0))
        else:
            call("POST", "/previous", q)
    elif button == "shuffle":
        call("PUT", "/shuffle", dict(q, state="false" if st.get("shuffle_state") else "true"))
    elif button == "repeat":
        call("PUT", "/repeat", dict(q, state=REPEAT_NEXT.get(st.get("repeat_state") or "off", "off")))


def click(button):
    if not _busy.acquire(blocking=False):
        return
    try:
        press(button)
        time.sleep(0.4)  # Spotify takes a moment to move on
        st = player()
        if st is not None:
            show(from_player(st))
    finally:
        _busy.release()


def on_command(args):
    """A click on the player: "panel fold" or "panel <one of BUTTONS>"."""
    button = args.removeprefix("panel ")
    if button == "fold":
        SETTINGS.set("folded", not SETTINGS.store.folded)
    elif button in BUTTONS:
        threading.Thread(target=user_action(click), args=(button,), daemon=True, name="oncord-spotify").start()


FILE = chat_rows.ChatFile("spotify-controls")
shown = {"track": None}  # what the row shows: a dict with KEYS
PAUSED_FOR = 10 * 60 * 1000  # ms a line stays once its activity is gone (paused, or Spotify closed)
KEYS = (
    "title",
    "artist",
    "album",
    "cover",
    "playing",
    "start",
    "position",
    "duration",
    "hide",
    "shuffle",
    "repeat",
)
COVERS = "https://i.scdn.co/image/"  # Spotify's picture server
_busy = threading.Lock()  # one click at a time, so a double click doesn't skip twice


def now_ms():
    return int(time.time() * 1000)


def show(track):
    """Write `track` (None: nothing) to native-spotify-controls.txt if it changed."""
    if track == shown["track"]:
        return
    shown["track"] = track
    t = track or {}
    for key in KEYS:
        v = t.get(key, "")
        v = int(v) if isinstance(v, bool) else v
        FILE.option(key, str(v).replace("\t", " ").replace("\r", " ").replace("\n", " "))
    FILE.option("folded", int(SETTINGS.store.folded))
    FILE.write()


def from_activity(a, now=None):
    """The row for a Spotify activity. Always playing: Discord drops it on pause."""
    ts = a.get("timestamps") or {}
    try:
        start, end = int(ts.get("start") or 0), int(ts.get("end") or 0)
    except (TypeError, ValueError):
        start = end = 0
    now = now_ms() if now is None else now
    pics = a.get("assets") or {}
    kind, _, picture = str(pics.get("large_image") or "").partition(":")
    return {
        "title": a.get("details") or "",
        "artist": (a.get("state") or "").replace("; ", ", "),
        "album": pics.get("large_text") or "",
        "cover": COVERS + picture if kind == "spotify" and picture.isalnum() else "",
        "playing": True,
        "start": start or now,
        "position": max(0, now - start) if start else 0,
        "duration": end - start if start and end > start else 0,
    }


def from_player(st, now=None):
    """The row for Spotify's player state (GET /v1/me/player), or None."""
    item = st.get("item") or {}
    if not item.get("name"):
        return None
    now = now_ms() if now is None else now
    pos = int(st.get("progress_ms") or 0)
    playing = bool(st.get("is_playing"))
    album = item.get("album") or {}
    pics = [p["url"] for p in album.get("images") or [] if str(p.get("url") or "").startswith(COVERS)]  # biggest first
    return {
        "title": item["name"],
        "artist": ", ".join(a.get("name", "") for a in item.get("artists") or []),
        "album": album.get("name") or "",
        "cover": pics[min(1, len(pics) - 1)] if pics else "",
        "playing": playing,
        "start": now - pos,
        "position": pos,
        "duration": int(item.get("duration_ms") or 0),
        "hide": "" if playing else now + PAUSED_FOR,
        "shuffle": bool(st.get("shuffle_state")),
        "repeat": st.get("repeat_state") or "off",
    }


def with_modes(track):
    """`track` with the shuffle and repeat we last heard of; an activity doesn't say."""
    was = shown["track"] or {}
    return dict(track, **{k: was[k] for k in ("shuffle", "repeat") if k in was})


def paused(track, now=None):
    """`track`, paused where it had got to."""
    now = now_ms() if now is None else now
    if not track.get("playing"):
        return track
    pos = max(0, now - int(track.get("start") or now))
    if track.get("duration"):
        pos = min(pos, int(track["duration"]))
    return dict(track, playing=False, position=pos, hide=now + PAUSED_FOR)


def activity(a):
    """Your Spotify activity now; None when it's gone. Makes no request, since nobody clicked."""
    if a:
        show(with_modes(from_activity(a)))
    elif shown["track"]:
        show(paused(shown["track"]))


def in_sessions(sessions):
    found = (spotify_in(s.get("activities")) for s in sessions if isinstance(s, dict))
    return next(filter(None, found), None)


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        activity(in_sessions(data.get("sessions") or []))
    elif event == "SESSIONS_REPLACE" and isinstance(data, list):
        activity(in_sessions(data))
    elif event == "PRESENCE_UPDATE" and isinstance(data, dict):
        uid = str((data.get("user") or {}).get("id") or "")
        if uid and uid == str(my_id()):
            activity(spotify_in(data.get("activities")))
    return False


def on_send(op, d):
    """A Spotify activity in Phoenix's own presence is the current song."""
    p = presence_of(op, d)
    a = spotify_in(p.get("activities")) if p else None
    if a:
        show(with_modes(from_activity(a)))
    return False
