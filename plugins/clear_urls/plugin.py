# SPDX-License-Identifier: GPL-3.0-or-later

import json
import os
import re
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote_plus

from files import write_atomic
from oncord_api import cache_dir, download, outgoing_message, set_json_body

NAME = "ClearURLs"
DESCRIPTION = "Removes tracking from the links you send"
CATEGORY = "Privacy"
ENABLED_BY_DEFAULT = False

CLEAR_URLS_JSON_URL = "https://raw.githubusercontent.com/ClearURLs/Rules/master/data.min.json"
CACHE = cache_dir() / "clearurls.json"
KEEP = 24 * 3600
LINK = re.compile(r"https?://[^\s<]+")
AFTER_LINK = ".,:;\"')]|>"  # at the end of a link these belong to the sentence around it
OFFLINE = "pytest" in sys.modules or bool(os.environ.get("ONCORD_NO_NATIVE_BRIDGE"))

BUNDLED = Path(__file__).with_name("clear_urls_rules.json")
try:
    FALLBACK = json.loads(BUNDLED.read_text(encoding="utf-8"))
except Exception:
    FALLBACK = {"providers": {}}

providers = []
_loading = threading.Lock()
_asked = 0


def _any_of(patterns):
    good = []
    for p in patterns or ():
        try:
            re.compile(p)
        except (TypeError, re.error):
            continue
        good.append(f"(?:{p})")
    return re.compile("|".join(good), re.I) if good else None


@dataclass
class Provider:
    """A site, or a group of them, and what counts as tracking there."""

    name: str
    site: re.Pattern
    params: re.Pattern | None
    junk: re.Pattern | None
    skip: re.Pattern | None

    def covers(self, link):
        return bool(self.site.search(link)) and not (self.skip and self.skip.search(link))

    def clean(self, link):
        if self.junk:
            link = self.junk.sub("", link)
        if not self.params:
            return link
        rest, hash_mark, fragment = link.partition("#")
        page, _, query = rest.partition("?")
        pairs = query.split("&")
        kept = [pair for pair in pairs if not self.params.fullmatch(unquote_plus(pair.partition("=")[0]))]
        if len(kept) == len(pairs):
            return link
        return page + ("?" + "&".join(kept) if kept else "") + hash_mark + fragment


def load_rules(data):
    """Use a ruleset in data.min.json's format. False, and the old one stays, if it has no usable provider."""
    global providers
    entries = data.get("providers") if isinstance(data, dict) else None
    found = []
    for name, entry in entries.items() if isinstance(entries, dict) else ():
        site = _any_of([entry.get("urlPattern")]) if isinstance(entry, dict) else None
        if site:
            params, junk, skip = (_any_of(entry.get(k)) for k in ("rules", "rawRules", "exceptions"))
            found.append(Provider(name, site, params, junk, skip))
    if found:
        providers = found
    return bool(found)


def _download():
    return json.loads(download(CLEAR_URLS_JSON_URL, timeout=15))


def _refresh():
    try:
        data = _download()
    except Exception:
        return
    if load_rules(data):
        try:
            write_atomic(CACHE, json.dumps(data))
        except Exception:
            pass


def ensure_rules():
    global _asked
    if OFFLINE or time.time() - _asked < KEEP or not _loading.acquire(blocking=False):
        return
    try:
        _asked = time.time()
        fresh = CACHE.exists() and time.time() - CACHE.stat().st_mtime < KEEP
        if not fresh:
            threading.Thread(target=_refresh, daemon=True, name="oncord-clearurls").start()
    finally:
        _loading.release()


load_rules(FALLBACK)
if not OFFLINE:
    try:
        load_rules(json.loads(CACHE.read_text(encoding="utf-8")))
    except Exception:
        pass


def clean_link(link):
    for provider in providers:
        if provider.covers(link):
            link = provider.clean(link)
    return link


def clean_text(text):

    def swap(m):
        link = m[0].rstrip(AFTER_LINK)
        return clean_link(link) + m[0][len(link) :]

    return LINK.sub(swap, text)


def on_request(req):
    body = outgoing_message(req)
    if isinstance(body, dict) and isinstance(body.get("content"), str):
        ensure_rules()
        new = clean_text(body["content"])
        if new != body["content"]:
            body["content"] = new
            set_json_body(req, body)
