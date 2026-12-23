# SPDX-License-Identifier: GPL-3.0-or-later
"""Searches the web for marked text with the engine you choose.
Its entry is below Discord's "Search with Google", which stays. The one under oncord takes the whole message."""

from urllib.parse import quote

from oncord_api import define_settings, fetch_message, message_menu, open_link, text_menu

NAME = "ReplaceGoogleSearch"
DESCRIPTION = "Searches the web with the engine you choose"
CATEGORY = "Utility"
HOW = "Mark text in a message, then right-click it"
RESTART_NEEDED = False

# a saved setting holds one of these names: don't rename or remove any
DEFAULT_ENGINES = {
    # the whole web
    "Google": "https://www.google.com/search?q=",
    "DuckDuckGo": "https://duckduckgo.com/?q=",
    "Bing": "https://www.bing.com/search?q=",
    "Startpage": "https://www.startpage.com/sp/search?query=",
    "Brave": "https://search.brave.com/search?q=",
    "Ecosia": "https://www.ecosia.org/search?q=",
    "Qwant": "https://www.qwant.com/?q=",
    "Mojeek": "https://www.mojeek.com/search?q=",
    "Kagi": "https://kagi.com/search?q=",
    "Yahoo": "https://search.yahoo.com/search?p=",
    "Yandex": "https://yandex.com/search/?text=",
    # one site
    "Wikipedia": "https://wikipedia.org/w/index.php?search=",
    "YouTube": "https://www.youtube.com/results?search_query=",
    "Reddit": "https://www.reddit.com/search?q=",
    "GitHub": "https://github.com/search?q=",
}

SETTINGS = define_settings(
    NAME,
    {
        "customEngineName": {
            "type": "string",
            "label": "Own engine name",
            "description": "What your own search engine is called",
            "default": "",
        },
        "customEngineURL": {
            "type": "string",
            "label": "Own engine address",
            "description": "The address that the searched text is added to",
            "default": "",
        },
        "replacementEngine": {
            "type": "select",
            "label": "Search with",
            "description": "The engine a search opens in",
            "default": "Google",
            "options": [(e, e) for e in DEFAULT_ENGINES] + [("custom", "Your own engine")],
        },
    },
)


def engine_address():
    """Google's while your own engine has no name or address."""
    s = SETTINGS.store
    if s.replacementEngine == "custom" and s.customEngineName.strip() and s.customEngineURL.strip():
        return s.customEngineURL.strip()
    return DEFAULT_ENGINES.get(s.replacementEngine, DEFAULT_ENGINES["Google"])


def engine_name():
    """ "" for Google: Discord's own entry does that."""
    s = SETTINGS.store
    if s.replacementEngine == "custom":
        return s.customEngineName.strip() if s.customEngineURL.strip() else ""
    return "" if s.replacementEngine == "Google" else s.replacementEngine


def encode(text):
    """JavaScript's encodeURIComponent."""
    return quote(text, safe="-_.!~*'()")


def menu_search(cid, mid):
    msg, _problem = fetch_message(cid, mid)
    text = ((msg or {}).get("content") or "").strip()
    if not text:
        return "Nothing to look up: the message is only pictures or embeds."
    return None if open_link(engine_address() + encode(text)) else "Couldn't open your browser."


def menu_marked(_cid, _mid, text):
    return None if open_link(engine_address() + encode(text.strip())) else "Couldn't open your browser."


text_menu(
    NAME,
    "marked",
    lambda: f"Search with {engine_name()}" if engine_name() else "",
    menu_marked,
    icon="MagnifyingGlass",
)
message_menu(NAME, "search", "Look Up on the Web", menu_search, icon="MagnifyingGlass")
