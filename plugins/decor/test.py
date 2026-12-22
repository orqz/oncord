# SPDX-License-Identifier: GPL-3.0-or-later

import io
import json
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from mitmproxy.test import tflow, tutils

from parity_common import ME, P, answer, dispatch, turn_on

import oncord


def test_parity_decor():
    dc = P["Decor"]
    dc.CACHE = pathlib.Path(tempfile.mkdtemp()) / "decor.json"
    fetched = []

    class Fake(io.BytesIO):
        headers = {"content-type": "image/png"}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else req
        fetched.append(url)
        if url.startswith(dc.API):
            ids = json.loads(__import__("urllib.parse").parse.unquote(url[len(dc.API) :]))
            return Fake(json.dumps({i: ("a_cafe" if i == "11" else None) for i in ids}).encode())
        return Fake(b"IMG:" + url.encode())

    dc.urllib.request.urlopen = fake_urlopen

    assert dc.DESCRIPTION
    turn_on("Decor")

    def cdn(path):
        f = tflow.tflow()
        f.request = tutils.treq(method=b"GET", path=path.encode(), host="cdn.discordapp.com", port=443)
        f.request.headers["host"] = "cdn.discordapp.com"
        oncord.request(f)
        return f.response

    dc.known["9"] = ["a_deadbeef", 9e18]
    real = {"asset": "a_real", "sku_id": "123"}
    m = dispatch("MESSAGE_CREATE", {"author": {"id": "9", "username": "x", "avatar_decoration_data": dict(real)}})
    assert m["author"]["avatar_decoration_data"] == {"asset": "a_deadbeef", "sku_id": dc.SKU_ID, "expires_at": None}
    dc.known["8"] = [None, 9e18]
    m = dispatch("MESSAGE_CREATE", {"author": {"id": "8", "username": "y", "avatar_decoration_data": dict(real)}})
    assert m["author"]["avatar_decoration_data"] == real

    fetched.clear()
    r = cdn("/avatar-decoration-presets/a_deadbeef.png?size=96&passthrough=true")
    assert r.content == b"IMG:https://ugc.decor.fieryflames.dev/a_deadbeef.png", r.content
    r = cdn("/avatar-decoration-presets/a_deadbeef.png?size=96&passthrough=false")
    assert r.content == b"IMG:https://ugc.decor.fieryflames.dev/deadbeef.png", r.content
    assert cdn("/avatar-decoration-presets/a_other.png?passthrough=false") is None, "not Decor's: goes to Discord"

    dc.known["7"] = ["https://example.invalid/deco.png", 9e18]
    m = dispatch("MESSAGE_CREATE", {"author": {"id": "7", "username": "z", "avatar_decoration_data": None}})
    d = m["author"]["avatar_decoration_data"]
    assert d["sku_id"] == dc.RAW_SKU_ID == "11497119" and d["asset"].startswith("decorraw_"), d
    r = cdn("/avatar-decoration-presets/{}.png?size=96&passthrough=false".format(d["asset"]))
    assert r.content == b"IMG:https://example.invalid/deco.png"

    dc._ask_once()
    fetched.clear()
    dispatch("MESSAGE_CREATE", {"author": {"id": "11", "username": "w", "avatar_decoration_data": None}})
    dc._ask_once()
    assert any(u.startswith(dc.API) and "11" in u for u in fetched), fetched
    assert dc.known["11"][0] == "a_cafe"
    m = dispatch("MESSAGE_CREATE", {"author": {"id": "11", "username": "w", "avatar_decoration_data": None}})
    assert m["author"]["avatar_decoration_data"]["asset"] == "a_cafe"

    fetched.clear()
    dispatch("MESSAGE_CREATE", {"author": {"id": "11", "username": "w"}})
    dc._ask_once()
    assert not fetched, fetched
    answer("/api/v9/users/11/profile", {"user": {"id": "11", "username": "w"}})
    dc._ask_once()
    assert any("11" in u for u in fetched), fetched
    dc.known[ME] = [None, 9e18]
    fetched.clear()
    dispatch("READY", {"user": {"id": ME, "username": "me"}})
    dc._ask_once()
    assert any(ME in u for u in fetched), fetched

    assert dc.CACHE.exists()
    turn_on()
    print("Decor parity ok")


if __name__ == "__main__":
    test_parity_decor()
