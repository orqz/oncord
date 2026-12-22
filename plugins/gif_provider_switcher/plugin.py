# SPDX-License-Identifier: GPL-3.0-or-later

import json
import threading
import time
import urllib.parse

from oncord_api import block, define_settings, download, json_body, later

NAME = "GifProviderSwitcher"
DESCRIPTION = "Fills the GIF picker from Tenor or Giphy with your own API key"
SETUP = "add your API key in its settings"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

PROVIDERS = ("tenor", "giphy", "klipy")
KEY_HELP = {
    "tenor": "make a Google Cloud project, turn on the Tenor API and create an API key "
    "(developers.google.com/tenor/guides/quickstart)",
    "giphy": "create an app at developers.giphy.com/dashboard and copy its API key",
}
GIF_COUNT = 100  # picker results for a search
HOT_COUNT = 50  # results for the trending grid
TIPS = 5  # search suggestions
BATCH = 50
BACKOFF = 240
TIMEOUT = 5
MAX_ANSWER = 8 * 1024 * 1024  # bytes of JSON

skip_until = {}
cat_cache = {}

SETTINGS = define_settings(
    NAME,
    {
        "provider": {
            "type": "select",
            "label": "Provider",
            "description": "Where the GIF picker gets its GIFs",
            "default": "tenor",
            "options": [("tenor", "Tenor"), ("giphy", "Giphy"), ("klipy", "Klipy (Discord's own)")],
        },
        "tenorKey": {
            "type": "string",
            "label": "Tenor API key",
            "description": "Your own Tenor API key, which developers.google.com/tenor gives you",
            "default": "",
        },
        "giphyKey": {
            "type": "string",
            "label": "Giphy API key",
            "description": "Your own Giphy API key, which developers.giphy.com gives you",
            "default": "",
        },
    },
)


def key_for(provider):
    return (getattr(SETTINGS.store, provider + "Key", "") or "").strip()


def fetch(url):  # tests swap this
    return json.loads(download(url, timeout=TIMEOUT, limit=MAX_ANSWER + 1))


def _run(fn):  # tests swap this for a direct call
    threading.Thread(target=fn, daemon=True).start()


def _first(d, names):
    for n in names:
        if d.get(n):
            return d[n]
    return None


def tenor_get(endpoint, locale, **params):
    params.update(key=key_for("tenor"), client_key="oncord", locale=(locale or "en-US").replace("-", "_"))
    return fetch("https://tenor.googleapis.com/v2/" + endpoint + "?" + urllib.parse.urlencode(params))


def tenor_collect(endpoint, want, locale, **params):
    found, ids, cursor = [], set(), None
    while len(found) < want:
        extra = dict(params, limit=str(min(BATCH, want - len(found))))
        if cursor:
            extra["pos"] = cursor
        page = tenor_get(endpoint, locale, **extra)
        before = len(found)
        for r in page.get("results") or []:
            if len(found) < want and r.get("id") not in ids:
                ids.add(r.get("id"))
                found.append(r)
        if len(found) == before:
            break
        cursor, last = page.get("next"), cursor
        if not cursor or cursor == last:
            break
    return found


def tenor_to_discord(r, still):
    fmts = r.get("media_formats") or {}
    full = fmts.get("gif") or {}
    shown = _first(fmts, ("webp", "tinywebp", "tinygif", "gif") if still else ("tinywebm", "tinymp4", "webm", "mp4"))
    if not full.get("url") or not shown or not shown.get("url"):
        return None
    w, h = (shown.get("dims") or [0, 0])[:2]
    return {
        "id": r.get("id"),
        "title": r.get("content_description") or r.get("title") or "",
        "url": r.get("itemurl") or r.get("url"),
        "gif_src": full["url"],
        "src": shown["url"],
        "width": int(w or 0),
        "height": int(h or 0),
        "preview": shown.get("preview") or full.get("preview"),
    }


def giphy_language(locale):
    tag = (locale or "en").lower()
    if tag.startswith("zh"):
        return "zh-TW" if ("tw" in tag or "hant" in tag) else "zh-CN"
    return tag.split("-")[0]


