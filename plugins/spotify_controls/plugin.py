# SPDX-License-Identifier: GPL-3.0-or-later

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import chat_rows
import oncord_api
from oncord_api import LISTENING, define_settings, my_id, presence_of

NAME = "SpotifyControls"
DESCRIPTION = "Shows a small Spotify player above your account"
SETUP = "connect Spotify to your Discord account"
CATEGORY = "Utility"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = False

API_BASE = "https://api.spotify.com/v1/me/player"
TIMEOUT = 10
TOKEN_TTL = 50 * 60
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
        "hoverControls": {
            "type": "bool",
            "label": "Buttons on hover only",
            "description": "Vencord shows the buttons only on hover; here they always show",
            "default": False,
            "hidden": True,
        },
        "useSpotifyUris": {
            "type": "bool",
            "label": "Open the Spotify app",
            "description": "Opens songs and artists in the app instead of the browser",
            "default": False,
        },
        "previousButtonRestartsTrack": {
            "type": "bool",
            "label": "Back restarts the song first",
            "description": "Starts the song over when you press back after the first 3 seconds",
            "default": True,
        },
    },
)

token = {"account": None, "value": None, "at": 0.0}


def api(method, path, body=None):
    return oncord_api.api(method, path, body)


def spotify(method, url, bearer):
    r = urllib.request.Request(
        url,
        method=method,
        data=b"" if method in ("PUT", "POST") else None,
        headers={"authorization": "Bearer " + bearer, "content-length": "0"},
    )
    try:
        with urllib.request.urlopen(r, timeout=TIMEOUT) as res:
            raw = res.read()
            return res.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except Exception:
            return e.code, None
    except Exception:
        return 0, None


def access_token(fresh=False):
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
    for attempt in (0, 1):
        bearer, why = access_token(fresh=attempt == 1)
        if not bearer:
            return 0, why
        url = API_BASE + route + ("?" + urllib.parse.urlencode(query) if query else "")
        status, data = spotify(method, url, bearer)
        if status != 401:
            return status, data
    return 401, data


def link(kind, item_id):
    if SETTINGS.store.useSpotifyUris:
        return f"spotify:{kind}:{item_id}"
    return f"https://open.spotify.com/{kind}/{item_id}"


def mmss(ms):
    s = int((ms or 0) / 1000)
    return f"{s // 60}:{s % 60:02d}"


def describe(st):
    item = st.get("item") or {}
    if not item:
        return "Nothing is playing on Spotify."
    artists = ", ".join(
        "[{}]({})".format(a.get("name"), link("artist", a["id"])) if a.get("id") else a.get("name", "?")
        for a in item.get("artists") or []
    )
    album = item.get("album") or {}
    lines = [
        "{} **[{}]({})**{}".format(
            "▶" if st.get("is_playing") else "⏸",
            item.get("name"),
            link("track", item.get("id")),
            " by " + artists if artists else "",
        )
    ]
    if album.get("name"):
        lines.append(
            "on [{}]({})".format(album["name"], link("album", album["id"]))
            if album.get("id")
            else "on " + album["name"]
        )
    lines.append(
        "{} / {} · shuffle {} · repeat {}".format(
            mmss(st.get("progress_ms")),
            mmss(item.get("duration_ms")),
            "on" if st.get("shuffle_state") else "off",
            st.get("repeat_state") or "off",
        )
    )
    dev = st.get("device") or {}
    if dev.get("name"):
        lines.append(
            "on {}{}".format(
                dev["name"], " at {}%".format(dev["volume_percent"]) if dev.get("volume_percent") is not None else ""
            )
        )
    return "\n".join(lines)


def state():
    status, data = call("GET", "")
    if status == 204 or (status == 200 and not data):
        return {}, None
    if status != 200 or not isinstance(data, dict):
        return None, data if isinstance(data, str) else "Spotify said {}.".format(status or "nothing")
    return data, None


def result(status, data, done):
    if status in (200, 202, 204):
        return done
    if isinstance(data, str):
        return data
    msg = ((data or {}).get("error") or {}).get("message") if isinstance(data, dict) else None
    if status == 403:
        return "Spotify refused it{} (the player API needs Premium).".format(": " + msg if msg else "")
    if status == 404:
        return "No active Spotify device. Start playing something in Spotify first."
    return "Spotify said {}{}.".format(status or "nothing", ": " + msg if msg else "")


