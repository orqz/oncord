# SPDX-License-Identifier: GPL-3.0-or-later
"""Removes tracking from links in messages you send or edit.

clear_urls_rules.json is a copy of the ClearURLs extension's data.min.json (LGPL-3.0, github.com/ClearURLs/Rules).
A bad pattern could stop the proxy, so new ones come only with oncord's updates, never from the network.
`rules` match whole parameter names, `rawRules` cut text out of the link itself.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote_plus

from oncord_api import json_body, outgoing_message, set_json_body

NAME = "ClearURLs"
DESCRIPTION = "Removes tracking from the links you send"
CATEGORY = "Privacy"

RULES = Path(__file__).with_name("clear_urls_rules.json")
NEW_POST = re.compile(r"^/channels/\d+/threads$")  # in a forum, with its first message inside
LINK = re.compile(r"https?://[^\s<]+")
AFTER_LINK = ".,:;\"')]|>"  # at the end of a link these belong to the sentence around it

providers = []


def _any_of(patterns):
    """One regex for all the patterns, or None. Leaves out what Python can't read: they're written for JS."""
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


load_rules(json.loads(RULES.read_text(encoding="utf-8")))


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
    body = message = outgoing_message(req)
    if req.method == "POST" and NEW_POST.match(req.oncord_path):
        body = json_body(req)
        message = body.get("message") if isinstance(body, dict) else None
    if isinstance(message, dict) and isinstance(message.get("content"), str):
        new = clean_text(message["content"])
        if new != message["content"]:
            message["content"] = new
            set_json_body(req, body)
