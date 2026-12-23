# SPDX-License-Identifier: GPL-3.0-or-later
"""Fills Discord's GIF picker from Giphy instead of Klipy.

With a key set, on_request answers Discord's /gifs/... addresses from Giphy's public API. oncord ships no keys.
When Giphy fails, it is skipped for BACKOFF seconds, or the search box would stall on every key press.
"""

import json
import time
import urllib.parse

from logs import log, what
from oncord_api import block, define_settings, download, later

NAME = "GifProviderSwitcher"
DESCRIPTION = "Fills the GIF picker from Giphy with your own API key"
SETUP = "add your API key in its settings"
CATEGORY = "Chat"
RESTART_NEEDED = False

GIF_COUNT = 100  # picker results for a search
HOT_COUNT = 50  # results for the trending grid
TIPS = 5  # search suggestions
BATCH = 50  # most items Giphy returns per request
BACKOFF = 240  # seconds Giphy is skipped after a failure
TIMEOUT = 5
MAX_ANSWER = 8 * 1024 * 1024  # bytes of JSON

skip_until = [0.0]  # monotonic
cat_cache = {}  # the /gifs/trending answer, once there is one

SETTINGS = define_settings(
    NAME,
    {
        "provider": {
            "type": "select",
            "label": "Provider",
            "description": "Where the GIF picker gets its GIFs",
            "default": "giphy",
            "options": [("giphy", "Giphy"), ("klipy", "Klipy (Discord's own)")],
        },
        "giphyKey": {
            "type": "string",
            "label": "Giphy API key",
            "description": "Your own Giphy API key, which developers.giphy.com gives you",
            "default": "",
        },
    },
)


def fetch(url):  # tests swap this
    return json.loads(download(url, timeout=TIMEOUT, limit=MAX_ANSWER + 1))


def giphy_language(locale):
    tag = (locale or "en").lower()
    if tag.startswith("zh"):
        return "zh-TW" if ("tw" in tag or "hant" in tag) else "zh-CN"
    return tag.split("-")[0]


def giphy_get(endpoint, locale, **params):
    params.update(api_key=SETTINGS.store.giphyKey.strip(), lang=giphy_language(locale))
    return fetch("https://api.giphy.com/v1/" + endpoint + "?" + urllib.parse.urlencode(params))


def giphy_collect(endpoint, want, locale, **params):
    by_id = {}
    start = 0
    while start < want:
        n = min(BATCH, want - start)
        page = giphy_get(endpoint, locale, **dict(params, limit=str(n), offset=str(start)))
        for item in page.get("data") or []:
            by_id.setdefault(item.get("id"), item)
        start += n
    return list(by_id.values())[:want]


def giphy_to_discord(item, still):
    pics = item.get("images") or {}
    orig = pics.get("original") or {}
    row = pics.get("fixed_height") or {}
    src = row.get("webp") if still else row.get("mp4")
    if not orig.get("url") or not src:
        return None
    thumb = (pics.get("fixed_height_still") or {}).get("url")
    return {
        "id": item.get("id"),
        "title": item.get("title") or "",
        "url": item.get("url"),
        "gif_src": orig["url"],
        "src": src,
        "width": int(row.get("width") or 0),
        "height": int(row.get("height") or 0),
        "preview": thumb or orig["url"],
    }


# answering the picker


def gif_list(text, want, locale, still):
    if text is None:
        found = giphy_collect("gifs/trending", want, locale)
    else:
        found = giphy_collect("gifs/search", want, locale, q=text)
    return [g for g in (giphy_to_discord(item, still) for item in found) if g]


def tips(text, locale):
    rows = giphy_get("gifs/search/tags", locale, q=text, limit=str(TIPS)).get("data") or []
    return [r["name"] for r in rows if r.get("name")]


def categories(locale):
    if not cat_cache:
        rows = giphy_get("gifs/categories", locale).get("data") or []
        cats = [
            {
                "name": r.get("name"),
                "src": (((r.get("gif") or {}).get("images") or {}).get("fixed_height") or {}).get("url"),
            }
            for r in rows
        ]
        cats = [c for c in cats if c["src"]]
        if not cats:
            raise ValueError("Giphy sent no categories")
        cat_cache.update(categories=cats, gifs=[{"src": cats[0]["src"]}])
    return cat_cache


def answer(path, query):
    locale = query.get("locale") or "en-US"
    still = query.get("media_format") == "tinywebp"
    text = query.get("q") or ""
    if path == "/gifs/search":
        return gif_list(text, GIF_COUNT, locale, still)
    if path == "/gifs/trending-gifs":
        return gif_list(None, HOT_COUNT, locale, still)
    if path == "/gifs/suggest":
        return tips(text, locale) if text else []
    if path == "/gifs/trending":
        return categories(locale)
    raise KeyError(path)


READS = ("/gifs/search", "/gifs/trending-gifs", "/gifs/suggest", "/gifs/trending")


def on_request(req):
    path = req.oncord_path
    if not path.startswith("/gifs/"):
        return None
    if SETTINGS.store.provider != "giphy" or not SETTINGS.store.giphyKey.strip():
        return None
    if req.method == "POST" and path == "/gifs/select":
        return block(204)
    if req.method != "GET" or path not in READS or skip_until[0] > time.monotonic():
        return None
    query = {k: req.query.get(k) for k in ("q", "locale", "media_format")}

    def ask():
        try:
            return block(200, answer(path, query))
        except Exception as e:  # whatever it is, the picker must not stall
            log.warning("GIFs: Giphy failed (%s), skipped for %d seconds", what(e), BACKOFF)
            skip_until[0] = time.monotonic() + BACKOFF
            return None

    return later(ask)
