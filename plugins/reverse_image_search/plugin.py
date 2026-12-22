# SPDX-License-Identifier: GPL-3.0-or-later

import re
import urllib.parse

from oncord_api import (
    MESSAGE_LINK,
    Recent,
    define_settings,
    fetch_message,
    menu_update,
    message_menu,
    messages_in,
    open_link,
)

NAME = "ReverseImageSearch"
DESCRIPTION = "Searches the web for a picture in a message"
CATEGORY = "Utility"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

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
SETTINGS = define_settings(
    NAME,
    {
        "engine": {
            "type": "select",
            "label": "Search with",
            "description": "The site a picture is looked up on",
            "default": "Google",
            "options": [(e, "Google Lens" if e == "Google" else e) for e in ENGINES],
        },
    },
)
URL = re.compile(r"<?(https?://[^\s<>]+)>?")
IMAGE_EXT = re.compile(r"\.(png|jpe?g|gif|webp|avif|bmp)(\?|$)", re.I)
MAX_IMAGES = 4


def encode(src):
    """JavaScript's encodeURIComponent."""
    return urllib.parse.quote(src, safe="!'()*-._~")


def links(src):
    return [f"{name}: {base + encode(src)}" for name, base in ENGINES.items()]


def images_in(msg):
    out = []
    for a in msg.get("attachments") or []:
        if not isinstance(a, dict) or not a.get("url"):
            continue
        if str(a.get("content_type", "")).startswith("image/") or a.get("width") or IMAGE_EXT.search(a["url"]):
            out.append(a["url"])
    for e in msg.get("embeds") or []:
        if not isinstance(e, dict):
            continue
        for key in ("image", "thumbnail"):
            u = (e.get(key) or {}).get("url")
            if u:
                out.append(u)
                break
    return list(dict.fromkeys(out))


def on_command(args):
    m = MESSAGE_LINK.search(args)
    if m:
        msg, err = fetch_message(m.group(1), m.group(2))
        if err:
            return err
        srcs = images_in(msg)
        if not srcs:
            return "That message has no images."
    else:
        u = URL.search(args)
        if not u:
            return "Use: imagesearch <image URL or message link>"
        srcs = [u.group(1)]
    parts = []
    for i, src in enumerate(srcs[:MAX_IMAGES]):
        head = f"**Image {i + 1}**\n" if len(srcs) > 1 else ""
        parts.append(head + "\n".join(links(src)))
    if len(srcs) > MAX_IMAGES:
        parts.append(f"({len(srcs) - MAX_IMAGES} more images not shown)")
    return "\n\n".join(parts)


KEEP = 5000
has_images = Recent(KEEP)


def menu_search(cid, mid):
    msg, problem = fetch_message(cid, mid)
    if problem:
        return problem
    found = images_in(msg)
    if not found:
        return "That message has no pictures."
    if not open_link(ENGINES[SETTINGS.store.engine] + encode(found[0])):
        return "Couldn't open your browser."
    return None


def note(msg):
    mid = str(msg["id"])
    has_images[mid] = bool(images_in(msg))
    menu_update("message", mid)


def on_dispatch(event, data):
    for msg in messages_in(event, data):
        note(msg)
    return False


def on_response(req, data):
    for msg in messages_in(data=data, path=getattr(req, "oncord_path", "")):
        note(msg)
    return False


message_menu(
    NAME, "search", "Search for This Picture", menu_search, icon="MagnifyingGlass", when=lambda mid: has_images.get(mid)
)