def on_command(args):
    a = args.strip().lower().split()
    if a == ["panel", "fold"]:
        SETTINGS.set("folded", not SETTINGS.store.folded)
        return "On it."
    if len(a) == 2 and a[0] == "panel" and a[1] in PANEL:
        in_thread(panel, a[1])
        return "On it."
    return _command(args)


def _command(args):
    a = args.strip().lower().split()
    if not a or a[0] in ("now", "status"):
        st, why = state()
        return why or describe(st)
    cmd, rest = a[0], a[1:]
    st, why = state()
    if st is None:
        return why
    q = (
        {"device_id": st["device"]["id"]}
        if (st.get("device") or {}).get("is_active") and st["device"].get("id")
        else {}
    )
    if cmd in ("play", "resume", "pause", "toggle"):
        playing = st.get("is_playing")
        want = {"play": True, "resume": True, "pause": False}.get(cmd, not playing)
        return result(*call("PUT", "/play" if want else "/pause", q), "Playing." if want else "Paused.")
    if cmd in ("next", "skip"):
        return result(*call("POST", "/next", q), "Skipped.")
    if cmd in ("prev", "previous", "back"):
        if SETTINGS.store.previousButtonRestartsTrack and (st.get("progress_ms") or 0) > 3000:
            return result(*call("PUT", "/seek", dict(q, position_ms=0)), "Restarted the track.")
        return result(*call("POST", "/previous", q), "Previous track.")
    if cmd == "shuffle":
        on = not st.get("shuffle_state") if not rest else rest[0] in ("on", "true", "1")
        return result(
            *call("PUT", "/shuffle", dict(q, state="true" if on else "false")), "Shuffle " + ("on." if on else "off.")
        )
    if cmd == "repeat":
        mode = rest[0] if rest and rest[0] in REPEAT_NEXT else REPEAT_NEXT.get(st.get("repeat_state") or "off", "off")
        return result(*call("PUT", "/repeat", dict(q, state=mode)), f"Repeat: {mode}.")
    if cmd == "volume" and rest and rest[0].isdigit():
        v = max(0, min(100, int(rest[0])))
        return result(*call("PUT", "/volume", dict(q, volume_percent=v)), f"Volume {v}%.")
    if cmd == "seek" and rest:
        try:
            ms = int(float(rest[0]) * 1000)
        except ValueError:
            ms = -1
        if ms >= 0:
            return result(*call("PUT", "/seek", dict(q, position_ms=ms)), f"Seeked to {mmss(ms)}.")
    return "Use: player [play|pause|toggle|next|prev|shuffle [on|off]|repeat [off|context|track]|volume <0-100>|seek <seconds>]"


FILE = chat_rows.ChatFile("spotify-controls")
shown = {"track": None}  # what the row shows: a dict with KEYS
PANEL = {k: k for k in ("prev", "toggle", "next", "shuffle", "repeat")}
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
        return False
    shown["track"] = track
    t = track or {}
    for key in KEYS:
        v = t.get(key, "")
        v = int(v) if isinstance(v, bool) else v
        FILE.option(key, str(v).replace("\t", " ").replace("\r", " ").replace("\n", " "))
    FILE.option("folded", int(SETTINGS.store.folded))
    FILE.write()
    return True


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
    item = (st or {}).get("item") or {}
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


def is_spotify(a):
    if not isinstance(a, dict) or a.get("type") != LISTENING:
        return False
    return str((a.get("party") or {}).get("id") or "").startswith("spotify:") or a.get("name") == "Spotify"


def spotify_in(activities):
    return next((a for a in activities or [] if is_spotify(a)), None)


def refresh():
    st, _why = state()
    if st is not None:
        show(from_player(st) if st else None)


def in_thread(fn, *args):
    mark = getattr(oncord_api, "user_action", None)
    threading.Thread(target=mark(fn) if mark else fn, args=args, daemon=True, name="oncord-spotify").start()


def activity(a):
    if a:
        show(with_modes(from_activity(a)))
    elif shown["track"]:
        show(paused(shown["track"]))


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        sessions = data.get("sessions") or []
        activity(
            next((a for s in sessions if isinstance(s, dict) for a in [spotify_in(s.get("activities"))] if a), None)
        )
    elif event == "SESSIONS_REPLACE" and isinstance(data, list):
        activity(next((a for s in data if isinstance(s, dict) for a in [spotify_in(s.get("activities"))] if a), None))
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


def panel(what):
    if not _busy.acquire(blocking=False):
        return None
    try:
        answer = _command(PANEL[what])
        time.sleep(0.4)  # Spotify takes a moment to move on
        refresh()
        return answer
    finally:
        _busy.release()
