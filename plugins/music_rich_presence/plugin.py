# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows what you're scrobbling as your activity.

A thread asks Last.fm or ListenBrainz every 16 s. An activity has to belong to an application, so the user needs one of
their own. Links and the cover come from the track's Last.fm page, or for ListenBrainz from the listen's MusicBrainz
ids, else a MusicBrainz search, else the thumbnail of a YouTube origin link.
"""

import json
import re
import threading
import time
import urllib.error
import urllib.parse

import oncord_api
from logs import log
from oncord_api import (
    CUSTOM,
    LISTENING,
    PLAYING,
    Recent,
    api,
    define_settings,
    download,
    presence_of,
    resend_presence,
)

NAME = "MusicRichPresence"
DESCRIPTION = "Shows the music you scrobble as your activity"
SETUP = "fill in your application ID, username and API key in its settings"
LABEL = "Music Activity"
CATEGORY = "Profiles"
RESTART_NEEDED = False

# the file name of Last.fm's grey star, its picture for tracks without artwork
LASTFM_NO_ART = "2a96cbd8b46e442fc41c2b86b821562f"
INTERVAL = 16  # seconds, like the two below
TIMEOUT = 10
MAX_ANSWER = 4 * 1024 * 1024  # bytes of JSON; a longer one is cut off, so it isn't JSON any more
CACHE_TTL = 15 * 60
GONE = 6 * 3600  # seconds before a picture that isn't there or was refused is asked for again
NO_ANSWER = 5 * 60  # the same when there was no answer: offline, too many requests
FAILURES = (OSError, ValueError)  # no answer, or not the JSON it should be


YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
    "youtu.be",
    "www.youtu.be",
}


def youtube_id(link):
    """The video id of a YouTube link (watch?v=, youtu.be/, embed/, live/, v/), or None."""
    if not link:
        return None
    try:
        u = urllib.parse.urlsplit(link if "//" in link else "//" + link)
    except ValueError:
        return None
    if (u.hostname or "") not in YT_HOSTS:
        return None
    parts = [p for p in u.path.split("/") if p]
    if u.hostname.endswith("youtu.be"):
        vid = parts[0] if parts else None
    elif parts and parts[0] in ("embed", "live", "v", "shorts") and len(parts) > 1:
        vid = parts[1]
    else:
        vid = (urllib.parse.parse_qs(u.query).get("v") or [None])[0]
    ok = vid and all(c.isalnum() or c in "_-" for c in vid)
    return vid if ok else None


SETTINGS = define_settings(
    NAME,
    {
        "scrobblerBackend": {
            "type": "select",
            "label": "Service",
            "description": "Where your scrobbles are read from",
            "default": "lastfm",
            "options": [
                ("lastfm", "Last.FM"),
                ("listenbrainz", "ListenBrainz"),
                ("listenbrainz-compatible", "ListenBrainz or a server like it (your own address)"),
            ],
        },
        "instanceBaseURL": {
            "type": "string",
            "label": "Own server",
            "description": "The address of the ListenBrainz site you use",
            "default": "",
        },
        "instanceAPIBaseUrl": {
            "type": "string",
            "label": "Own server's API",
            "description": "The address of that site's API",
            "default": "",
        },
        "applicationId": {
            "type": "string",
            "label": "Discord application ID",
            "description": "The ID of an application you made at discord.com/developers/applications",
            "default": "",
        },
        "apiKey": {
            "type": "string",
            "label": "Last.fm API key",
            "description": "Your own Last.fm key from last.fm/api/account/create",
            "default": "",
        },
        "username": {
            "type": "string",
            "label": "Username",
            "description": "Your name on Last.fm or ListenBrainz",
            "default": "",
        },
        "shareUsername": {
            "type": "bool",
            "label": "Link to my profile",
            "description": "Adds a button that opens your scrobbles",
            "default": False,
        },
        "clickableLinks": {
            "type": "bool",
            "label": "Links",
            "description": "Links the song, artist and album",
            "default": True,
        },
        "hideWithSpotify": {
            "type": "bool",
            "label": "Hide while Spotify shows",
            "description": "Hides the music while Discord shows your Spotify",
            "default": True,
        },
        "hideWithActivity": {
            "type": "bool",
            "label": "Hide with other activities",
            "description": "Hides the music while another activity shows",
            "default": False,
        },
        "statusName": {
            "type": "string",
            "label": "Own name",
            "description": "A name of your own, where {artist}, {album} and {title} are filled in",
            "default": "some music",
        },
        "statusDisplayType": {
            "type": "select",
            "label": "Member list",
            "description": "What the member list shows below your name",
            "default": "artist",
            "options": [
                ("off", "Nothing (just that you're listening)"),
                ("artist", "The artist"),
                ("track", "The song"),
            ],
        },
        "nameFormat": {
            "type": "select",
            "label": "Name format",
            "description": "What the activity is called",
            "default": "status-name",
            "options": [
                ("status-name", "Your own name (status text)"),
                ("service-name", "The service's name (or your status text)"),
                ("artist-first", "artist - song"),
                ("song-first", "song - artist"),
                ("artist", "Just the artist"),
                ("song", "Just the song"),
                ("album", "The album (your status text when there's none)"),
            ],
        },
        "useListeningStatus": {
            "type": "bool",
            "label": "Say Listening",
            "description": "Says Listening to instead of Playing",
            "default": False,
        },
        "missingArt": {
            "type": "select",
            "label": "Without a cover",
            "description": "What shows when a song has no cover",
            "default": "logo",
            "options": [("logo", "The service's logo, big"), ("placeholder", "A neutral picture")],
        },
        "showLogo": {
            "type": "bool",
            "label": "Service logo",
            "description": "Shows the service's logo in the corner of the cover",
            "default": True,
        },
        "showAlbumCover": {
            "type": "bool",
            "label": "Album cover",
            "description": "Shows the album's cover instead of a neutral picture",
            "default": True,
        },
    },
)

state = {"activity": None, "thread": None, "others": []}
_assets = Recent(500)  # (application id, URL or name) -> asset id
_failed = Recent(500)  # the same, and "caa:<id>" for a cover -> when it may be asked for again
_cache = {}  # key -> (time, value): cover art and MusicBrainz lookups
_told = {"why": None}  # the reason last shown, so it's said once
lock = threading.Lock()


def fetch(url):  # tests swap this
    return json.loads(download(url, timeout=TIMEOUT, agent="oncord (MusicRichPresence)", limit=MAX_ANSWER))


def enabled():
    return bool(oncord_api.hooks["settings"]().get("plugins", {}).get(NAME))


def cached(key, fn):
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_TTL:
        return hit[1]
    value = fn()
    _cache[key] = (time.monotonic(), value)
    return value


def failed(key):
    """Did this picture fail a while ago, so it isn't asked for yet?"""
    return time.monotonic() < _failed.get(key, 0)


