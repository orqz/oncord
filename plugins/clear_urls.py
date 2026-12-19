import json
import os
import re
import sys
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import parse_qsl, quote_plus, urlsplit, urlunsplit

from oncord_api import outgoing_message, set_json_body

NAME = "ClearURLs"
DESCRIPTION = "Automatically removes tracking elements from URLs you send"
ENABLED_BY_DEFAULT = False

CLEAR_URLS_JSON_URL = "https://raw.githubusercontent.com/ClearURLs/Rules/master/data.min.json"
CACHE = Path.home() / ".cache/oncord/clearurls.json"
KEEP = 24 * 3600
URL = re.compile(r"""(https?://[^\s<]+[^<.,:;"'>)|\]\s])""")
HAS_URL = re.compile(r"http(s)?://")
OFFLINE = "pytest" in sys.modules or bool(os.environ.get("ONCORD_NO_NATIVE_BRIDGE"))

BUNDLED = Path(__file__).with_name("clear_urls_rules.json")
try:
    FALLBACK = json.loads(BUNDLED.read_text())
except Exception:
    FALLBACK = {"providers": {}}

rules = []
_loading = threading.Lock()
_asked = 0


def _compile(patterns):
    out = []
    for p in patterns or []:
        try:
            out.append(re.compile(p, re.I))
        except re.error:
            pass
    return out


def create_rules(data):
    global rules
    new = []
    for name, prov in ((data or {}).get("providers") or {}).items():
        try:
            pattern = re.compile(prov["urlPattern"], re.I)
        except (KeyError, TypeError, re.error):
            continue
        new.append((name, pattern, _compile(prov.get("rules")), _compile(prov.get("rawRules")),
                    _compile(prov.get("exceptions"))))
    if new:
        rules = new
    return bool(new)


def _download():
    with urllib.request.urlopen(urllib.request.Request(
            CLEAR_URLS_JSON_URL, headers={"user-agent": "oncord"}), timeout=15) as r:
        return json.loads(r.read())


def _refresh():
    try:
        data = _download()
    except Exception:
        return
    if create_rules(data):
        try:
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            tmp = CACHE.with_suffix(".tmp")
            tmp.write_text(json.dumps(data))
            tmp.replace(CACHE)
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


create_rules(FALLBACK)
if not OFFLINE:
    try:
        create_rules(json.loads(CACHE.read_text()))
    except Exception:
        pass


def _qs(s):
    return quote_plus(s, safe="*").replace("~", "%7E")


def _href(scheme, netloc, path, query, fragment):
    host = netloc.rsplit("@", 1)
    host[-1] = host[-1].lower()
    return urlunsplit((scheme.lower(), "@".join(host), path or "/", query, fragment))


def _parse(href):
    try:
        p = urlsplit(href)
        p.port   # noqa: B018 - raises for a bad port
    except ValueError:
        return None
    if p.scheme.lower() not in ("http", "https") or not p.hostname:
        return None
    return p


def replacer(match):
    p = _parse(match)
    if p is None:
        return match
    if not parse_qsl(p.query, keep_blank_values=True):
        return match
    href = _href(p.scheme, p.netloc, p.path, p.query, p.fragment)
    for _name, pattern, prov_rules, raw_rules, exceptions in rules:
        if not pattern.search(href) or any(ex.search(href) for ex in exceptions):
            continue
        params = parse_qsl(p.query, keep_blank_values=True)
        drop = {k for k, _v in params if any(r.search(k) for r in prov_rules)}
        if drop:
            query = "&".join(_qs(k) + "=" + _qs(v) for k, v in params if k not in drop)
            href = _href(p.scheme, p.netloc, p.path, query, p.fragment)
        for raw in raw_rules:
            href = raw.sub("", href, count=1)
        p = _parse(href)
        if p is None:
            return match
        href = _href(p.scheme, p.netloc, p.path, p.query, p.fragment)
    return href


def clean_text(text):
    if not HAS_URL.search(text):
        return text
    return URL.sub(lambda m: replacer(m.group(0)), text)


def on_request(req):
    body = outgoing_message(req)
    if isinstance(body, dict) and isinstance(body.get("content"), str):
        ensure_rules()
        new = clean_text(body["content"])
        if new != body["content"]:
            body["content"] = new
            set_json_body(req, body)
