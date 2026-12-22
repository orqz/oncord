# SPDX-License-Identifier: GPL-3.0-or-later

import json
import pathlib
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, send, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_gif_provider_switcher():
    N = "GifProviderSwitcher"
    g = P[N]
    assert "own API key" in g.DESCRIPTION
    assert g.ENABLED_BY_DEFAULT is False and g.SETTINGS.defs["provider"]["default"] == "tenor"
    assert g.SETTINGS.defs["tenorKey"]["default"] == "" and g.SETTINGS.defs["giphyKey"]["default"] == ""
    assert not hasattr(g, "TENOR_KEY") and not hasattr(g, "GIPHY_KEY")  # oncord ships no keys

    TENOR_ITEM = {
        "id": "t1",
        "title": "",
        "content_description": "Cat",
        "itemurl": "https://tenor.com/view/cat",
        "media_formats": {
            "gif": {"url": "https://media.tenor.com/c.gif", "preview": "g.png"},
            "tinywebm": {"url": "https://media.tenor.com/c.webm", "dims": [10, 20], "preview": "p.png"},
            "webp": {"url": "https://media.tenor.com/c.webp", "dims": [1, 2], "preview": "q.png"},
        },
    }
    GIPHY_ITEM = {
        "id": "g1",
        "title": "Dog",
        "url": "https://giphy.com/gifs/dog",
        "images": {
            "original": {"url": "https://media.giphy.com/o.gif"},
            "fixed_height": {"mp4": "m.mp4", "webp": "w.webp", "width": "30", "height": "40"},
            "fixed_height_still": {"url": "s.gif"},
        },
    }
    calls = []
    fail = {"on": False}

    def fake(url):
        calls.append(url)
        if fail["on"]:
            raise OSError("down")
        u = urllib.parse.urlparse(url)
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.netloc == "tenor.googleapis.com":
            assert q["key"] == "my-tenor-key"
            if u.path.endswith("/search_suggestions"):
                return {"results": ["cats", "cat meme"]}
            if u.path.endswith("/categories"):
                return {"tags": [{"searchterm": "hi", "image": "h.gif"}]}
            if u.path.endswith("/registershare"):
                return {}
            return {"results": [TENOR_ITEM, TENOR_ITEM], "next": "0"}
        assert u.netloc == "api.giphy.com" and q["api_key"] == "my-giphy-key"
        if u.path.endswith("/tags"):
            return {"data": [{"name": "dogs"}]}
        if u.path.endswith("/categories"):
            return {"data": [{"name": "Animals", "gif": {"images": {"fixed_height": {"url": "a.gif"}}}}, {"name": "x"}]}
        return {"data": [GIPHY_ITEM]}

    g.fetch = fake
    g._run = lambda fn: fn()

    turn_on()
    f, _ = send("GET", "/api/v9/gifs/search?q=cat&media_format=webm&locale=en-US")
    assert f.response is None and not calls

    turn_on(N)
    f, _ = send("GET", "/api/v9/gifs/search?q=cat&media_format=webm&locale=pt-BR")
    assert f.response is None and not calls
    msg = oncord.plugin_command(N, "")
    assert "No Tenor API key" in msg and "developers.google.com/tenor" in msg

    g.SETTINGS.set("tenorKey", "my-tenor-key")
    f, _ = send("GET", "/api/v9/gifs/search?q=cat&media_format=webm&locale=pt-BR")
    assert f.response.status_code == 200
    assert "locale=pt_BR" in calls[-1] and "q=cat" in calls[-1]
    assert json.loads(f.response.content) == [
        {
            "id": "t1",
            "title": "Cat",
            "url": "https://tenor.com/view/cat",
            "gif_src": "https://media.tenor.com/c.gif",
            "src": "https://media.tenor.com/c.webm",
            "width": 10,
            "height": 20,
            "preview": "p.png",
        }
    ]
    f, _ = send("GET", "/api/v9/gifs/trending-gifs?media_format=tinywebp")
    assert json.loads(f.response.content)[0]["src"] == "https://media.tenor.com/c.webp" and "/featured" in calls[-1]
    f, _ = send("GET", "/api/v9/gifs/suggest?q=ca")
    assert json.loads(f.response.content) == ["cats", "cat meme"] and "limit=5" in calls[-1]
    f, _ = send("GET", "/api/v9/gifs/trending?locale=en-US")
    assert json.loads(f.response.content) == {
        "categories": [{"name": "hi", "src": "h.gif"}],
        "gifs": [{"src": "h.gif"}],
    }
    n = len(calls)
    send("GET", "/api/v9/gifs/trending")  # cached
    assert len(calls) == n
    f, _ = send("POST", "/api/v9/gifs/select", {"id": "t1", "q": "cat"})
    assert f.response.status_code == 204 and "/registershare" in calls[-1]

    msg = oncord.plugin_command(N, "giphy")
    assert "Giphy" in msg and "developers.giphy.com" in msg
    n = len(calls)
    f, _ = send("GET", "/api/v9/gifs/search?q=dog")
    assert f.response is None and len(calls) == n
    g.SETTINGS.set("giphyKey", "my-giphy-key")
    f, _ = send("GET", "/api/v9/gifs/search?q=dog&media_format=mp4&locale=zh-TW")
    assert "lang=zh-TW" in calls[-1] and "offset=0" in calls[-2] and "offset=50" in calls[-1]  # 100 = two pages
    gif = json.loads(f.response.content)[0]
    assert gif == {
        "id": "g1",
        "title": "Dog",
        "url": "https://giphy.com/gifs/dog",
        "gif_src": "https://media.giphy.com/o.gif",
        "src": "m.mp4",
        "width": 30,
        "height": 40,
        "preview": "s.gif",
    }, gif
    f, _ = send("GET", "/api/v9/gifs/trending")
    assert json.loads(f.response.content)["categories"] == [{"name": "Animals", "src": "a.gif"}]
    f, _ = send("GET", "/api/v9/gifs/suggest?q=d")
    assert json.loads(f.response.content) == ["dogs"]
    n = len(calls)
    f, _ = send("POST", "/api/v9/gifs/select", {"id": "g1", "q": "dog"})
    assert f.response.status_code == 204 and len(calls) == n

    # provider fails: Discord answers, and the provider is skipped for a while
    fail["on"] = True
    f, _ = send("GET", "/api/v9/gifs/search?q=x")
    assert f.response is None
    n = len(calls)
    f, _ = send("GET", "/api/v9/gifs/search?q=y")
    assert f.response is None and len(calls) == n
    fail["on"] = False

    # klipy: untouched
    oncord.plugin_command(N, "klipy")
    f, _ = send("GET", "/api/v9/gifs/search?q=x")
    assert f.response is None
    f, _ = send("GET", "/api/v9/users/@me")
    assert f.response is None
    print("GifProviderSwitcher ok")


if __name__ == "__main__":
    test_parity_gif_provider_switcher()
