# SPDX-License-Identifier: GPL-3.0-or-later
"""SpotifyControls: the buttons, the player row's file, and that nothing is asked without a click. No network."""

import io
import pathlib
import sys
import urllib.error
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, notes, set_setting, turn_on  # noqa: E402


def test_parity_spotify_controls():
    N = "SpotifyControls"
    s = P[N]
    assert s.SETTINGS.defs["previousButtonRestartsTrack"]["default"] is True

    discord_calls, spotify_calls = [], []
    tokens = iter(["T1", "T2", "T3"])
    conns = {"list": [{"type": "github", "id": "g"}, {"type": "spotify", "id": "spuser"}]}

    def fake_api(method, path, body=None):
        discord_calls.append(path)
        if path == "/users/@me/connections":
            return 200, conns["list"]
        if path == "/users/@me/connections/spotify/spuser/access-token":
            return 200, {"access_token": next(tokens)}
        return 404, None

    PLAYER = {
        "is_playing": True,
        "progress_ms": 65000,
        "shuffle_state": False,
        "repeat_state": "off",
        "device": {"id": "dev1", "is_active": True, "name": "PC", "volume_percent": 40},
        "item": {
            "id": "TRK",
            "name": "Lucid Dreams",
            "duration_ms": 240000,
            "artists": [{"id": "ART", "name": "Juice WRLD"}],
            "album": {
                "id": "ALB",
                "name": "GBGR",
                "images": [{"url": "https://i.scdn.co/image/" + n} for n in ("big", "mid", "small")],
            },
        },
    }
    reply = {"expire": False}

    def fake_spotify(method, url, bearer):
        spotify_calls.append((method, url, bearer))
        if reply["expire"] and bearer == "T1":
            return 401, None
        if method == "GET":
            return 200, PLAYER
        return 204, None

    def refused(request, timeout):
        body = io.BytesIO(b'{"error": {"status": 403, "reason": "PREMIUM_REQUIRED"}}')
        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, body)

    real_open, s.urllib.request.urlopen = s.urllib.request.urlopen, refused
    status, data = s.spotify("PUT", s.API_BASE + "/play", "T")
    s.urllib.request.urlopen = real_open
    assert status == 403 and s.needs_premium(data) and not s.needs_premium(None)

    s.api = fake_api
    s.spotify = fake_spotify
    turn_on(N)

    s.press("toggle")
    assert discord_calls == ["/users/@me/connections", "/users/@me/connections/spotify/spuser/access-token"]
    assert spotify_calls[0] == ("GET", "https://api.spotify.com/v1/me/player", "T1")

    def last():
        m, url, _ = spotify_calls[-1]
        u = urllib.parse.urlparse(url)
        return m, u.path.replace("/v1/me/player", ""), dict(urllib.parse.parse_qsl(u.query))

    DEV = {"device_id": "dev1"}
    assert last() == ("PUT", "/pause", DEV)
    s.press("next")
    assert last() == ("POST", "/next", DEV)
    s.press("prev")
    assert last() == ("PUT", "/seek", {**DEV, "position_ms": "0"})
    set_setting(N, "previousButtonRestartsTrack", False)
    s.press("prev")
    assert last() == ("POST", "/previous", DEV)
    s.press("shuffle")
    assert last() == ("PUT", "/shuffle", {**DEV, "state": "true"})
    for now, then in (("off", "context"), ("context", "track"), ("track", "off")):
        PLAYER["repeat_state"] = now
        s.press("repeat")
        assert last() == ("PUT", "/repeat", {**DEV, "state": then})
    PLAYER["repeat_state"] = "off"
    PLAYER["is_playing"] = False
    s.press("toggle")
    assert last() == ("PUT", "/play", DEV)
    PLAYER["is_playing"] = True
    assert len([c for c in discord_calls if c.endswith("access-token")]) == 1

    s.token["value"] = "T1"
    reply["expire"] = True
    s.press("next")
    assert last()[1] == "/next" and spotify_calls[-1][2] == "T2", spotify_calls[-1]
    reply["expire"] = False

    # another 403 is a button that can't be used now
    def refuse(reason, message):
        s.spotify = lambda m, u, b: (
            (200, PLAYER) if m == "GET" else (403, {"error": {"reason": reason, "message": message}})
        )

    before = len(notes)
    refuse("UNKNOWN", "Player command failed: Restriction violated")
    s.press("prev")
    assert len(notes) == before
    refuse("PREMIUM_REQUIRED", "Player command failed: Premium required")
    s.press("next")
    s.press("next")
    assert len(notes) == before + 1 and "Premium" in notes[-1], notes[before:]

    s.spotify = lambda m, u, b: (204, None)
    assert s.player() == {}
    s.token.update(account=None, value=None)
    conns["list"] = []
    n = len(spotify_calls)
    s.press("next")
    assert s.player() is None and len(spotify_calls) == n
    import re
    import tempfile  # noqa: E402

    from parity_common import ME  # noqa: E402

    s.FILE.path = pathlib.Path(tempfile.mkdtemp()) / "native-spotify-controls.txt"  # never the real one
    s.shown["track"] = None

    def row():
        return dict(re.findall(r"^@(\w+)\t(.*)$", s.FILE.path.read_text(encoding="utf-8"), re.M))

    song = {
        "type": 2,
        "name": "Spotify",
        "party": {"id": "spotify:" + ME},
        "details": "Lucid Dreams",
        "state": "Juice WRLD; Someone",
        "sync_id": "TRK",
        "timestamps": {"start": 1_000_000, "end": 1_240_000},
        "assets": {"large_image": "spotify:ab12", "large_text": "GBGR"},
    }
    assert s.from_activity(song, now=1_065_000) == {
        "title": "Lucid Dreams",
        "artist": "Juice WRLD, Someone",
        "album": "GBGR",
        "cover": "https://i.scdn.co/image/ab12",
        "playing": True,
        "start": 1_000_000,
        "position": 65_000,
        "duration": 240_000,
        "links": True,
        "artists": "Juice WRLD\x1fSomeone",
        "pages": {"title": "track/TRK"},
    }
    for odd in ("mp:external/x", "spotify:../x", "spotify:", "https://example.com/x.png", None):
        assert s.from_activity(dict(song, assets={"large_image": odd}))["cover"] == "", odd
    assert s.from_activity({"details": "x"})["cover"] == ""
    assert (
        s.from_player({"item": {"name": "x", "album": {"images": [{"url": "https://example.com/a"}]}}})["cover"] == ""
    )
    s.on_dispatch("PRESENCE_UPDATE", {"user": {"id": "7"}, "activities": [song]})
    assert not s.FILE.path.exists(), "someone else's song"
    s.on_dispatch("PRESENCE_UPDATE", {"user": {"id": ME}, "activities": [song]})
    r = row()
    assert r["title"] == "Lucid Dreams" and r["artist"] == "Juice WRLD, Someone" and r["playing"] == "1", r
    assert r["start"] == "1000000" and r["duration"] == "240000", r
    assert s.from_player(PLAYER, now=100_000) == {
        "title": "Lucid Dreams",
        "artist": "Juice WRLD",
        "album": "GBGR",
        "cover": "https://i.scdn.co/image/mid",
        "playing": True,
        "start": 35_000,
        "position": 65_000,
        "duration": 240_000,
        "hide": "",
        "shuffle": False,
        "repeat": "off",
        "links": True,
        "artists": "Juice WRLD",
        "pages": {"title": "track/TRK", "album": "album/ALB", "artists": ["artist/ART"]},
    }
    # a file from the computer has no page
    local = dict(PLAYER, item={"id": None, "name": "x", "artists": [{"name": "y"}]})
    for own in (s.from_player(local), s.from_activity(dict(song, sync_id=None))):
        assert own["links"] is False and own["artists"] == "" and own["pages"] == {}, own
    assert s.from_player({}) is None and s.from_player({"item": {}}) is None

    s.show(s.from_player(dict(PLAYER, shuffle_state=True, repeat_state="track")))
    s.activity(song)
    assert row()["shuffle"] == "1" and row()["repeat"] == "track", row()

    n = len(spotify_calls), len(discord_calls)
    assert row()["folded"] == "0"
    for want in ("1", "0"):
        s.on_command("panel fold")
        assert row()["folded"] == want and s.SETTINGS.store.folded is (want == "1"), row()
    assert n == (len(spotify_calls), len(discord_calls))

    s.spotify = fake_spotify
    discord_calls.clear()
    spotify_calls.clear()

    class NowThread:
        def __init__(self, target, args=(), **kw):
            self.target, self.args = target, args

        def start(self):
            self.target(*self.args)

    s.threading.Thread, real_thread = NowThread, s.threading.Thread
    s.token.update(account=None, value=None)
    conns["list"] = [{"type": "spotify", "id": "spuser"}]
    s.on_dispatch("READY", {"sessions": [{"activities": [song]}]})
    s.on_dispatch("SESSIONS_REPLACE", [{"activities": []}])
    s.on_dispatch("PRESENCE_UPDATE", {"user": {"id": ME}, "activities": [song]})
    s.on_dispatch("PRESENCE_UPDATE", {"user": {"id": ME}, "activities": []})
    s.on_send(3, {"status": "online", "since": 0, "afk": False, "activities": [song]})
    s.show(s.from_activity(song))
    assert discord_calls == [] and spotify_calls == [], (discord_calls, spotify_calls)

    # Discord drops the activity on pause
    s.show(dict(s.from_activity(song, now=1_065_000)))
    s.activity(None)
    r = row()
    assert r["title"] == "Lucid Dreams" and r["playing"] == "0", r
    assert 0 < int(r["position"]) <= 240_000 and int(r["hide"]) > s.now_ms(), r
    p = s.paused(s.from_activity(song, now=1_065_000), now=1_100_000)
    assert p["playing"] is False and p["position"] == 100_000 and p["hide"] == 1_100_000 + s.PAUSED_FOR, p
    assert s.paused(s.from_activity(song, now=0), now=9_000_000)["position"] == 240_000, "never past the end"
    assert discord_calls == [] and spotify_calls == []

    s.token.update(account="spuser", value="T9", at=__import__("time").monotonic())
    paused_player = dict(PLAYER, is_playing=False)
    s.player = lambda: paused_player
    real_sleep, s.time.sleep = s.time.sleep, lambda _t: None
    s.on_command("panel dance")
    s.on_command("panel")
    assert spotify_calls == [], "not a button"
    marked = []  # clicks count as yours for the request limiter
    real_user_action, s.user_action = s.user_action, lambda fn: marked.append(fn) or fn
    s.on_command("panel toggle")
    assert marked == [s.click]
    s.user_action = real_user_action
    r = row()
    assert r["playing"] == "0" and r["position"] == "65000" and int(r["hide"]) > 0, r
    assert spotify_calls and spotify_calls[-1][0] == "PUT" and "/play" in spotify_calls[-1][1], spotify_calls
    s._busy.acquire()
    n = len(spotify_calls)
    s.on_command("panel next")
    assert len(spotify_calls) == n
    s._busy.release()
    s.player = dict
    s.on_command("panel next")
    assert row()["title"] == "", row()
    s.show(s.from_activity(song))
    s.player = lambda: None
    s.on_command("panel next")
    assert row()["title"] == "Lucid Dreams"
    s.time.sleep = real_sleep

    spotify_calls.clear()
    discord_calls.clear()
    seen = []

    def answer(status):
        def spotify(method, url, bearer):
            seen.append(int(row()["start"]))
            return fake_spotify(method, url, bearer) if status == 204 else (status, None)

        return spotify

    s.show(s.from_activity(song))
    s.spotify = answer(204)
    before = s.now_ms()
    s.on_command("panel seek 120000")
    assert before - 120_000 <= seen[0] <= s.now_ms() - 120_000 and int(row()["start"]) == seen[0], (seen, row())
    assert last() == ("PUT", "/seek", {"position_ms": "120000"}) and len(spotify_calls) == 1, spotify_calls
    s.on_command("panel seek 999999999")
    assert last()[2] == {"position_ms": "240000"}
    s.show(s.from_activity(song))
    s.spotify = answer(404)
    s.on_command("panel seek 120000")
    assert row()["start"] == "1000000", row()
    s.on_command("panel seek")
    s.on_command("panel ")
    assert len(seen) == 3 and not discord_calls

    opened = []
    s.open_path = opened.append
    tracks = []

    def track(method, url, bearer):
        tracks.append((method, url))
        return 200, dict(PLAYER["item"], artists=[{"id": "ART"}, {"id": "ART2"}])

    s.spotify = track
    s.on_command("panel open title")
    assert opened == ["https://open.spotify.com/track/TRK"] and not tracks
    for what in ("album", "artist 0", "artist 1", "artist 7", "nothing"):
        s.on_command("panel open " + what)
    assert opened[1:] == ["https://open.spotify.com/" + p for p in ("album/ALB", "artist/ART", "artist/ART2")], opened
    assert tracks == [("GET", "https://api.spotify.com/v1/tracks/TRK")], tracks
    s.show(s.from_player(PLAYER))
    set_setting(N, "openInApp", True)
    s.on_command("panel open artist 0")
    assert opened[-1] == "spotify:artist:ART" and len(tracks) == 1
    s.show(s.from_activity(dict(song, sync_id=None)))
    n = len(opened)
    s.on_command("panel open title")
    assert len(opened) == n
    s.spotify = lambda m, u, b: (0, None)
    s.show(s.from_activity(dict(song, sync_id="TRK2")))
    s.on_command("panel open album")
    assert len(opened) == n

    copied = []
    s.copy_text = lambda text: copied.append(text) or True
    s.show(s.from_player(PLAYER))
    s.on_command("panel copy artist 0")
    s.on_command("panel copy nothing")
    assert copied == ["https://open.spotify.com/artist/ART"] and notes[-1].endswith(copied[0])
    spotify_calls.clear()
    s.spotify = fake_spotify
    s.player = lambda: PLAYER
    s.on_command("panel volume")
    assert row()["volume"] == "40" and not spotify_calls
    s.on_command("panel volume 70")
    assert row()["volume"] == "70" and last() == ("PUT", "/volume", {"volume_percent": "70"})
    s.spotify = lambda m, u, b: (404, None)
    s.on_command("panel volume 900")
    assert row()["volume"] == "70"
    s.on_command("panel volume")
    assert row()["volume"] == ""
    s.player = lambda: {"device": {"volume_percent": 100, "supports_volume": False}}
    s.on_command("panel volume")
    assert row()["volume"] == "" and "volume" in notes[-1]
    s.threading.Thread = real_thread

    c = (pathlib.Path(__file__).resolve().parents[2] / "plugins" / "spotify_controls" / "native.c").read_text(
        encoding="utf-8"
    )
    for word in ("prev", "toggle", "next", "shuffle", "repeat", "fold"):
        assert f'"panel {word}"' in c, word
    print("SpotifyControls ok")


if __name__ == "__main__":
    test_parity_spotify_controls()