def answered(status):
    """It isn't there, or was refused. Anything else may be over soon."""
    return 200 <= status < 500 and status != 429


def note_failure(key, for_good=True):
    _failed[key] = time.monotonic() + (GONE if for_good else NO_ANSWER)


# Last.fm
class KeyRefused(Exception):
    pass


def lastfm_url(path):
    return "https://www.last.fm" + path


def lastfm_track():
    """The track Last.fm marks as playing now, or None. KeyRefused when the API key is turned down."""
    s = SETTINGS.store
    q = urllib.parse.urlencode(
        {
            "method": "user.getrecenttracks",
            "api_key": s.apiKey.strip(),
            "user": s.username,
            "limit": "1",
            "format": "json",
        }
    )
    try:
        data = fetch("https://ws.audioscrobbler.com/2.0/?" + q)
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read(MAX_ANSWER))
        except FAILURES:
            body = {}
        if e.code == 403 and body.get("error") in (10, 26):  # invalid / suspended key
            raise KeyRefused(body.get("message") or "invalid API key") from e
        return None
    except FAILURES:
        return None
    if data.get("error") in (10, 26):
        raise KeyRefused(data.get("message") or "invalid API key")
    if data.get("error"):
        return None
    tracks = (data.get("recenttracks") or {}).get("track") or []
    t = tracks[0] if isinstance(tracks, list) and tracks else None
    if not t or not (t.get("@attr") or {}).get("nowplaying"):
        return None
    artist = (t.get("artist") or {}).get("#text") or ""
    album = (t.get("album") or {}).get("#text") or ""
    return {
        "name": t.get("name") or "Unknown",
        "album": album,
        "artist": artist or "Unknown",
        "trackURL": t.get("url"),
        "artistURL": lastfm_url("/music/" + urllib.parse.quote(artist, safe="")) if artist else None,
        "albumURL": lastfm_url(
            "/music/{}/{}".format(urllib.parse.quote(artist, safe=""), urllib.parse.quote(album, safe=""))
        ),
        "imageURL": next((i.get("#text") for i in t.get("image") or [] if i.get("size") == "large"), None),
    }


