# SPDX-License-Identifier: GPL-3.0-or-later
"""MusicRichPresence: scrobbler -> activity in the sent presence, with the user's own app id and key. No network."""

import io
import pathlib
import sys
import urllib.parse
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api

N = "MusicRichPresence"
m = P[N]
assert m.DESCRIPTION
assert m.RESTART_NEEDED is False
assert (
    m.SETTINGS.defs["statusDisplayType"]["default"] == "artist"
    and m.SETTINGS.defs["statusName"]["default"] == "some music"
)

m.ensure_thread = lambda: None  # tests drive tick() themselves
resent = []
oncord_api.hooks["resend_presence"] = lambda: resent.append(1)
fetched = []
NOW = {
    "recenttracks": {
        "track": [
            {
                "name": "Lucid Dreams",
                "url": "https://www.last.fm/music/Juice+WRLD/_/Lucid+Dreams",
                "artist": {"#text": "Juice WRLD"},
                "album": {"#text": "Goodbye & Good Riddance"},
                "image": [
                    {"size": "small", "#text": "s.png"},
                    {"size": "large", "#text": "https://lastfm.freetls.fastly.net/i/u/174s/abc.png"},
                ],
                "@attr": {"nowplaying": "true"},
            }
        ]
    }
}
answers = {}


def fake_fetch(url):
    fetched.append(url)
    host = urllib.parse.urlparse(url).netloc
    return answers[host](url) if callable(answers.get(host)) else answers[host]


def fake_api(method, path, body=None):
    if path.endswith("/external-assets"):
        return 200, [{"url": body["urls"][0], "external_asset_path": "external/" + str(abs(hash(body["urls"][0])))}]
    return 200, [
        {"id": "11", "name": "lastfm-small"},
        {"id": "12", "name": "lastfm-large"},
        {"id": "13", "name": "listenbrainz-small"},
        {"id": "14", "name": "placeholder"},
    ]


# an answer without end is cut off, and counts as none
import plugin_tools  # noqa: E402


class Endless(io.BytesIO):
    def read(self, size=-1):
        assert 0 < size <= m.MAX_ANSWER, size
        return b"[" + b" " * (size - 1)


real_open, plugin_tools.urllib.request.urlopen = plugin_tools.urllib.request.urlopen, lambda *a, **k: Endless()
try:
    m.fetch("https://x.example/")
    raise AssertionError("cut off JSON was read")
except ValueError:
    pass
plugin_tools.urllib.request.urlopen = real_open

m.fetch = fake_fetch
m.api = fake_api

notes = []
oncord_api.hooks["notify"] = notes.append
APP = "222333444555666777"
assert not any(c.isdigit() for c in m.SETTINGS.defs["applicationId"]["default"])  # no app id shipped
assert m.SETTINGS.defs["apiKey"]["default"] == ""  # no key shipped
assert "discord.com/developers" in m.SETTINGS.defs["applicationId"]["description"]  # says how to get them
assert "last.fm/api/account/create" in m.SETTINGS.defs["apiKey"]["description"]

turn_on(N)
# no application id: idle, nothing fetched, the reason posted once
answers["ws.audioscrobbler.com"] = NOW
m.tick()
m.tick()
assert m.state["activity"] is None and fetched == [] and resent == []
assert len(notes) == 1 and "application ID" in notes[0], notes
pres = {"status": "online", "activities": [{"type": 4, "name": "Custom Status"}]}
assert oncord.apply_send(3, pres) is False and len(pres["activities"]) == 1  # nothing added, nothing broken
set_setting(N, "applicationId", "not a number")
m.tick()
assert len(notes) == 2 and "Application ID" in notes[1]
set_setting(N, "applicationId", APP)
# no username, then no Last.fm key: idle, each said once
m.tick()
assert m.state["activity"] is None and "Username" in notes[-1]
set_setting(N, "username", "orqz")
m.tick()
m.tick()
assert fetched == [] and "API key" in notes[-1] and len(notes) == 4
assert not any("`" in n or "applicationId" in n for n in notes), "settings go by the names on their page"

