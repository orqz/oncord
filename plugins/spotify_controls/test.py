# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
from plugin_commands import plugin_command  # noqa: E402


def test_parity_spotify_controls():
    N = "SpotifyControls"
    s = P[N]
    assert s.DESCRIPTION and "player above the account panel" not in s.DESCRIPTION  # not Vencord's description
    assert s.ENABLED_BY_DEFAULT is False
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

    s.api = fake_api
    s.spotify = fake_spotify
    turn_on(N)

    out = plugin_command("SpotifyControls", "")
    assert (
        "Lucid Dreams" in out
        and "https://open.spotify.com/track/TRK" in out
        and "1:05 / 4:00" in out
        and "PC at 40%" in out
    ), out
    assert discord_calls == ["/users/@me/connections", "/users/@me/connections/spotify/spuser/access-token"]
    assert spotify_calls[-1] == ("GET", "https://api.spotify.com/v1/me/player", "T1")

    def last():
        m, url, _ = spotify_calls[-1]
        u = urllib.parse.urlparse(url)
        return m, u.path.replace("/v1/me/player", ""), dict(urllib.parse.parse_qsl(u.query))

    assert oncord.plugin_command(N, "pause") == "Paused."
    assert last() == ("PUT", "/pause", {"device_id": "dev1"})
    assert oncord.plugin_command(N, "toggle") == "Paused."  # it was playing
    assert oncord.plugin_command(N, "next") == "Skipped." and last() == ("POST", "/next", {"device_id": "dev1"})
    assert oncord.plugin_command(N, "prev") == "Restarted the track." and last() == (
        "PUT",
        "/seek",
        {"device_id": "dev1", "position_ms": "0"},
    )
    set_setting(N, "previousButtonRestartsTrack", False)
    assert oncord.plugin_command(N, "prev") == "Previous track." and last()[1] == "/previous"
    assert oncord.plugin_command(N, "shuffle") == "Shuffle on." and last()[2]["state"] == "true"
    assert oncord.plugin_command(N, "repeat") == "Repeat: context." and last()[2]["state"] == "context"
    assert oncord.plugin_command(N, "repeat track") == "Repeat: track."
    assert oncord.plugin_command(N, "volume 150") == "Volume 100%." and last()[2]["volume_percent"] == "100"
    assert oncord.plugin_command(N, "seek 30") == "Seeked to 0:30." and last()[2]["position_ms"] == "30000"
    assert "Use: player" in oncord.plugin_command(N, "dance")
    assert len([c for c in discord_calls if c.endswith("access-token")]) == 1  # token kept

    set_setting(N, "useSpotifyUris", True)
    assert "spotify:track:TRK" in oncord.plugin_command(N, "")

    # token expired: asked again once
    s.token["value"] = "T1"
    reply["expire"] = True
    assert oncord.plugin_command(N, "next") == "Skipped."
    assert spotify_calls[-1][2] == "T2", spotify_calls[-1]
    reply["expire"] = False

    # nothing playing / no Spotify connected
    s.spotify = lambda m, u, b: (204, None)
    assert oncord.plugin_command(N, "") == "Nothing is playing on Spotify."
    s.token.update(account=None, value=None)
    conns["list"] = []
    assert "No Spotify account" in oncord.plugin_command(N, "")
    # ---- the player row's file, read by native.c
    import re
    import tempfile  # noqa: E402

    from parity_common import ME  # noqa: E402

    assert s.NATIVE is True and s.RESTART_NEEDED is False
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
    }
    # a cover only ever comes from Spotify's picture server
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
    }
    assert s.from_player({}) is None and s.from_player({"item": {}}) is None

    # an activity doesn't say if shuffle is on, so what a click told us stays
    s.show(s.from_player(dict(PLAYER, shuffle_state=True, repeat_state="track")))
    s.activity(song)
    assert row()["shuffle"] == "1" and row()["repeat"] == "track", row()

    # the arrow folds it, saves that, and asks nobody anything
    n = len(spotify_calls), len(discord_calls)
    assert row()["folded"] == "0"
    for want in ("1", "0"):
        s.on_command("panel fold")
        assert row()["folded"] == want and s.SETTINGS.store.folded is (want == "1"), row()
    assert n == (len(spotify_calls), len(discord_calls))

    # ---- nothing goes to Spotify or Discord unless a button is clicked
    s.spotify = fake_spotify
    discord_calls.clear()
    spotify_calls.clear()
    real_in_thread = s.in_thread
    s.in_thread = lambda fn, *a: fn(*a)
    s.token.update(account=None, value=None)
    conns["list"] = [{"type": "spotify", "id": "spuser"}]
    s.on_dispatch("READY", {"sessions": [{"activities": [song]}]})
    s.on_dispatch("SESSIONS_REPLACE", [{"activities": []}])  # the song went (paused): no request
    s.on_dispatch("PRESENCE_UPDATE", {"user": {"id": ME}, "activities": [song]})
    s.on_dispatch("PRESENCE_UPDATE", {"user": {"id": ME}, "activities": []})
    s.on_send(3, {"status": "online", "since": 0, "afk": False, "activities": [song]})
    s.show(s.from_activity(song))
    assert discord_calls == [] and spotify_calls == [], (discord_calls, spotify_calls)

    # the activity goes away (Discord drops it on pause): the line stays, paused, and goes later
    s.show(dict(s.from_activity(song, now=1_065_000)))
    s.activity(None)
    r = row()
    assert r["title"] == "Lucid Dreams" and r["playing"] == "0", r
    assert 0 < int(r["position"]) <= 240_000 and int(r["hide"]) > s.now_ms(), r
    p = s.paused(s.from_activity(song, now=1_065_000), now=1_100_000)
    assert p["playing"] is False and p["position"] == 100_000 and p["hide"] == 1_100_000 + s.PAUSED_FOR, p
    assert s.paused(s.from_activity(song, now=0), now=9_000_000)["position"] == 240_000, "never past the end"
    assert discord_calls == [] and spotify_calls == []

    # a click on the row ("panel <what>") runs in a thread, then asks Spotify once what's playing
    s.token.update(account="spuser", value="T9", at=__import__("time").monotonic())
    paused_player = dict(PLAYER, is_playing=False)
    s.state = lambda: (paused_player, None)
    real_sleep, s.time.sleep = s.time.sleep, lambda _t: None
    assert (
        "Use: player" in s.on_command("panel dance") and s.on_command("panel") is not None
    )
    assert s.on_command("panel toggle") == "On it."
    r = row()
    assert r["playing"] == "0" and r["position"] == "65000" and int(r["hide"]) > 0, r
    assert spotify_calls and spotify_calls[-1][0] == "PUT" and "/play" in spotify_calls[-1][1], spotify_calls
    # a second click while the first is on its way does nothing (no double skip)
    s._busy.acquire()
    n = len(spotify_calls)
    assert s.panel("next") is None and len(spotify_calls) == n
    s._busy.release()
    s.time.sleep = real_sleep
    # Spotify says nothing is playing: the line goes
    s.state = lambda: ({}, None)
    s.panel("next")
    assert row()["title"] == "", row()
    # Spotify couldn't be asked: the line stays as it was
    s.show(s.from_activity(song))
    s.state = lambda: (None, "no answer")
    s.panel("next")
    assert row()["title"] == "Lucid Dreams"

    marked, ran = [], []

    class NowThread:
        def __init__(self, target, args=(), **kw):
            self.target, self.args = target, args

        def start(self):
            self.target(*self.args)

    had = hasattr(s.oncord_api, "user_action")
    saved = getattr(s.oncord_api, "user_action", None)
    s.oncord_api.user_action = lambda fn: (marked.append(fn), fn)[1]
    s.threading.Thread, real_thread = NowThread, s.threading.Thread
    real_in_thread(ran.append, "x")
    assert ran == ["x"] and marked == [ran.append]
    del s.oncord_api.user_action
    real_in_thread(ran.append, "y")
    assert ran == ["x", "y"]
    s.threading.Thread = real_thread
    if had:
        s.oncord_api.user_action = saved

    c = (pathlib.Path(__file__).resolve().parents[2] / "plugins" / "spotify_controls" / "native.c").read_text(
        encoding="utf-8"
    )
    for word in ("prev", "toggle", "next", "shuffle", "repeat", "fold"):
        assert f'"panel {word}"' in c, word
    assert "sc_click" in c and c.count("panel_request(") == 1, "the native side asks only from its click callback"
    print("SpotifyControls ok")


if __name__ == "__main__":
    test_parity_spotify_controls()
