# SPDX-License-Identifier: GPL-3.0-or-later
"""OncordBadges: the hand-made list from oncord.dev on profiles. fetch is faked, no network."""

import json
import pathlib
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from mitmproxy.test import tflow, tutils

from parity_common import ME, P, answer, turn_on

import oncord
from pictures import Pictures


def test_badges():
    ob = P["OncordBadges"]
    tmp = pathlib.Path(tempfile.mkdtemp())
    ob.CACHE = tmp / "badges.json"
    ob.ICONS = tmp / "badges"
    ob.badges = {}
    ob.pictures = Pictures(keep=9)
    assert ob.ENABLED_BY_DEFAULT

    PNG = b"\x89PNG\r\n\x1a\nfake"
    WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8Xfake"
    LIST = {
        "11": [{"id": "oncord-dev", "description": "oncord developer", "icon": "dev"}],
        ME: [{"id": "oncord-contributor", "description": "oncord contributor", "icon": "contributor"}],
        "not-an-id": [{"id": "x", "icon": "dev"}],  # dropped
        "12": [{"id": "bad", "icon": "../../etc/passwd"}],  # dropped
    }
    fetched = []
    online = True

    def fake_fetch(url, timeout=8):
        fetched.append(url)
        if not online:
            raise OSError("offline")
        if url == ob.LIST_URL:
            return json.dumps(LIST).encode()
        if url == "https://oncord.dev/badges/dev.png":
            return PNG
        if url == "https://oncord.dev/badges/contributor.webp":  # only a WebP on the site
            return WEBP
        if url == "https://oncord.dev/badges/junk.png":
            return b"<html>not found</html>"
        raise OSError("404")

    ob.fetch = fake_fetch

    # the whole list is downloaded; nothing about anyone is sent
    assert ob.refresh()
    assert fetched == ["https://oncord.dev/badges.json"], fetched
    assert set(ob.badges) == {"11", ME}, ob.badges
    assert json.loads(ob.CACHE.read_text(encoding="utf-8")) == ob.badges  # kept on disk

    # offline: the list we have stays, and a restart reads it from disk
    online = False
    assert not ob.refresh()
    assert "11" in ob.badges
    ob.badges = {}
    ob.load_cache()
    assert set(ob.badges) == {"11", ME}
    online = True

    turn_on("OncordBadges")

    # a profile gets its badges in Discord's format, before Discord's own (Vencord: START)
    real = {"id": "hypesquad_house_1", "description": "HypeSquad Bravery", "icon": "8a88d63823d8a71cd5e390baa45efa02"}
    got = answer("/api/v9/users/11/profile?with_mutual_guilds=true", {"user": {"id": "11"}, "badges": [real]})
    assert got["badges"] == [
        {"id": "oncord-dev", "description": "oncord developer", "icon": "oncord_dev", "link": "https://oncord.dev"},
        real,
    ], got["badges"]

    # no badges list at all: one is made; someone not on the list is left alone
    got = answer("/api/v9/users/" + ME + "/profile", {"user": {"id": ME}})
    assert [b["id"] for b in got["badges"]] == ["oncord-contributor"]
    got = answer("/api/v9/users/99/profile", {"user": {"id": "99"}, "badges": []})
    assert got["badges"] == []

    # not twice (e.g. Discord already sent it, or two plugins pass)
    got = answer("/api/v9/users/11/profile", {"badges": [{"id": "oncord-dev", "icon": "oncord_dev"}]})
    assert len(got["badges"]) == 1

    # other answers are untouched
    got = answer("/api/v9/users/11", {"id": "11"})
    assert "badges" not in got

    def cdn(path):
        f = tflow.tflow()
        f.request = tutils.treq(method=b"GET", path=path.encode(), host="cdn.discordapp.com", port=443)
        f.request.headers["host"] = "cdn.discordapp.com"
        oncord.request(f)
        return f.response

    # oncord's icons come from oncord.dev (PNG, else WebP), then from disk; Discord's own go through
    fetched.clear()
    r = cdn("/badge-icons/oncord_dev.png?size=64")
    assert r is not None and r.status_code == 200 and r.content == PNG
    assert r.headers["content-type"] == "image/png"
    assert fetched == ["https://oncord.dev/badges/dev.png"], fetched
    assert (ob.ICONS / "dev.png").read_bytes() == PNG
    fetched.clear()
    r = cdn("/badge-icons/oncord_contributor.webp")
    assert r.content == WEBP and r.headers["content-type"] == "image/webp"
    assert fetched == ["https://oncord.dev/badges/contributor.png", "https://oncord.dev/badges/contributor.webp"], (
        fetched
    )
    ob.pictures = Pictures(keep=9)
    online = False
    assert cdn("/badge-icons/oncord_dev.png").content == PNG  # from disk, offline
    assert cdn("/badge-icons/oncord_contributor.png").content == WEBP
    online = True
    assert cdn("/badge-icons/8a88d63823d8a71cd5e390baa45efa02.png") is None
    assert cdn("/badge-icons/oncord_missing.png") is None  # 404 on the site: Discord's answer
    assert cdn("/badge-icons/oncord_junk.png") is None  # not an image: Discord's answer
    assert cdn("/badge-icons/oncord_..%2fx.png") is None

    # switched off: the downloads stop
    fetched.clear()
    naps = []

    class Wake:
        def wait(self, seconds):
            naps.append(seconds)
            assert len(naps) < 3
            if len(naps) == 2:
                oncord.CONFIG.write_text(json.dumps({"plugins": {"OncordBadges": False}}))

        def clear(self):
            pass

    keep, ob._wake, ob.MIN_AGE = (ob._wake, ob.MIN_AGE), Wake(), 0
    try:
        ob._loop()
    finally:
        ob._wake, ob.MIN_AGE = keep
    assert naps == [ob.REFRESH] * 2 and fetched == [ob.LIST_URL] * 2 and not ob._started

    print("badges ok")


def test_new_list_when_discord_reloads():
    """The proxy outlives Discord: a reload has to bring the new list, not wait for the next hour."""
    ob = P["OncordBadges"]
    turn_on("OncordBadges")
    got = threading.Semaphore(0)
    keep = ob.refresh, ob.MIN_AGE, ob._started
    ob.refresh, ob.MIN_AGE, ob._started = got.release, 0.05, True  # _started: only the thread here
    ob._wake.clear()
    threading.Thread(target=ob._loop, daemon=True).start()
    assert got.acquire(timeout=5), "no first download"
    ob.on_dispatch("MESSAGE_CREATE", {})
    assert not got.acquire(timeout=0.3), "downloaded for a message"
    ob.on_dispatch("READY", {})
    assert got.acquire(timeout=5), "not downloaded when Discord reloaded"
    oncord.CONFIG.write_text(json.dumps({"plugins": {"OncordBadges": False}}))
    ob._wake.set()  # ends the thread
    end = time.time() + 5
    while ob._started and time.time() < end:
        time.sleep(0.02)
    assert not ob._started
    ob.refresh, ob.MIN_AGE, ob._started = keep


if __name__ == "__main__":
    test_badges()
    test_new_list_when_discord_reloads()
