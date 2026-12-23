# SPDX-License-Identifier: GPL-3.0-or-later
"""Pictures and GIF lists that plugins fetch from elsewhere: only the request for them waits, never the
proxy."""

import asyncio
import json
import threading
import time
from types import SimpleNamespace

from parity_common import P, oncord, oncord_api, tflow, turn_on, tutils

import pictures

PNG = b"\x89PNG\r\n\x1a\nrest"


def flow(path, host="cdn.discordapp.com"):
    f = tflow.tflow()
    f.request = tutils.treq(method=b"GET", path=path.encode(), host=host, port=443)
    f.request.headers["host"] = host
    return f


def slow(answer, gate, started):
    def fetch(*_args, **_kw):
        started.append(1)
        gate.wait(5)
        return answer

    return fetch


def stays_free(path, host, answer, prepare):
    """The request waits for a slow server while the loop goes on; returns the response."""
    gate, started = threading.Event(), []
    prepare(slow(answer, gate, started))

    async def main():
        f, again = flow(path, host), flow(path, host)
        start = time.monotonic()
        oncord.request(f)
        oncord.request(again)
        assert time.monotonic() - start < 0.5 and f.intercepted and f.response is None, path
        other = flow("/avatars/1/abc.png")
        oncord.request(other)
        assert not other.intercepted
        gate.set()
        await asyncio.wait_for(f.wait_for_resume(), 3)
        await asyncio.wait_for(again.wait_for_resume(), 3)
        assert again.response.content == f.response.content
        return f.response, len(started)

    return asyncio.run(main())


def test_slow_servers_hold_nothing_up():
    decor, usrbg, edit, badges = P["Decor"], P["USRBG"], P["EditUsers"], P["OncordBadges"]

    turn_on("Decor")
    decor.known["9"] = ["a_cafe", 9e18]
    path = "/avatar-decoration-presets/a_cafe.png?passthrough=true"
    res, times = stays_free(path, "cdn.discordapp.com", PNG, lambda f: setattr(pictures, "download", f))
    assert res.content == PNG and res.headers["content-type"] == "image/png" and times == 1

    turn_on("USRBG")
    usrbg.data["list"] = {"endpoint": "https://x.example", "bucket": "b", "prefix": "", "users": {"7": "e"}}
    path = f"/banners/7/{usrbg.STAND_IN}.gif"
    res, times = stays_free(path, "cdn.discordapp.com", b"GIF89a..", lambda f: setattr(usrbg, "download", f))
    assert res.headers["content-type"] == "image/gif" and times == 1

    turn_on("EditUsers")
    url = "https://x.example/a.png"
    edit.save({"9": {"avatarUrl": url}})
    path = f"/avatars/9/{edit.fake_hash(url)}.png"
    res, times = stays_free(path, "cdn.discordapp.com", PNG, lambda f: setattr(pictures, "download", f))
    assert res.content == PNG and times == 1

    turn_on("OncordBadges")
    path = "/badge-icons/oncord_slow.png"
    res, times = stays_free(path, "cdn.discordapp.com", PNG, lambda f: setattr(badges, "fetch", f))
    assert res.content == PNG and times == 1
    assert [p.name for p in badges.ICONS.iterdir()] == ["slow.png"]  # and nothing half written beside it

    gif = P["GifProviderSwitcher"]
    turn_on("GifProviderSwitcher")
    gif.SETTINGS.set("giphyKey", "k")
    res, _ = stays_free(
        "/api/v9/gifs/suggest?q=a", "discord.com", {"data": [{"name": "cat"}]}, lambda f: setattr(gif, "fetch", f)
    )
    assert json.loads(res.content) == ["cat"]


def finish(res):
    return res.work() if isinstance(res, oncord_api.Later) else res


def test_failures_are_remembered():
    asked = []

    def load(key):
        asked.append(key)
        if key == "down":
            raise OSError("down")
        return {"page": b"<html>", "big": PNG + b"0" * pictures.LIMIT, "good": PNG}[key]

    kept = pictures.Pictures(keep=1)
    for key in ("down", "page", "big"):
        assert finish(kept.answer(key, load)) is None
        assert kept.answer(key, load) is None  # not even a thread
    assert asked == ["down", "page", "big"]
    kept.failed["down"] = time.monotonic() - 1  # RETRY has passed
    finish(kept.answer("down", load))
    assert asked[3:] == ["down"]
    for _ in range(2):
        assert finish(kept.answer("good", load)).content == PNG
    assert asked[4:] == ["good"] and not kept._loading


def test_only_web_addresses():
    pictures.download = lambda *a, **k: PNG
    for url in ("file:///etc/passwd", "ftp://x.example/a.png"):
        assert finish(pictures.Pictures(keep=1).answer(url)) is None
        try:
            P["USRBG"].fetch(url)
            raise SystemExit("fetched " + url)
        except ValueError:
            pass


def test_the_next_plugin_still_runs():
    """A picture one plugin couldn't get is offered to the plugins after it."""
    import http_traffic

    answer = SimpleNamespace(status_code=200)
    first = SimpleNamespace(NAME="A", on_cdn=lambda req: oncord_api.later(lambda: None))
    second = SimpleNamespace(NAME="B", on_cdn=lambda req: oncord_api.later(lambda: answer))

    async def main():
        f = SimpleNamespace(response=None, intercept=lambda: None, resume=done.set)
        assert http_traffic.request_plugins(f, None, [first, second], "on_cdn") is True
        await asyncio.wait_for(done.wait(), 3)
        assert f.response is answer

    done = asyncio.Event()
    asyncio.run(main())


def test_other_hosts_stay_refused():
    """Also when a plugin took its time and had no answer."""
    turn_on("Decor")
    P["Decor"].known["9"] = ["a_gone", 9e18]
    f = flow("/avatar-decoration-presets/a_gone.png", "example.com")

    def down(*_a, **_k):
        raise OSError("down")

    pictures.download = down

    async def main():
        oncord.request(f)
        assert f.intercepted
        await asyncio.wait_for(f.wait_for_resume(), 3)

    asyncio.run(main())
    assert f.response.status_code == 403


if __name__ == "__main__":
    test_other_hosts_stay_refused()
    test_slow_servers_hold_nothing_up()
    test_failures_are_remembered()
    test_only_web_addresses()
    test_the_next_plugin_still_runs()
    print("pictures ok")