set_setting(N, "apiKey", "k123")
m.tick()
a = m.state["activity"]
assert resent == [1] and len(notes) == 4
assert a["application_id"] == APP and a["name"] == "some music" and a["type"] == 0
assert a["details"] == "Lucid Dreams" and a["state"] == "Juice WRLD" and a["status_display_type"] == 1
assert (
    a["details_url"].startswith("https://www.last.fm/music/Juice+WRLD")
    and a["state_url"] == "https://www.last.fm/music/Juice%20WRLD"
)
assert a["assets"]["large_image"].startswith("mp:external/") and a["assets"]["small_image"] == "11"
assert a["assets"]["large_text"] == "Goodbye & Good Riddance" and a["assets"]["large_url"].endswith(
    "/Goodbye%20%26%20Good%20Riddance"
)
assert "api_key=k123" in fetched[-1] and "user=orqz" in fetched[-1]
m.tick()
assert resent == [1]  # same track: not sent again

# the presence Phoenix sends gets it; a Spotify activity hides it (hideWithSpotify)
pres = {"status": "online", "activities": [{"type": 4, "name": "Custom Status"}]}
assert oncord.apply_send(3, pres) is not False
assert [x.get("application_id") for x in pres["activities"]] == [None, APP]
pres = {"status": "online", "activities": [{"type": 2, "name": "Spotify", "application_id": None}]}
oncord.apply_send(3, pres)
assert all(x.get("application_id") != APP for x in pres["activities"])
set_setting(N, "hideWithSpotify", False)
oncord.apply_send(3, pres)
assert pres["activities"][-1]["application_id"] == APP
# another session playing a game hides it with hideWithActivity
set_setting(N, "hideWithActivity", True)
from parity_common import dispatch  # noqa: E402

dispatch("SESSIONS_REPLACE", [{"session_id": "x", "activities": [{"type": 0, "name": "Game", "application_id": "5"}]}])
pres = {"status": "online", "activities": []}
oncord.apply_send(3, pres)
assert pres["activities"] == []
dispatch("SESSIONS_REPLACE", [])
set_setting(N, "hideWithActivity", False)

# name formats, listening status, links off, share username
set_setting(N, "nameFormat", "artist-first")
set_setting(N, "useListeningStatus", True)
set_setting(N, "clickableLinks", False)
set_setting(N, "shareUsername", True)
m.tick()
a = m.state["activity"]
assert a["name"] == "Juice WRLD - Lucid Dreams" and a["type"] == 2 and "details_url" not in a
assert a["buttons"] == ["My scrobbles on Last.fm"] and a["metadata"]["button_urls"] == ["https://www.last.fm/user/orqz"]
set_setting(N, "nameFormat", "status-name")
set_setting(N, "statusName", "{title} by {artist}")
m.tick()
assert m.state["activity"]["name"] == "Lucid Dreams by Juice WRLD"

# every saved name format; one with a part the track lacks falls back to the user's own name
full = {"name": "Song", "artist": "Band", "album": "LP", "serviceName": "Tidal"}
for fmt, want in {
    "status-name": "Song by Band",
    "service-name": "Tidal",
    "artist-first": "Band - Song",
    "song-first": "Song - Band",
    "artist": "Band",
    "song": "Song",
    "album": "LP",
}.items():
    set_setting(N, "nameFormat", fmt)
    assert m.status_name(full) == want, fmt
set_setting(N, "nameFormat", "album")
assert m.status_name(dict(full, album="")) == "Song by Band"
set_setting(N, "nameFormat", "status-name")
assert m.status_name(dict(full, name="{artist}")) == "{artist} by Band"  # a title is never filled in
set_setting(N, "statusName", "")
assert m.status_name(full) == "some music"
set_setting(N, "statusName", "{title} by {artist}")

# Discord's text limit; links stay whole
long = m.build_activity(dict(full, name="x" * 300, trackURL="https://x/" + "y" * 200))
assert len(long["details"]) == 128 and "details_url" not in long
set_setting(N, "clickableLinks", True)
long = m.build_activity(dict(full, name="x" * 300, trackURL="https://x/" + "y" * 200))
assert len(long["details_url"]) == 210 and "state_url" not in long
set_setting(N, "clickableLinks", False)
for choice, number in (("off", 0), ("track", 2), ("artist", 1)):
    set_setting(N, "statusDisplayType", choice)
    assert m.build_activity(full)["status_display_type"] == number

# stopped playing: cleared and presence resent
answers["ws.audioscrobbler.com"] = {
    "recenttracks": {"track": [{"name": "x", "artist": {"#text": "y"}, "album": {"#text": ""}}]}
}
n = len(resent)
m.tick()
assert m.state["activity"] is None and len(resent) == n + 1
pres = {"status": "online", "activities": [{"application_id": APP, "name": "old"}]}
assert oncord.apply_send(3, pres) is not False and pres["activities"] == []

