# SPDX-License-Identifier: GPL-3.0-or-later
"""Decor: whose decoration shows, its image, and who Decor is asked about. No network: download is faked."""

import json
import pathlib
import sys
import tempfile
import time
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from mitmproxy.test import tflow, tutils

from parity_common import ME, P, answer, dispatch, send, turn_on

import oncord
import pictures

dc = P["Decor"]
PNG = b"\x89PNG\r\n\x1a\n"
REAL = {"asset": "a_real", "sku_id": "123"}
fetched = []


def fake_download(url, **_):
    fetched.append(url)
    if url.startswith(dc.API):
        return json.dumps({i: ("a_cafe" if i == "11" else None) for i in ids_in(url)}).encode()
    return PNG + url.encode()


def ids_in(url):
    return json.loads(urllib.parse.unquote(url[len(dc.API) :]))


def asked():
    """Whose decorations Decor is asked for now."""
    fetched.clear()
    dc._ask_once()
    return sorted(i for url in fetched for i in ids_in(url))


def start():
    dc.CACHE = pathlib.Path(tempfile.mkdtemp()) / "decor.json"
    dc.download = pictures.download = fake_download
    dc._wake.set = lambda: None  # the lookup thread stays out of it: asked() does its work
    dc.known.clear()
    dc._wanted.clear()
    dc._paused_until = 0
    dc.opened.id = None
    turn_on("Decor")


def person(uid, **more):
    return {"id": uid, "username": "u" + uid, "avatar_decoration_data": None, **more}


def message(uid, channel="5", mid="1", **more):
    return {"id": mid, "channel_id": channel, "content": "x", "author": person(uid), **more}


def cdn(path):
    f = tflow.tflow()
    f.request = tutils.treq(method=b"GET", path=path.encode(), host="cdn.discordapp.com", port=443)
    f.request.headers["host"] = "cdn.discordapp.com"
    oncord.request(f)
    return f.response


def shown(uid, **more):
    return dispatch("MESSAGE_CREATE", {"author": person(uid, **more)})["author"]["avatar_decoration_data"]


def test_decorations():
    start()
    assert dc.DESCRIPTION
    # a Decor decoration overrides a real one; without one the real one stays
    dc.known["9"] = ["a_deadbeef", 9e18]
    dc.known["8"] = [None, 9e18]
    ours = {"asset": "a_deadbeef", "sku_id": dc.SKU_ID, "expires_at": None}
    assert shown("9", avatar_decoration_data=dict(REAL)) == ours
    assert shown("8", avatar_decoration_data=dict(REAL)) == REAL
    # also where nobody is asked about, like a member list
    assert dispatch("GUILD_MEMBER_UPDATE", {"user": person("9")})["user"]["avatar_decoration_data"] == ours

    r = cdn("/avatar-decoration-presets/a_deadbeef.png?size=96&passthrough=true")
    assert r.content == PNG + b"https://ugc.decor.fieryflames.dev/a_deadbeef.png", r.content
    r = cdn("/avatar-decoration-presets/a_deadbeef.png?size=96&passthrough=false")
    assert r.content == PNG + b"https://ugc.decor.fieryflames.dev/deadbeef.png", r.content
    assert cdn("/avatar-decoration-presets/a_other.png?passthrough=false") is None, "not Decor's: goes to Discord"


def test_only_decors_own_pictures():
    start()
    link = dc.CDN_URL + "raw/deco.png"
    dc.known["7"] = [link, 9e18]
    d = shown("7")
    assert d["sku_id"] == dc.RAW_SKU_ID == "11497119" and d["asset"].startswith("decorraw_"), d
    r = cdn("/avatar-decoration-presets/{}.png?size=96&passthrough=false".format(d["asset"]))
    assert r.content == PNG + link.encode()
    for bad in (
        "https://example.invalid/deco.png",
        "http://ugc.decor.fieryflames.dev/deco.png",
        "https://ugc.decor.fieryflames.dev.example.invalid/deco.png",
        "../x",
        5,
    ):
        dc.known["7"] = [bad, 9e18]
        assert shown("7", avatar_decoration_data=dict(REAL)) == REAL, bad


def test_who_is_asked_about():
    start()
    dispatch("READY", {"user": person(ME), "users": [person("20")]})
    assert asked() == [ME]  # yourself, not everyone in READY
    dispatch("GUILD_MEMBER_LIST_UPDATE", {"ops": [{"items": [{"member": {"user": person("21")}}]}]})
    dispatch("MESSAGE_CREATE", message("22", channel="6"))
    assert asked() == []

    # the authors in the channel you open, and of what is written there after
    quoted = message("30", referenced_message=message("31"), mentions=[person("32")])
    send("GET", "/api/v9/channels/5/messages?limit=50")
    answer("/api/v9/channels/5/messages", [quoted, message("33", author=person("33", bot=True))])
    dispatch("MESSAGE_CREATE", message("11"))
    dispatch("MESSAGE_CREATE", message("34", channel="6"))
    assert asked() == ["11", "30"]
    assert dc.known["11"][0] == "a_cafe" and shown("11")["asset"] == "a_cafe"

    # within the 4h cooldown nobody is asked about again, but opening a profile does it right away
    dispatch("MESSAGE_CREATE", message("11"))
    assert asked() == []
    answer("/api/v9/users/11/profile", {"user": person("11"), "mutual_friends": [person("40")]})
    assert asked() == ["11"]


def test_the_list_has_an_end():
    start()
    for n in range(dc.PEOPLE + 10):
        dc.known[str(1000 + n)] = [None, time.time()]
    assert len(dc.known) == dc.PEOPLE
    dc.want("5")
    dc._ask_once()
    saved = json.loads(dc.CACHE.read_text(encoding="utf-8"))
    assert len(saved) == dc.PEOPLE and "5" in saved and "1010" not in saved
    dc.known.clear()
    dc.load_cache()
    assert len(dc.known) == dc.PEOPLE
    dc.CACHE.write_text('{"5": 3}', encoding="utf-8")  # damaged
    dc.known.clear()
    dc.load_cache()
    assert not dc.known


def test_a_failure_pauses():
    start()

    def down(url, **_):
        fetched.append(url)
        raise OSError("down")

    dc.download = down
    dc.want("50")
    assert asked() == ["50"]
    dc.want("50")
    assert asked() == []
    dc._paused_until = 0
    dc.want("50")
    assert asked() == ["50"]


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("Decor ok")
