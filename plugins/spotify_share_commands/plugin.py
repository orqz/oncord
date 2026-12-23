# SPDX-License-Identifier: GPL-3.0-or-later
"""Sends a link to the song you're playing for .track, .album and .artist.

A dot, because "/" opens Discord's own command picker. The song comes from your Spotify activity; one from another
device has no album or artist ids, so those are asked from Spotify with SpotifyControls' token, once per track.
"""

import sys
import threading
import time
import urllib.parse

from logs import log
from oncord_api import (
    SEND_MESSAGE,
    block,
    json_body,
    later,
    my_id,
    notify,
    presence_of,
    set_json_body,
    spotify_in,
    typed_command,
    user_action,
)

NAME = "SpotifyShareCommands"
DESCRIPTION = "Sends what you're listening to when you type .track, .album or .artist"
SETUP = "connect Spotify to your Discord account"
LABEL = "Spotify Sharing"
CATEGORY = "Chat"

KINDS = ("track", "album", "artist")
STALE_MS = 10_000  # a song that ended this long ago with none after it: stopped
LOOKUP_WAIT = 4.0  # seconds a message waits for Spotify
TRACKS = "https://api.spotify.com/v1/tracks/"
state = {"activity": None}
lock = threading.Lock()
looked_up = {}  # track id -> {"album": id or None, "artist": id or None}, from Spotify
asking = {}  # track id -> {"done": Event, "why": text or None} while Spotify is asked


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
    """A Spotify activity in Phoenix's own presence is the current song. One without doesn't clear it:
    another device may be playing."""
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
        log.exception("SpotifyShareCommands: asking Spotify failed")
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


def known_id(kind, meta):
    """The album or first artist id in the activity's metadata, or None."""
    return meta.get("album_id") if kind == "album" else (meta.get("artist_ids") or [None])[0]


def link(kind, a):
    """(url, None) or (None, why not)."""
    meta = a.get("metadata") or {}
    episode = meta.get("type") == "episode"
    tid = a.get("sync_id")
    if kind == "track":
        if not tid:  # local files have no Spotify id
            return None, "Couldn't get that from Spotify."
        return "https://open.spotify.com/{}/{}".format("episode" if episode else "track", tid), None
    known = known_id(kind, meta)
    if known:
        return f"https://open.spotify.com/{kind}/{known}", None
    if episode:
        return None, f"That's a podcast episode: it has no {kind} on Spotify."
    if not tid:
        return None, f"A local file has no {kind} on Spotify."
    ids, why = lookup(tid)
    if ids and ids.get(kind):
        return f"https://open.spotify.com/{kind}/{ids[kind]}", None
    if why:
        return None, f"Discord's activity doesn't say which {kind} this is, and asking Spotify didn't work: {why}"
    return None, f"Spotify lists no {kind} for this track."


def must_ask(kind, a):
    """Is the album or artist neither in the activity nor looked up before?"""
    meta = a.get("metadata") or {}
    tid = a.get("sync_id")
    if kind == "track" or known_id(kind, meta) or meta.get("type") == "episode" or not tid:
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
    if req.method != "POST" or not SEND_MESSAGE.match(req.oncord_path):
        return None
    body = json_body(req)
    if not isinstance(body, dict) or not isinstance(body.get("content"), str):
        return None
    m = typed_command(body["content"], lambda w: w.lower() in KINDS)
    if not m:
        return None
    a = current()
    if a and must_ask(m[0].lower(), a):
        # only this message waits for Spotify, not the proxy
        return later(lambda: finish(req, body, m, a))
    return finish(req, body, m, a)
