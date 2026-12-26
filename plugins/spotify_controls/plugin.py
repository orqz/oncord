# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows a small Spotify player above the account row. The song comes from the Spotify activity Discord already sends,
which it drops on pause, so the player then stays for PAUSED_FOR. Only a click asks Spotify for something, and its
player API needs Premium."""

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import chat_rows
from desktop import copy_text, open_path
from logs import log, what
from oncord_api import api, define_settings, my_id, notify, presence_of, spotify_in, user_action

NAME = "SpotifyControls"
DESCRIPTION = "Shows a small Spotify player above your account"
SETUP = "connect Spotify to your Discord account"
CATEGORY = "Utility"
NATIVE = True
RESTART_NEEDED = False

API_BASE = "https://api.spotify.com/v1/me/player"
TRACKS = "https://api.spotify.com/v1/tracks/"
PAGES = "https://open.spotify.com/"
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
        "openInApp": {
            "type": "bool",
            "label": "Use the Spotify app",
            "description": "Opens a clicked name in the app instead of your browser",
            "default": False,
        },
    },
)

MAX_ERROR = 65536  # bytes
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
    """(token, None) or (None, why), for your connected Spotify account."""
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
    """On a 401, once more with a new token."""
    url = route if route.startswith("https:") else API_BASE + route
    url += "?" + urllib.parse.urlencode(query) if query else ""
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
    error = answer.get("error") if isinstance(answer, dict) else None
    return isinstance(error, dict) and "premium" in f"{error.get('reason')} {error.get('message')}".lower()


def player():
    """{} for nothing, None if it couldn't be asked."""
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
            loud = (st.get("device") or {}).get("volume_percent")
            if FILE.options.get("volume") and isinstance(loud, int):  # the slider is open
                show_volume(loud)
    finally:
        _busy.release()


def seek(ms):
    """The player shows the new place right away, and the old one again if Spotify won't."""
    was = shown["track"]
    if not was or not _busy.acquire(blocking=False):
        return
    try:
        ms = max(0, min(ms, int(was.get("duration") or 0)))
        moved = dict(was, start=now_ms() - ms, position=ms)
        show(moved)
        status, _ = call("PUT", "/seek", {"position_ms": ms})
        if not 200 <= status < 300 and shown["track"] is moved:
            show(was)
    finally:
        _busy.release()


def volume(percent=None):
    """Without a number: open the slider, which asks Spotify how loud it is, or close it."""
    was = FILE.options.get("volume", "")
    if percent is None and was != "":
        return show_volume("")
    if not _busy.acquire(blocking=False):
        return
    try:
        if percent is not None:
            percent = min(percent, 100)
            show_volume(percent)
            status, _ = call("PUT", "/volume", {"volume_percent": percent})
            if not 200 <= status < 300:
                show_volume(was)
            return
        st = player()
        device = (st or {}).get("device") or {}
        if isinstance(device.get("volume_percent"), int) and device.get("supports_volume") is not False:
            show_volume(device["volume_percent"])
        elif st is not None:
            notify("The volume can't be changed where Spotify plays now.")
    finally:
        _busy.release()


def show_volume(value):
    FILE.option("volume", value)
    FILE.write()


def pages_of(item):
    """{"title": "track/<id>", "album": ..., "artists": [...]}, "" where it has none."""

    def page(kind, thing):
        found = str((thing or {}).get("id") or "")
        return f"{kind}/{found}" if found.isalnum() else ""

    return {
        "title": page("track", item),
        "album": page("album", item.get("album")),
        "artists": [page("artist", a) for a in item.get("artists") or []],
    }


def page_of(what, index=0):
    """ "track/<id>" or the like, or None. The activity only names the song, so the first click on one of the others
    asks Spotify whose they are."""
    pages = (shown["track"] or {}).get("pages") or {}
    if what != "title" and "artists" not in pages:
        song = pages.get("title", "")
        if song not in _pages:
            status, item = call("GET", TRACKS + song.partition("/")[2])
            if status != 200 or not isinstance(item, dict):
                return None
            _pages.clear()  # the song before won't be asked for again soon
            _pages[song] = pages_of(item)
        pages = _pages[song]
    return pages.get(what) if what != "artist" else "".join(pages["artists"][index : index + 1])


