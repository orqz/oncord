# SPDX-License-Identifier: GPL-3.0-or-later

import sys
import threading
import time
import urllib.parse

from oncord_api import (
    LISTENING,
    SEND_MESSAGE,
    block,
    json_body,
    later,
    my_id,
    notify,
    presence_of,
    set_json_body,
    typed_command,
    user_action,
)

NAME = "SpotifyShareCommands"
DESCRIPTION = "Sends what you're listening to when you type .track, .album or .artist"
SETUP = "connect Spotify to your Discord account"
LABEL = "Spotify Sharing"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False

KINDS = ("track", "album", "artist")
STALE_MS = 10_000  # a song that ended this long ago with none after it: stopped
LOOKUP_WAIT = 4.0  # seconds a message waits for Spotify
TRACKS = "https://api.spotify.com/v1/tracks/"
state = {"activity": None}
lock = threading.Lock()
looked_up = {}  # track id -> {"album": id or None, "artist": id or None}, from Spotify
asking = {}  # track id -> {"done": Event, "why": text or None} while Spotify is asked


def is_spotify(a):
    if not isinstance(a, dict) or a.get("type") != LISTENING:
        return False
    party = str((a.get("party") or {}).get("id") or "")
    return party.startswith("spotify:") or a.get("name") == "Spotify"


def spotify_in(activities):
    return next((a for a in activities or [] if is_spotify(a)), None)


def remember_sessions(sessions):
    """All your sessions, on every device, so no Spotify in them means nothing is playing."""
    if isinstance(sessions, list):
        state["activity"] = next(
            (a for s in sessions if isinstance(s, dict) for a in [spotify_in(s.get("activities"))] if a), None
        )


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        remember_sessions(data.get("sessions"))
    elif event == "SESSIONS_REPLACE":
        remember_sessions(data)
    elif event == "PRESENCE_UPDATE" and isinstance(data, dict):
        uid = str((data.get("user") or {}).get("id") or "")
        if uid and uid == str(my_id()):
            state["activity"] = spotify_in(data.get("activities"))
    return False


def on_send(op, d):
    """A Spotify activity in Phoenix's own presence is the current song. One without
    doesn't clear it: another device may be playing."""
    p = presence_of(op, d)
    a = spotify_in(p.get("activities")) if p else None
    if a:
        state["activity"] = a
    return False


def current():
    a = state["activity"]
    if not a:
        return None
    end = (a.get("timestamps") or {}).get("end")
    try:
        if end and int(end) + STALE_MS < time.time() * 1000:
            return None
    except (TypeError, ValueError):
        pass
    return a


def controls():
    """SpotifyControls' module, which has the Spotify token and the calls."""
    return sys.modules.get("oncord_plugin_spotify_controls")


def ask_spotify(track_id, job):
    """Look up the track's album and first artist. Runs in lookup()'s thread."""
    try:
        sc = controls()
        if sc is None:
            job["why"] = "oncord's SpotifyControls file is missing, and it's what signs in to Spotify."
            return
        for attempt in (0, 1):
            bearer, why = sc.access_token(fresh=attempt == 1)
            if not bearer:
                job["why"] = why
                return
            status, data = sc.spotify("GET", TRACKS + urllib.parse.quote(track_id, safe=""), bearer)
            if status != 401:
                break
        if status != 200 or not isinstance(data, dict):
            job["why"] = "Spotify didn't say ({}).".format(status or "no answer")
            return
        artists = [x.get("id") for x in data.get("artists") or [] if isinstance(x, dict) and x.get("id")]
        with lock:
            looked_up[track_id] = {"album": (data.get("album") or {}).get("id"), "artist": (artists or [None])[0]}
    except Exception as e:
        job["why"] = f"Asking Spotify failed ({e.__class__.__name__})."
    finally:
        with lock:
            asking.pop(track_id, None)
        job["done"].set()


def lookup(track_id):
    """(ids, None) or (None, why). Asks Spotify once per track, waits at most LOOKUP_WAIT."""
    with lock:
        if track_id in looked_up:
            return looked_up[track_id], None
        job = asking.get(track_id)
        if job is None:
            job = asking[track_id] = {"done": threading.Event(), "why": None}
            threading.Thread(
                target=user_action(ask_spotify), args=(track_id, job), daemon=True, name="oncord-spotifyshare"
            ).start()
    if not job["done"].wait(LOOKUP_WAIT):
        return None, "Spotify is taking long to answer: send it again in a moment."
    with lock:
        ids = looked_up.get(track_id)
    return (ids, None) if ids else (None, job["why"] or "Spotify didn't say.")


def link(kind, a, ask=True):
    meta = a.get("metadata") or {}
    episode = meta.get("type") == "episode"
    tid = a.get("sync_id")
    if kind == "track":
        if not tid:  # local files have no Spotify id
            return None, "Couldn't get that from Spotify."
        return "https://open.spotify.com/{}/{}".format("episode" if episode else "track", tid), None
    what = "album" if kind == "album" else "artist"
    known = meta.get("album_id") if kind == "album" else (meta.get("artist_ids") or [None])[0]
    if known:
        return f"https://open.spotify.com/{what}/{known}", None
    if episode:
        return None, f"That's a podcast episode: it has no {what} on Spotify."
    if not tid:
        return None, f"A local file has no {what} on Spotify."
    with lock:
        ids = looked_up.get(tid)
    if ids is None and not ask:
        return None, "(Discord didn't say; asked from Spotify when you send it)"
    why = None
    if ids is None:
        ids, why = lookup(tid)
    if ids and ids.get(what):
        return f"https://open.spotify.com/{what}/{ids[what]}", None
    if why:
        return None, f"Discord's activity doesn't say which {what} this is, and asking Spotify didn't work: {why}"
    return None, f"Spotify lists no {what} for this track."


def must_ask(kind, a):
    """Is the album or artist neither in the activity nor looked up before?"""
    meta = a.get("metadata") or {}
    known = meta.get("album_id") if kind == "album" else (meta.get("artist_ids") or [None])[0]
    tid = a.get("sync_id")
    if kind == "track" or known or meta.get("type") == "episode" or not tid:
        return False
    with lock:
        return tid not in looked_up


def finish(req, body, m, a):
    """Put the link in the message, or block it and say why."""
    kind, said = m[0].lower(), m[1]
    url, why = link(kind, a) if a else (None, "Nothing is playing on your Spotify.")
    if url is None:
        notify(f"**{NAME}**: `.{kind}` wasn't sent. {why}")
        return block(400, {"code": 50006, "message": why})
    body["content"] = f"{said} {url}" if said else url
    set_json_body(req, body)
    return None


def on_request(req):
    if req.method != "POST" or not SEND_MESSAGE.match(getattr(req, "oncord_path", "") or ""):
        return None
    body = json_body(req)
    if not isinstance(body, dict) or not isinstance(body.get("content"), str):
        return None
    m = typed_command(body["content"], lambda w: w.lower() in KINDS)
    if not m:
        return None
    a = current()
    if a and must_ask(m[0].lower(), a):
        return later(lambda: finish(req, body, m, a))
    return finish(req, body, m, a)


def on_command(args):
    a = current()
    if not a:
        return "oncord hasn't seen you play anything on Spotify since it started."
    lines = ["Now playing: **{}**{}".format(a.get("details") or "?", " by " + a["state"] if a.get("state") else "")]
    for kind in KINDS:
        url, why = link(kind, a, ask=False)
        lines.append(f"`.{kind}` {url or why}")
    return "\n".join(lines)