# ListenBrainz
def lb_url(path):
    custom = SETTINGS.store.scrobblerBackend == "listenbrainz-compatible"
    return (SETTINGS.store.instanceBaseURL.rstrip("/") if custom else "https://listenbrainz.org") + path


def lb_api(path):
    custom = SETTINGS.store.scrobblerBackend == "listenbrainz-compatible"
    return (SETTINGS.store.instanceAPIBaseUrl.rstrip("/") if custom else "https://api.listenbrainz.org") + path


def youtube_thumb(origin):
    vid = youtube_id(origin)
    return f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg" if vid else None


def cover_art(release, group, origin):
    for mbid, path in ((release, "/release/"), (group, "/release-group/")):
        if not mbid or failed("caa:" + mbid):
            continue
        try:
            url = cached(
                "caa:" + mbid,
                lambda url="https://coverartarchive.org" + path + mbid: fetch(url)["images"][0]["thumbnails"]["large"],
            )
            if url:
                return url
        except (*FAILURES, LookupError, TypeError) as e:  # mostly a 404: no cover there
            code = e.code if isinstance(e, urllib.error.HTTPError) else 0 if isinstance(e, OSError) else 200
            note_failure("caa:" + mbid, answered(code))
            continue
        note_failure("caa:" + mbid)
    return youtube_thumb(origin)


def lb_urls(info, track, artist, release_name):
    info = info or {}
    if info.get("recording_mbid"):
        rel, grp = info.get("release_mbid"), info.get("release_group_mbid")
        return {
            "imageURL": cover_art(rel, grp, info.get("origin_url")),
            "trackURL": lb_url("/track/" + info["recording_mbid"]),
            "albumURL": lb_url("/release/" + rel) if rel else lb_url("/release-group/" + grp) if grp else None,
            "artistURL": lb_url("/artist/" + info["artist_mbids"][0]) if info.get("artist_mbids") else None,
        }
    terms = [f'recording:"{track}"', f'artist:"{artist}"']
    if release_name:
        terms.append(f'release:"{release_name}"')
    q = " AND ".join(terms)  # MusicBrainz search (Lucene syntax)
    queries = (["isrc:" + info["isrc"]] if info.get("isrc") else []) + [q]
    for query in queries:

        def lookup(query=query):
            data = fetch("https://musicbrainz.org/ws/2/recording/?fmt=json&limit=1&query=" + urllib.parse.quote(query))
            return (data.get("recordings") or [None])[0]

        try:
            meta = cached("mb:" + query, lookup)
        except FAILURES:
            meta = None
        if not meta:
            continue
        credit = (meta.get("artist-credit") or [{}])[0].get("artist") or {}
        releases = meta.get("releases") or []
        rel = next((r for r in releases if r.get("title") == release_name), releases[0] if releases else {})
        grp = (rel.get("release-group") or {}).get("id")
        return {
            "imageURL": cover_art(rel.get("id"), grp, info.get("origin_url")),
            "trackURL": lb_url("/track/{}/".format(meta.get("id"))),
            "albumURL": lb_url("/release/{}/".format(rel["id"]))
            if rel.get("id")
            else lb_url(f"/release-group/{grp}/")
            if grp
            else None,
            "artistURL": lb_url("/artist/{}/".format(credit["id"])) if credit.get("id") else None,
            "album": info.get("release_name") or rel.get("title") or "Unknown",
        }
    return {"imageURL": youtube_thumb(info.get("origin_url"))} if info.get("origin_url") else {}


