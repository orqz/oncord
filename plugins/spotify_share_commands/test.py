# SPDX-License-Identifier: GPL-3.0-or-later
"""SpotifyShareCommands: .track .album .artist, and the same with "/". No network."""

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, notes, send, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_spotify_share_commands():
    N = "SpotifyShareCommands"
    sp = P[N]
    assert sp.DESCRIPTION
    MSG = "/api/v9/channels/9/messages"
    now = int(time.time() * 1000)

    def song(**kw):
        a = {
            "type": 2,
            "name": "Spotify",
            "id": "spotify:1",
            "party": {"id": "spotify:" + ME},
            "sync_id": "TRK",
            "details": "Lucid Dreams",
            "state": "Juice WRLD",
            "timestamps": {"start": now - 1000, "end": now + 120000},
            "metadata": {"album_id": "ALB", "artist_ids": ["ART1", "ART2"], "context_uri": "spotify:album:ALB"},
        }
        a.update(kw)
        return a

    # off: nothing happens
    turn_on()
    dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song()]}])
    _, b = send("POST", MSG, {"content": "/track"})
    assert b["content"] == "/track"

    turn_on(N)
    # nothing playing: blocked, a notice says so
    dispatch("READY", {"user": {"id": ME}, "sessions": [{"session_id": "s", "activities": []}]})
    n = len(notes)
    f, b = send("POST", MSG, {"content": "/track", "nonce": "1"})
    assert f.response is not None and f.response.status_code == 400, f.response
    assert "Nothing is playing" in notes[n] and len(notes) == n + 1

    # playing, from your sessions
    dispatch("SESSIONS_REPLACE", [{"session_id": "all", "activities": [{"type": 4, "name": "Custom Status"}, song()]}])
    f, b = send("POST", MSG, {"content": "/track", "nonce": "2"})
    assert f.response is None and b == {"content": "https://open.spotify.com/track/TRK", "nonce": "2"}, b
    _, b = send("POST", MSG, {"content": "/album"})
    assert b["content"] == "https://open.spotify.com/album/ALB"
    _, b = send("POST", MSG, {"content": " /artist "})
    assert b["content"] == "https://open.spotify.com/artist/ART1"  # first artist, like Vencord
    _, b = send("POST", MSG, {"content": "/track this one goes hard"})
    assert b["content"] == "this one goes hard https://open.spotify.com/track/TRK"  # Vencord's message option
    # the dot form
    _, b = send("POST", MSG, {"content": ".track"})
    assert b["content"] == "https://open.spotify.com/track/TRK"
    _, b = send("POST", MSG, {"content": ".Album"})
    assert b["content"] == "https://open.spotify.com/album/ALB"
    _, b = send("POST", MSG, {"content": ".track so good"})
    assert b["content"] == "so good https://open.spotify.com/track/TRK"
    for other in (
        "/tracks",
        "hi /track",
        "/track\u200b",
        "/playlist",
        ".tracks",
        "...track",
        ". track",
        ".playlist",
        ".hi",
        "...",
        "hi .track",
    ):
        _, b = send("POST", MSG, {"content": other})
        assert b["content"] == other, other
    _, b = send("PATCH", MSG + "/5", {"content": "/track"})  # edits aren't touched
    assert b["content"] == "/track"

    # local file: no Spotify id
    dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(sync_id=None, metadata={})]}])
    n = len(notes)
    f, _ = send("POST", MSG, {"content": "/track"})
    assert f.response.status_code == 400 and "Couldn't get that from Spotify" in notes[n]

    # song ended long ago without a new one: stopped
    dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(timestamps={"end": now - 60000})]}])
    f, _ = send("POST", MSG, {"content": "/track"})
    assert f.response.status_code == 400

    # a PRESENCE_UPDATE about you, and someone else's (ignored)
    dispatch("PRESENCE_UPDATE", {"user": {"id": "77"}, "activities": [song(sync_id="NOPE")]})
    f, _ = send("POST", MSG, {"content": "/track"})
    assert f.response.status_code == 400
    dispatch("PRESENCE_UPDATE", {"user": {"id": ME}, "activities": [song(sync_id="P1")]})
    _, b = send("POST", MSG, {"content": "/track"})
    assert b["content"] == "https://open.spotify.com/track/P1"

    # the presence Phoenix sends (op 3) sets it; one without Spotify doesn't clear it
    oncord.apply_send(3, {"status": "online", "activities": [song(sync_id="OP3")]})
    _, b = send("POST", MSG, {"content": "/track"})
    assert b["content"] == "https://open.spotify.com/track/OP3"
    oncord.apply_send(3, {"status": "online", "activities": []})
    _, b = send("POST", MSG, {"content": "/track"})
    assert b["content"] == "https://open.spotify.com/track/OP3"

    # podcast episode
    dispatch(
        "SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(sync_id="EP", metadata={"type": "episode"})]}]
    )
    _, b = send("POST", MSG, {"content": "/track"})
    assert b["content"] == "https://open.spotify.com/episode/EP"
    n = len(notes)
    f, _ = send("POST", MSG, {"content": "/album"})
    assert f.response.status_code == 400 and "podcast episode" in notes[n] and "album" in notes[n], notes[n]

    # your sessions carry no metadata: .album and .artist ask Spotify, with the token Discord keeps for you
    sc = P["SpotifyControls"]
    assert sp.controls() is sc
    discord, spotify_calls = [], []

    def fake_discord(method, path, body=None):
        discord.append(path)
        if path == "/users/@me/connections":
            return 200, connections
        if path.endswith("/access-token"):
            return 200, {"access_token": "tok"}
        return 404, None

    def fake_spotify(method, url, bearer):
        spotify_calls.append((method, url, bearer))
        time.sleep(delay[0])
        if url.endswith("/tracks/BARE"):
            return 200, {"id": "BARE", "album": {"id": "LA"}, "artists": [{"id": "LA1"}, {"id": "LA2"}]}
        if url.endswith("/tracks/SINGLE"):
            return 200, {"id": "SINGLE", "album": {}, "artists": []}
        return 404, {"error": {"status": 404}}

    connections = [{"type": "spotify", "id": "acc"}]
    delay = [0]
    sc.api, sc.spotify = fake_discord, fake_spotify
    sc.token.update(account=None, value=None, at=0.0)

    dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(sync_id="BARE", metadata={})]}])
    assert not spotify_calls, "only asked when a message needs it"
    f, b = send("POST", MSG, {"content": "/album what an album", "nonce": "3"})
    assert f.response is None and b["content"] == "what an album https://open.spotify.com/album/LA", b
    assert spotify_calls == [("GET", "https://api.spotify.com/v1/tracks/BARE", "tok")], spotify_calls
    assert discord == ["/users/@me/connections", "/users/@me/connections/spotify/acc/access-token"], discord
    _, b = send("POST", MSG, {"content": "/artist"})
    assert b["content"] == "https://open.spotify.com/artist/LA1" and len(spotify_calls) == 1, "remembered per track"
    _, b = send("POST", MSG, {"content": "/album"})
    assert b["content"] == "https://open.spotify.com/album/LA" and len(spotify_calls) == 1
    _, b = send("POST", MSG, {"content": "/track"})
    assert b["content"] == "https://open.spotify.com/track/BARE" and len(spotify_calls) == 1

    # Spotify knows no album/artist for it; a track Spotify doesn't know
    dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(sync_id="SINGLE", metadata={})]}])
    n = len(notes)
    f, _ = send("POST", MSG, {"content": "/artist"})
    assert f.response.status_code == 400 and "Spotify lists no artist for this track." in notes[n], notes[n:]
    dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(sync_id="GONE", metadata={})]}])
    f, _ = send("POST", MSG, {"content": "/album"})
    assert f.response.status_code == 400 and "asking Spotify didn't work: Spotify didn't say (404)." in notes[-1], (
        notes[-1]
    )

    # no Spotify account connected to Discord: nothing is sent to Spotify
    connections = []
    sc.token.update(account=None, value=None, at=0.0)
    dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(sync_id="NOACC", metadata={})]}])
    before = len(spotify_calls)
    f, _ = send("POST", MSG, {"content": "/album"})
    assert f.response.status_code == 400 and "No Spotify account is connected to Discord." in notes[-1], notes[-1]
    assert "doesn't say which album" in notes[-1] and len(spotify_calls) == before

    # Spotify slow: the message waits at most LOOKUP_WAIT, then "send it again"; the answer is kept
    connections = [{"type": "spotify", "id": "acc"}]
    sp.LOOKUP_WAIT, delay[0] = 0.2, 0.6
    dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(sync_id="BARE2", metadata={})]}])

    def bare2(method, url, bearer):
        spotify_calls.append(url)
        time.sleep(delay[0])
        return 200, {"album": {"id": "SLOWALB"}, "artists": [{"id": "SLOWART"}]}

    sc.spotify = bare2
    t0 = time.time()
    f, _ = send("POST", MSG, {"content": "/album"})
    assert f.response.status_code == 400 and "send it again" in notes[-1] and time.time() - t0 < 0.5, notes[-1]
    time.sleep(0.7)
    _, b = send("POST", MSG, {"content": "/album"})
    assert b["content"] == "https://open.spotify.com/album/SLOWALB" and spotify_calls.count(spotify_calls[-1]) == 1
    print("SpotifyShareCommands ok")

    # only that message waits: its flow is held while Spotify is asked in a thread, the loop goes on
    import asyncio
    import json
    import types

    from mitmproxy.test import tflow, tutils

    import oncord_api

    def flow_for(method, path, body=None):
        f = tflow.tflow()
        f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443)
        f.request.headers["host"] = "discord.com"
        f.request.headers["content-type"] = "application/json"
        f.request.content = json.dumps(body).encode() if body is not None else b""
        return f

    async def resumed(f, limit):
        await asyncio.wait_for(f.wait_for_resume(), limit)

    async def main():
        sp.LOOKUP_WAIT, delay[0] = 4.0, 0.8
        sc.spotify = bare2
        dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(sync_id="ASYNC1", metadata={})]}])
        t0 = time.monotonic()
        f1 = flow_for("POST", MSG, {"content": "/album", "nonce": "9"})
        oncord.request(f1)
        assert f1.intercepted and f1.response is None and time.monotonic() - t0 < 0.2, "held, not blocking"
        f2 = flow_for("GET", "/api/v9/users/@me")
        oncord.request(f2)  # another request goes through meanwhile
        assert not f2.intercepted and f2.response is None and time.monotonic() - t0 < 0.3
        ticks = 0
        while f1.intercepted:  # the loop keeps running while it waits
            await asyncio.sleep(0.02)
            ticks += 1
            assert time.monotonic() - t0 < 3, "never resumed"
        assert ticks > 10 and time.monotonic() - t0 >= 0.7, ticks
        assert json.loads(f1.request.content) == {"content": "https://open.spotify.com/album/SLOWALB", "nonce": "9"}
        assert f1.response is None
        # slower than LOOKUP_WAIT: answered with the "send it again" reason after the cap
        sp.LOOKUP_WAIT, delay[0] = 0.3, 1.0
        dispatch("SESSIONS_REPLACE", [{"session_id": "s", "activities": [song(sync_id="ASYNC2", metadata={})]}])
        t0 = time.monotonic()
        f3 = flow_for("POST", MSG, {"content": "/artist"})
        oncord.request(f3)
        assert f3.intercepted
        await resumed(f3, 2)
        assert f3.response.status_code == 400 and "send it again" in notes[-1] and 0.25 < time.monotonic() - t0 < 0.9
        await asyncio.sleep(1.0)  # let the slow lookup finish before the loop ends

        # core: later() in a chain, then the plugins after it run on the loop, then the flow goes on
        order = []

        def slow(req):
            return oncord_api.later(lambda: (time.sleep(0.2), order.append("work"))[1])

        a = types.SimpleNamespace(NAME="A", on_request=slow)
        b = types.SimpleNamespace(NAME="B", on_request=lambda req: order.append("B"))
        c = types.SimpleNamespace(NAME="C", on_request=lambda req: oncord_api.later(lambda: oncord_api.block(418)))
        f4 = flow_for("GET", "/api/v9/x")
        f4.request.oncord_path = "/x"
        assert oncord.request_plugins(f4, f4.request, [a, b]) and f4.intercepted and order == []
        await resumed(f4, 2)
        assert order == ["work", "B"] and f4.response is None
        f5 = flow_for("GET", "/api/v9/x")
        assert oncord.request_plugins(f5, f5.request, [a, c, b])
        await resumed(f5, 2)
        assert f5.response.status_code == 418 and order == ["work", "B", "work"], order  # answered: B not asked

    asyncio.run(main())
    print("only that message waits ok")


if __name__ == "__main__":
    test_parity_spotify_share_commands()