def giphy_get(endpoint, locale, **params):
    params.update(api_key=key_for("giphy"), lang=giphy_language(locale))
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


def gif_list(provider, text, want, locale, still):
    if provider == "tenor":
        raw = (
            tenor_collect("search", want, locale, q=text)
            if text is not None
            else tenor_collect("featured", want, locale)
        )
        return [g for g in (tenor_to_discord(r, still) for r in raw) if g]
    raw = (
        giphy_collect("gifs/search", want, locale, q=text)
        if text is not None
        else giphy_collect("gifs/trending", want, locale)
    )
    return [g for g in (giphy_to_discord(r, still) for r in raw) if g]


def tips(provider, text, locale):
    if provider == "tenor":
        return [str(t) for t in tenor_get("search_suggestions", locale, q=text, limit=str(TIPS)).get("results") or []]
    rows = giphy_get("gifs/search/tags", locale, q=text, limit=str(TIPS)).get("data") or []
    return [r["name"] for r in rows if r.get("name")]


def categories(provider, locale):
    if provider not in cat_cache:
        if provider == "tenor":
            tags = tenor_get("categories", locale, type="featured").get("tags") or []
            cats = [{"name": t.get("searchterm") or t.get("name"), "src": t.get("image")} for t in tags]
        else:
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
            raise ValueError("provider sent no categories")
        cat_cache[provider] = {"categories": cats, "gifs": [{"src": cats[0]["src"]}]}
    return cat_cache[provider]


def answer(provider, path, query):
    locale = query.get("locale") or "en-US"
    still = query.get("media_format") == "tinywebp"
    text = query.get("q") or ""
    if path == "/gifs/search":
        return gif_list(provider, text, GIF_COUNT, locale, still)
    if path == "/gifs/trending-gifs":
        return gif_list(provider, None, HOT_COUNT, locale, still)
    if path == "/gifs/suggest":
        return tips(provider, text, locale) if text else []
    if path == "/gifs/trending":
        return categories(provider, locale)
    raise KeyError(path)


READS = ("/gifs/search", "/gifs/trending-gifs", "/gifs/suggest", "/gifs/trending")


def on_request(req):
    path = getattr(req, "oncord_path", "") or ""
    if not path.startswith("/gifs/"):
        return None
    provider = SETTINGS.store.provider
    if provider == "klipy" or provider not in PROVIDERS or not key_for(provider):
        return None
    if req.method == "POST" and path == "/gifs/select":
        body = json_body(req) or {}
        if provider == "tenor" and body.get("id"):
            gid, q = str(body["id"]), str(body.get("q") or "")
            _run(lambda: _ignore_errors(lambda: tenor_get("registershare", "en-US", id=gid, q=q)))
        return block(204)
    if req.method != "GET" or path not in READS or skip_until.get(provider, 0) > time.monotonic():
        return None
    query = {k: req.query.get(k) for k in ("q", "locale", "media_format")}

    def ask():
        try:
            return block(200, answer(provider, path, query))
        except Exception:
            skip_until[provider] = time.monotonic() + BACKOFF
            return None

    return later(ask)


def _ignore_errors(fn):
    try:
        fn()
    except Exception:
        pass


def status(provider):
    line = f"GIF provider: **{provider.capitalize()}**"
    if provider != "klipy" and not key_for(provider):
        line += (
            f"\nNo {provider.capitalize()} API key set yet, so the picker still uses Klipy. To get one, {KEY_HELP[provider]}; "
            f'then paste it into GifProviderSwitcher\'s "{provider.capitalize()} API key" setting.'
        )
    return line


def on_command(args):
    choice = args.strip().lower()
    if choice in PROVIDERS:
        SETTINGS.set("provider", choice)
        skip_until.pop(choice, None)
        return status(choice)
    if not choice:
        return status(SETTINGS.store.provider) + "\nSwitch with: gifprovider tenor|giphy|klipy"
    return None
