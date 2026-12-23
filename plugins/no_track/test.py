# SPDX-License-Identifier: GPL-3.0-or-later
import json
import os
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from mitmproxy.test import tflow, tutils

from parity_common import P, send, set_setting, turn_on

import oncord


def test_parity_no_track():
    NAME = "NoTrack"
    pl = P[NAME]
    turn_on(NAME)
    assert pl.SETTINGS.store.disableAnalytics is True and pl.SETTINGS.store.allowBadgeTracking is True

    game = {"type": "launch_game", "properties": {"game": "x"}}
    beat = {"type": "running_game_heartbeat", "properties": {}}
    mine = {"type": "video_stream_started", "properties": {"context": "stream", "participant_type": "streamer"}}
    watch = {"type": "media_session_joined", "properties": {"context": "stream", "participant_type": "receiver"}}
    call = {"type": "video_stream_ended", "properties": {"context": "default"}}
    click = {"type": "channel_opened", "properties": {"channel_id": "9"}}

    # badge tracking: only badge events go through
    f, b = send("POST", "/api/v9/science", {"token": "t", "events": [click, game, watch, beat, mine, call]})
    assert f.response is None and b["events"] == [game, beat, mine], b
    f, _ = send("POST", "/api/v9/science", {"token": "t", "events": [click, watch]})
    assert f.response is not None and f.response.status_code == 204
    f, _ = send("POST", "/api/v9/science", {"token": "t", "events": [game]})
    assert f.response is None
    # no badge tracking: everything blocked
    set_setting(NAME, "allowBadgeTracking", False)
    f, _ = send("POST", "/api/v9/science", {"token": "t", "events": [game]})
    assert f.response.status_code == 204
    f, _ = send("POST", "/api/v9/metrics/v2", {"metrics": []})
    assert f.response.status_code == 204
    # sentry: discord's tunnel and sentry hosts
    f, _ = send("POST", "/error-reporting-proxy/web", {"x": 1})
    assert f.response.status_code == 204
    fl = tflow.tflow()
    fl.request = tutils.treq(method=b"POST", path=b"/api/1/envelope/", host="o64374.ingest.sentry.io", port=443)
    oncord.request(fl)
    assert fl.response is not None and fl.response.status_code == 200
    # analytics allowed: everything passes untouched
    set_setting(NAME, "disableAnalytics", False)
    f, b = send("POST", "/api/v9/science", {"token": "t", "events": [click]})
    assert f.response is None and b["events"] == [click]
    for path in ("/api/v9/metrics/v2", "/error-reporting-proxy/web"):
        f, _ = send("POST", path, {"x": 1})
        assert f.response is None, path
    assert pl.on_cdn(fl.request) is None
    set_setting(NAME, "disableAnalytics", True)
    fl = tflow.tflow()
    fl.request = tutils.treq(method=b"GET", path=b"/avatars/1/a.png", host="cdn.discordapp.com", port=443)
    oncord.request(fl)
    assert fl.response is None
    print("NoTrack parity ok")


def test_on_without_a_choice():
    """New users have it on; whoever switched it off keeps it off."""
    turn_on()
    f, _ = send("POST", "/api/v9/science", {"token": "t", "events": []})
    assert f.response.status_code == 204
    oncord.CONFIG.write_text(json.dumps({"plugins": {"NoTrack": False}}))
    os.utime(oncord.CONFIG, ns=(time.time_ns() + 2 * 10**9,) * 2)
    f, _ = send("POST", "/api/v9/science", {"token": "t", "events": []})
    assert f.response is None


def test_everything_else_goes_through():
    """Signing in, updates and what you see must not notice it."""
    turn_on()
    for method, path in (
        ("POST", "/auth/login"),
        ("POST", "/auth/mfa/totp"),
        ("POST", "/users/@me/remote-auth"),
        ("GET", "/experiments"),
        ("GET", "/apex/experiments"),
        ("GET", "/gateway"),
        ("GET", "/users/@me/settings-proto/1"),
        ("POST", "/channels/1/messages"),
        ("POST", "/quests/1/heartbeat"),
    ):
        f, body = send(method, "/api/v9" + path, {"a": 1})
        assert f.response is None and body == {"a": 1}, path
    for host, path in (
        ("discord.com", b"/api/updates/stable"),
        ("cdn.discordapp.com", b"/icons/1/a.png"),
    ):
        fl = tflow.tflow()
        fl.request = tutils.treq(method=b"GET", path=path, host=host, port=443)
        fl.request.headers["host"] = host
        oncord.request(fl)
        assert fl.response is None, host


if __name__ == "__main__":
    test_parity_no_track()
    test_on_without_a_choice()
    test_everything_else_goes_through()
