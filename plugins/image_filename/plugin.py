# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows the file names of a message's pictures: rest the mouse on the picture button over the message, or use its menu.
Tenor, Giphy and Imgur GIFs show the whole link, as their file names say nothing."""

from urllib.parse import unquote, urlsplit

from oncord_api import (
    Recent,
    api,
    button_name,
    define_settings,
    menu_update,
    message_button,
    message_menu,
    watch_messages,
)

NAME = "ImageFilename"
DESCRIPTION = "Shows the file names of a message's pictures in a tooltip"
CATEGORY = "Chat"
HOW = None
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "showFullUrl": {
            "type": "bool",
            "label": "Show the full link",
            "description": "Shows the whole link instead of only the name",
            "default": False,
        },
    },
)

PICTURE_TYPES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif")
GIF_SITES = ("tenor.com", "giphy.com", "imgur.com")
has_images = Recent(5000)  # message id -> whether there is something to show for it


def split(link):
    """(host, file name) of a link; two empty texts if it isn't one."""
    try:
        parts = urlsplit(str(link))
        host = parts.hostname
    except ValueError:
        return "", ""
    return (host, unquote(parts.path.rpartition("/")[2])) if host else ("", "")


def is_picture(name):
    return name.lower().endswith(PICTURE_TYPES)


def attached(msg):
    """(link, file name) of each attached picture. Discord says the name, so any image type counts."""
    for a in msg.get("attachments") or []:
        if isinstance(a, dict) and a.get("url"):
            name = a.get("filename") or split(a["url"])[1]
            if is_picture(name) or str(a.get("content_type") or "").startswith("image/"):
                yield a["url"], name


def embedded(msg):
    """(link, file name) of each picture in the embeds, "" where the link has no picture's name."""
    for e in msg.get("embeds") or []:
        if not isinstance(e, dict):
            continue
        if e.get("type") in ("image", "gifv") and e.get("url"):
            found = [e["url"]]
        else:
            found = [e[k].get("url") for k in ("image", "thumbnail") if isinstance(e.get(k), dict)]
        for link in filter(None, found):
            name = split(link)[1]
            yield link, name if is_picture(name) else ""


def from_gif_site(link):
    """Also true for their subdomains, such as media.tenor.com."""
    return ".".join(split(link)[0].split(".")[-2:]) in GIF_SITES


def picture_names(msg):
    """A line for each picture that has something to say."""
    pictures = dict([*attached(msg), *embedded(msg)])
    whole = SETTINGS.store.showFullUrl
    lines = [link if from_gif_site(link) or (name and whole) else name for link, name in pictures.items()]
    return [line for line in lines if line]


def names(cid, mid):
    status, data = api("GET", f"/channels/{cid}/messages?limit=1&around={mid}")
    msg = next((x for x in data or [] if isinstance(x, dict) and x.get("id") == mid), None) if status == 200 else None
    if not msg:
        return f"Couldn't read that message ({status or 'no answer'})."
    return "\n".join(picture_names(msg)) or "No images with a file name in that message."


def note(msg):
    mid = str(msg["id"])
    lines = picture_names(msg)
    has_images[mid] = bool(lines)
    button_name(mid, ", ".join(lines))
    menu_update("message", mid)


EVENTS, on_dispatch, on_response = watch_messages(note)

message_button(NAME, "names", "Picture Names", names, icon="ImageFile", own_label=True)
message_menu(NAME, "names", "Show Picture Names", names, icon="ImageFile", when=has_images.get)