def open_page(what, index=0):
    page = page_of(what, index)
    if page:
        open_path("spotify:" + page.replace("/", ":") if SETTINGS.store.openInApp else PAGES + page)


def copy_link(what, index=0):
    page = page_of(what, index)
    if page:
        link = PAGES + page
        notify(f"Copied {link}" if copy_text(link) else f"Couldn't reach the clipboard; here it is: {link}")


def on_command(args):
    """ "panel fold", "panel <one of BUTTONS>", "panel seek <ms>", "panel volume [percent]", "panel open|copy
    title|album|artist <number>"."""
    button, *more = args.split()[1:] or [""]
    number = int(more[-1]) if more and more[-1].isdecimal() else 0
    if button == "fold":
        SETTINGS.set("folded", not SETTINGS.store.folded)
    elif button in BUTTONS:
        in_background(click, button)
    elif button == "seek" and more:
        in_background(seek, number)
    elif button == "volume":
        in_background(volume, number if more else None)
    elif button in ("open", "copy") and more and more[0] in ("title", "album", "artist"):
        in_background(open_page if button == "open" else copy_link, more[0], number)


def in_background(fn, *args):
    threading.Thread(target=user_action(fn), args=args, daemon=True, name="oncord-spotify").start()


FILE = chat_rows.ChatFile("spotify-controls")
shown = {"track": None}  # a dict with KEYS
PAUSED_FOR = 10 * 60 * 1000  # ms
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
    "links",
    "artists",
)
_pages = {}  # "track/<id>" -> pages_of, for the last song whose album or artist was clicked
COVERS = "https://i.scdn.co/image/"
_busy = threading.Lock()  # one click at a time, so a double click doesn't skip twice


def now_ms():
    return int(time.time() * 1000)


def show(track):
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
    """Always playing: Discord drops the activity on pause."""
    ts = a.get("timestamps") or {}
    try:
        start, end = int(ts.get("start") or 0), int(ts.get("end") or 0)
    except (TypeError, ValueError):
        start = end = 0
    now = now_ms() if now is None else now
    pics = a.get("assets") or {}
    song = str(a.get("sync_id") or "")
    linked = song.isalnum()  # not a file from the computer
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
        "links": linked,
        "artists": "\x1f".join((a.get("state") or "").split("; ")) if linked else "",
        "pages": {"title": "track/" + song} if linked else {},
    }


def from_player(st, now=None):
    """From GET /v1/me/player, or None."""
    item = st.get("item") or {}
    if not item.get("name"):
        return None
    now = now_ms() if now is None else now
    pos = int(st.get("progress_ms") or 0)
    playing = bool(st.get("is_playing"))
    album = item.get("album") or {}
    pages = pages_of(item)
    linked = bool(pages["title"])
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
        "links": linked,
        "artists": "\x1f".join(a.get("name", "") for a in item.get("artists") or []) if linked else "",
        "pages": pages if linked else {},
    }


def with_modes(track):
    """As we last heard of them; an activity doesn't say."""
    was = shown["track"] or {}
    return dict(track, **{k: was[k] for k in ("shuffle", "repeat") if k in was})


def paused(track, now=None):
    """Paused where it had got to."""
    now = now_ms() if now is None else now
    if not track.get("playing"):
        return track
    pos = max(0, now - int(track.get("start") or now))
    if track.get("duration"):
        pos = min(pos, int(track["duration"]))
    return dict(track, playing=False, position=pos, hide=now + PAUSED_FOR)


def activity(a):
    """None when it's gone. Makes no request, since nobody clicked."""
    if a:
        show(with_modes(from_activity(a)))
    elif shown["track"]:
        show(paused(shown["track"]))


def in_sessions(sessions):
    found = (spotify_in(s.get("activities")) for s in sessions if isinstance(s, dict))
    return next(filter(None, found), None)


EVENTS = ("READY", "SESSIONS_REPLACE", "PRESENCE_UPDATE")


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
    p = presence_of(op, d)
    a = spotify_in(p.get("activities")) if p else None
    if a:
        show(with_modes(from_activity(a)))
    return False
