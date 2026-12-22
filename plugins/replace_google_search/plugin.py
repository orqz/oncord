# SPDX-License-Identifier: GPL-3.0-or-later

from urllib.parse import quote

from oncord_api import MESSAGE_LINK, define_settings, fetch_message, message_menu, open_link

NAME = "ReplaceGoogleSearch"
DESCRIPTION = "Searches the web with the engine you choose"
CATEGORY = "Utility"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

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


def engines():
    out = dict(DEFAULT_ENGINES)
    name, link = SETTINGS.store.customEngineName.strip(), SETTINGS.store.customEngineURL.strip()
    if name and link:
        out[name] = link
    return out


def encode(text):
    return quote(text.strip(), safe="-_.!~*'()")


def message_text(cid, mid):
    msg, _problem = fetch_message(cid, mid)
    return (msg or {}).get("content") or None


def chosen_engines():
    all_engines = engines()
    rep = SETTINGS.store.replacementEngine
    custom = SETTINGS.store.customEngineName.strip()
    if rep == "custom" and custom in all_engines:
        return {custom: all_engines[custom]}
    rep = rep if rep in DEFAULT_ENGINES else "Google"
    return {rep: DEFAULT_ENGINES[rep]}


def links(chosen, text):
    q = encode(text)
    return "\n".join(f"{name}: <{link}{q}>" for name, link in chosen.items())


def on_command(args):
    args = (args or "").strip()
    all_engines = engines()
    if not args:
        return "Use: searchtext [engine] <text or message link>. Engines: " + ", ".join(all_engines)
    first, _, rest = args.partition(" ")
    pick = next((e for e in all_engines if e.lower() == first.lower()), None)
    if pick and rest.strip():
        chosen, text = {pick: all_engines[pick]}, rest
    else:
        chosen, text = chosen_engines(), args
    m = MESSAGE_LINK.search(text)
    if m:
        text = message_text(*m.groups())
        if not text:
            return "Couldn't read that message's text."
    return links(chosen, text)


def menu_search(cid, mid):
    text = message_text(cid, mid)
    if not text or not text.strip():
        return "Nothing to look up: the message is only pictures or embeds."
    ((_name, link),) = chosen_engines().items()
    return None if open_link(link + encode(text)) else "Couldn't open your browser."


message_menu(NAME, "search", "Look Up on the Web", menu_search, icon="MagnifyingGlass")