# Last.fm refuses the key: idle, said once, no crash
import urllib.error  # noqa: E402


def refused(url):
    raise urllib.error.HTTPError(url, 403, "Forbidden", {}, io.BytesIO(b'{"error": 10, "message": "Invalid API key"}'))


answers["ws.audioscrobbler.com"] = refused
n = len(notes)
m.tick()
m.tick()
assert m.state["activity"] is None and "refused" in notes[-1] and len(notes) == n + 1


# a network error is just "nothing playing", not a setup problem
def down(url):
    raise OSError("network down")


answers["ws.audioscrobbler.com"] = down
m.tick()
assert m.state["activity"] is None and len(notes) == n + 1

# Last.fm's no-artwork star isn't used as a cover
answers["ws.audioscrobbler.com"] = NOW
NOW["recenttracks"]["track"][0]["image"][1]["#text"] = (
    "https://lastfm.freetls.fastly.net/i/u/174s/" + m.LASTFM_NO_ART + ".png"
)
m.tick()
assert m.state["activity"]["assets"]["large_image"] == "12"  # the service logo instead (missingArt=logo)
assert "small_image" not in m.state["activity"]["assets"]
set_setting(N, "missingArt", "placeholder")
m.tick()
assert m.state["activity"]["assets"]["large_image"] == "14"
assert m.state["activity"]["assets"]["small_text"] == "Last.fm"
set_setting(N, "missingArt", "logo")

# ListenBrainz, with MusicBrainz ids: no key needed
set_setting(N, "apiKey", "")
set_setting(N, "scrobblerBackend", "listenbrainz")
set_setting(N, "clickableLinks", True)
answers["api.listenbrainz.org"] = {
    "payload": {
        "listens": [
            {
                "playing_now": True,
                "track_metadata": {
                    "track_name": "Song",
                    "artist_name": "Band",
                    "release_name": "LP",
                    "additional_info": {
                        "recording_mbid": "rec1",
                        "release_mbid": "rel1",
                        "artist_mbids": ["art1"],
                        "music_service_name": "Spotify",
                    },
                },
            }
        ]
    }
}
answers["coverartarchive.org"] = {"images": [{"thumbnails": {"large": "https://coverartarchive.org/x-500.jpg"}}]}
m.tick()
a = m.state["activity"]
assert a["details"] == "Song" and a["details_url"] == "https://listenbrainz.org/track/rec1"
assert a["state_url"] == "https://listenbrainz.org/artist/art1" and a["assets"]["small_image"] == "13"
assert a["assets"]["large_url"] == "https://listenbrainz.org/release/rel1"
# no ids: MusicBrainz search, then YouTube thumbnail fallback
answers["api.listenbrainz.org"]["payload"]["listens"][0]["track_metadata"]["additional_info"] = {
    "origin_url": "https://youtu.be/abcDEF123"
}
answers["musicbrainz.org"] = {"recordings": []}
m.tick()
a = m.state["activity"]
assert any("musicbrainz.org" in u for u in fetched[-3:])
assert a["assets"]["large_image"].startswith("mp:external/")  # the YouTube thumbnail

# nothing playing / missing art with placeholder
answers["api.listenbrainz.org"] = {"payload": {"listens": []}}
m.tick()
assert m.state["activity"] is None

# a picture that isn't there or was refused isn't asked for every 16 seconds
calls, status = [], [200]


def no_pictures(method, path, body=None):
    calls.append(path)
    return status[0], [] if status[0] == 200 else None


m.api = no_pictures
m._assets.clear()
clock = [m.time.monotonic()]
real_time, m.time = m.time, SimpleNamespace(monotonic=lambda: clock[0], sleep=m.time.sleep)
for key in ("lastfm-large", "https://example.com/cover.jpg"):
    for status[0], wait in ((200, m.GONE), (403, m.GONE), (0, m.NO_ANSWER), (429, m.NO_ANSWER)):
        m.on_switch(True)  # forgets
        calls.clear()
        for _ in range(3):
            assert m.asset(key) is None
        assert len(calls) == 1, (key, status, calls)
        clock[0] += wait - 1
        assert m.asset(key) is None and len(calls) == 1
        clock[0] += 2
        assert m.asset(key) is None and len(calls) == 2
fetched.clear()
answers["coverartarchive.org"] = {"images": []}
assert m.cover_art("norel", None, None) is None and m.cover_art("norel", None, None) is None
assert len(fetched) == 1, fetched
m.time = real_time
print("MusicRichPresence ok")