def listenbrainz_track():
    s = SETTINGS.store
    try:
        data = fetch(lb_api(f"/1/user/{urllib.parse.quote(s.username)}/playing-now"))
    except FAILURES:
        return None
    listens = (data.get("payload") or {}).get("listens") or []
    d = listens[0] if listens else None
    if not d or not d.get("playing_now") or not d.get("track_metadata"):
        return None
    m = d["track_metadata"]
    info = m.get("additional_info") or {}
    out = {
        "name": m.get("track_name") or "Unknown",
        "artist": m.get("artist_name"),
        "album": m.get("release_name") or "Unknown",
        "serviceName": info.get("music_service_name") or info.get("submission_client"),
    }
    out.update(lb_urls(info, m.get("track_name"), m.get("artist_name"), m.get("release_name")))
    return out


# the activity
def app_id():
    return SETTINGS.store.applicationId.strip()


def asset(key):
    """The asset id for a URL or an asset name of your application. Blocks: poll thread only."""
    app = app_id()
    k = (app, key)
    if k in _assets or failed(k):
        return _assets.get(k)
    value = None
    if re.match(r"^https?://", key):
        status, data = api("POST", f"/applications/{app}/external-assets", {"urls": [key]})
        if status == 200 and isinstance(data, list) and data and data[0].get("external_asset_path"):
            value = "mp:" + data[0]["external_asset_path"]
    else:
        status, data = api("GET", f"/oauth2/applications/{app}/assets")
        if status == 200 and isinstance(data, list):
            value = next((str(a["id"]) for a in data if isinstance(a, dict) and a.get("name") == key), None)
    if value:
        _assets[k] = value
    else:
        note_failure(k, answered(status))
    return value


# nameFormat -> what it is made of; the others use the statusName setting
NAME_FORMATS = {
    "service-name": "{service}",
    "artist-first": "{artist} - {title}",
    "song-first": "{title} - {artist}",
    "artist": "{artist}",
    "song": "{title}",
    "album": "{album}",
}
MEMBER_LIST = {"off": 0, "artist": 1, "track": 2}  # Discord's status_display_type
TEXT_MAX = 128  # Discord's limit for an activity's texts


def words_of(t):
    """What the {words} of a name stand for."""
    keys = {"title": "name", "artist": "artist", "album": "album", "service": "serviceName"}
    return {word: t.get(key) or "" for word, key in keys.items()}


def status_name(t):
    s = SETTINGS.store
    words = words_of(t)

    def fill(template):
        return re.sub(r"\{(title|artist|album|service)\}", lambda m: words[m[1]], template)

    template = NAME_FORMATS.get(s.nameFormat)
    # a format with a part this track doesn't have would read " - Song"
    if template and all(words[w] for w in re.findall(r"\w+", template)):
        return fill(template)
    return fill(s.statusName).strip() or SETTINGS.defs["statusName"]["default"]


def artwork(t, service, title):
    """The activity's pictures. "<service>-large", "<service>-small" and "placeholder" are names of
    pictures the user uploads to their application."""
    s = SETTINGS.store
    logo, cover = service + "-large", t.get("imageURL")
    if not s.showAlbumCover or not cover or LASTFM_NO_ART in cover:
        cover = "placeholder" if s.missingArt == "placeholder" else logo
    pics = {"large_image": asset(cover), "large_text": t.get("album")}
    if s.clickableLinks and t.get("album"):
        pics["large_url"] = t.get("albumURL")
    if s.showLogo and cover != logo:
        pics |= {"small_image": asset(service + "-small"), "small_text": title}
    return filled(pics)


def filled(d):
    """d without its empty values (0 is a value), texts cut to what Discord takes."""
    return {
        k: v[:TEXT_MAX] if isinstance(v, str) and not k.endswith(("_url", "_image")) else v
        for k, v in d.items()
        if v or v == 0
    }


