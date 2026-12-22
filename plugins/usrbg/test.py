# SPDX-License-Identifier: GPL-3.0-or-later
"""USRBG: banners through the profile data and the CDN. No network."""

import json
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from mitmproxy.test import tflow, tutils  # noqa: E402

from parity_common import P, answer, dispatch, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_usrbg():
    N = "USRBG"
    u = P[N]
    assert u.DESCRIPTION
    assert u.ENABLED_BY_DEFAULT is False and u.RESTART_NEEDED is True
    u.CACHE = pathlib.Path(tempfile.mkdtemp()) / "usrbg.json"
    u._run = lambda fn: fn()
    LIST = {"endpoint": "https://usrbg-cdn.example", "bucket": "usrbg", "prefix": "v2/", "users": {"77": "etag1"}}
    fetched = []

    def fake_fetch(url):
        fetched.append(url)
        if url == u.API_URL:
            return json.dumps(LIST).encode(), "application/json"
        if url == "https://usrbg-cdn.example/usrbg/v2/77?etag1":
            return b"GIF89a...", "image/gif"
        raise OSError("unexpected " + url)

    u.fetch = fake_fetch

    def cdn(path):
        f = tflow.tflow()
        f.request = tutils.treq(method=b"GET", path=path.encode(), host="cdn.discordapp.com", port=443)
        f.request.headers["host"] = "cdn.discordapp.com"
        oncord.request(f)
        return f.response

    def profile(uid, banner=None):
        return {"user": {"id": uid, "username": "x", "banner": banner}, "user_profile": {"banner": banner, "bio": ""}}

    turn_on()
    p = answer("/api/v9/users/77/profile", profile("77"))
    assert p["user"]["banner"] is None and not fetched

    turn_on(N)
    dispatch("READY", {"user": {"id": "42"}})
    assert fetched == [u.API_URL] and json.loads(u.CACHE.read_text(encoding="utf-8"))["list"]["users"] == {
        "77": "etag1"
    }
    p = answer("/api/v9/users/77/profile?with_mutual_guilds=true", profile("77"))
    assert p["user"]["banner"] == u.STAND_IN and p["user_profile"]["banner"] == u.STAND_IN
    p = answer("/api/v9/users/78/profile", profile("78"))  # not on the list
    assert p["user"]["banner"] is None
    p = answer("/api/v9/users/77/profile", profile("77", "abc"))  # nitroFirst: own banner wins
    assert p["user"]["banner"] == "abc"
    set_setting(N, "nitroFirst", "false")
    assert u.SETTINGS.store.nitroFirst is False
    p = answer("/api/v9/users/77/profile", profile("77", "abc"))
    assert p["user"]["banner"] == u.STAND_IN and p["user_profile"]["banner"] == u.STAND_IN

    # the CDN request for the stand-in gets USRBG's image, once
    r = cdn(f"/banners/77/{u.STAND_IN}.gif?size=600")
    assert (
        r is not None
        and r.status_code == 200
        and r.content == b"GIF89a..."
        and r.headers["content-type"] == "image/gif"
    )
    n = len(fetched)
    r = cdn(f"/banners/77/{u.STAND_IN}.webp?size=480&animated=true")
    assert r.content == b"GIF89a..." and len(fetched) == n
    assert cdn("/banners/77/abc.png") is None
    assert cdn(f"/banners/78/{u.STAND_IN}.gif") is None
    assert cdn(f"/avatars/77/{u.STAND_IN}.gif") is None

    # a new start reads the saved list before asking
    u.data.update(list=None, at=0.0)
    u.load_cache()
    assert u.image_url("77") == "https://usrbg-cdn.example/usrbg/v2/77?etag1"
    assert "1 banners" in oncord.plugin_command(N, "")

    turn_on()
    assert cdn(f"/banners/77/{u.STAND_IN}.gif") is None
    print("USRBG ok")


if __name__ == "__main__":
    test_parity_usrbg()
