# SPDX-License-Identifier: GPL-3.0-or-later
"""Looks up a picture on the engine you choose, from its menu. The entry
under oncord takes the message's first picture and the engine from the settings.
The picture's link only goes to that engine, and only when you click."""

import re
from urllib.parse import quote

from oncord_api import (
    Recent,
    define_settings,
    fetch_message,
    menu_update,
    message_menu,
    open_link,
    picture_menu,
    watch_messages,
)

NAME = "ReverseImageSearch"
DESCRIPTION = "Searches the web for a picture in a message"
CATEGORY = "Utility"
HOW = "Right-click a picture"
RESTART_NEEDED = False

# a saved setting holds one of these names: don't rename or remove any
ENGINES = {
    # any picture
    "Google": "https://lens.google.com/uploadbyurl?url=",
    "TinEye": "https://www.tineye.com/search?url=",
    "Bing": "https://www.bing.com/images/search?view=detailv2&iss=sbi&q=imgurl:",
    "Yandex": "https://yandex.com/images/search?rpt=imageview&url=",
    # drawings and anime
    "SauceNAO": "https://saucenao.com/search.php?url=",
    "IQDB": "https://iqdb.org/?url=",
    "trace.moe": "https://trace.moe/?url=",
    # links to many more
    "ImgOps": "https://imgops.com/start?url=",
}
LABELS = {"Google": "Google Lens"}
SETTINGS = define_settings(
    NAME,
    {
        "engine": {
            "type": "select",
            "label": "Search with",
            "description": "The site that the entry under oncord uses",
            "default": "Google",
            "options": [(e, LABELS.get(e, e)) for e in ENGINES],
        },
    },
)
IMAGE_EXT = re.compile(r"\.(png|jpe?g|gif|webp|avif|bmp)(\?|$)", re.I)


def encode(src):
    """JavaScript's encodeURIComponent."""
    return quote(src, safe="!'()*-._~")


def first_picture(msg):
    """The address of the first picture in a message's files, then its embeds, or None."""
    for a in msg.get("attachments") or []:
        if not isinstance(a, dict) or not a.get("url"):
            continue
        if str(a.get("content_type", "")).startswith("image/") or a.get("width") or IMAGE_EXT.search(a["url"]):
            return a["url"]
    for e in msg.get("embeds") or []:
        for key in ("image", "thumbnail"):
            url = (e.get(key) or {}).get("url") if isinstance(e, dict) else None
            if url:
                return url
    return None


has_picture = Recent(5000)  # message id -> bool


def search_with(engine):
    def look_up(_cid, _mid, picture):
        return None if open_link(ENGINES[engine] + encode(picture)) else "Couldn't open your browser."

    return look_up


def menu_search(cid, mid):
    msg, problem = fetch_message(cid, mid)
    if problem:
        return problem
    picture = first_picture(msg)
    if not picture:
        return "That message has no pictures."
    if not open_link(ENGINES[SETTINGS.store.engine] + encode(picture)):
        return "Couldn't open your browser."
    return None


def note(msg):
    mid = str(msg["id"])
    has_picture[mid] = bool(first_picture(msg))
    menu_update("message", mid)


EVENTS, on_dispatch, on_response = watch_messages(note)


message_menu(NAME, "search", "Search for This Picture", menu_search, icon="MagnifyingGlass", when=has_picture.get)
for engine in ENGINES:
    picture_menu(
        NAME,
        engine.lower(),
        LABELS.get(engine, engine),
        search_with(engine),
        icon="MagnifyingGlass",
        submenu="Search for This Picture",
    )