def build_activity(t):
    s = SETTINGS.store
    if s.scrobblerBackend == "lastfm":
        service, title, site = "lastfm", "Last.fm", lastfm_url
    else:
        service, title, site = "listenbrainz", "ListenBrainz", lb_url
    activity = {
        "type": LISTENING if s.useListeningStatus else PLAYING,
        "application_id": app_id(),
        "flags": 1 << 0,
        "name": status_name(t),
        "details": t.get("name"),
        "state": t.get("artist"),
        "status_display_type": MEMBER_LIST[s.statusDisplayType],
        "assets": artwork(t, service, title),
    }
    if s.clickableLinks:
        activity |= {"details_url": t.get("trackURL"), "state_url": t.get("artistURL")}
    if s.shareUsername:
        profile = site("/user/" + urllib.parse.quote(s.username, safe=""))
        activity |= {"buttons": [f"My scrobbles on {title}"], "metadata": {"button_urls": [profile]}}
    return filled(activity)


def missing():
    """Which setting the user still has to fill in, or None."""
    s = SETTINGS.store
    if not app_id():
        return "no Discord application ID in its settings yet, which also say how to get one"
    if not app_id().isdigit():
        return "Discord application ID in its settings should be the number Discord shows as Application ID"
    if not s.username:
        return "no Username in its settings yet"
    if s.scrobblerBackend == "lastfm" and not s.apiKey.strip():
        return "no Last.fm API key in its settings yet, which also say how to get one"
    if s.scrobblerBackend == "listenbrainz-compatible" and not (s.instanceAPIBaseUrl and s.instanceBaseURL):
        return "Own server and Own server's API in its settings both need an address"
    return None


def tell(why):
    """Show a setup problem once; quiet again until it changes."""
    if why and why != _told["why"]:
        oncord_api.notify(f"{LABEL} is idle: {why}.")
    _told["why"] = why


def poll_once():
    s = SETTINGS.store
    why = missing()
    if not why:
        try:
            t = lastfm_track() if s.scrobblerBackend == "lastfm" else listenbrainz_track()
        except KeyRefused as e:
            why = f"Last.fm refused the API key ({e})"
    tell(why)
    return build_activity(t) if not why and t else None


def tick():
    """Poll once; send the presence again only if the activity changed."""
    a = poll_once()
    with lock:
        old, state["activity"] = state["activity"], a
    if a != old:
        resend_presence()


def loop():
    said = False
    try:
        while enabled():
            try:
                tick()
                said = False
            except Exception:
                if not said:  # once, not every INTERVAL
                    log.exception("MusicRichPresence couldn't update the activity")
                    said = True
            time.sleep(INTERVAL)
    finally:
        state["thread"] = None
        state["activity"] = None


def ensure_thread():
    if state["thread"] is None:
        state["thread"] = threading.Thread(target=loop, daemon=True, name="oncord-musicrichpresence")
        state["thread"].start()


def hidden(own):
    acts = [a for a in list(own) + list(state["others"]) if isinstance(a, dict)]
    mine = app_id()
    if SETTINGS.store.hideWithActivity and any(
        a.get("application_id") != mine and a.get("type") != CUSTOM for a in acts
    ):
        return True
    if SETTINGS.store.hideWithSpotify and any(
        a.get("type") == LISTENING and a.get("application_id") != mine for a in acts
    ):
        return True
    return False


def on_switch(on):
    _failed.clear()  # you may have just uploaded the missing picture


def on_dispatch(event, data):
    ensure_thread()
    if event == "SESSIONS_REPLACE":
        sessions = data
    elif event == "READY" and isinstance(data, dict):
        sessions = data.get("sessions") or []
    else:
        return False
    if isinstance(sessions, list):
        mine = app_id()
        state["others"] = [
            a
            for s in sessions
            if isinstance(s, dict)
            for a in s.get("activities") or []
            if isinstance(a, dict) and a.get("application_id") != mine
        ]
    return False


def on_send(op, d):
    ensure_thread()
    p = presence_of(op, d)
    if p is None:
        return False
    acts = p.get("activities")
    if not isinstance(acts, list):
        acts = p["activities"] = []
    mine = app_id()

    def ours(x):
        return bool(mine) and isinstance(x, dict) and x.get("application_id") == mine

    had = any(ours(x) for x in acts)
    acts[:] = [x for x in acts if not ours(x)]
    a = state["activity"]
    if a is None or hidden(acts):
        return had
    acts.append(dict(a))
    return True
