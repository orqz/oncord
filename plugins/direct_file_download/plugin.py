# SPDX-License-Identifier: GPL-3.0-or-later
"""Saves files from messages in Downloads. native.c gives on_command the link that Phoenix was about to open in the
browser."""

import threading
import urllib.parse

import downloads
from oncord_api import notify, open_link

NAME = "DirectFileDownload"
DESCRIPTION = "Saves files from messages in Downloads instead of opening your browser"
CATEGORY = "Utility"
HOW = "Click a file's name or its download button"
NATIVE = True
RESTART_NEEDED = False
EVENTS = ()

HOSTS = ("cdn.discordapp.com", "media.discordapp.net")
SLOW = 3  # seconds until it says that a download is running

busy = set()  # a second click does nothing


def file_name(url):
    """The file's name if it's one from a message, else None."""
    try:
        link = urllib.parse.urlsplit(url)
        port = link.port
    except ValueError:
        return None
    if link.scheme != "https" or link.hostname not in HOSTS or port or link.username is not None:
        return None
    if not link.path.startswith(("/attachments/", "/ephemeral-attachments/")):
        return None
    return urllib.parse.unquote(link.path.rsplit("/", 1)[1]) or None


def fetch(url, name):
    slow = threading.Timer(SLOW, notify, (f"Downloading {name}...",))
    slow.daemon = True
    slow.start()
    try:
        path = downloads.save(url, name)
    except OSError:
        slow.cancel()
        open_link(url)  # as without oncord
    else:
        slow.cancel()
        where = "your home folder" if path.parent == path.home() else path.parent.name
        notify(f"Saved {path.name} in {where}.")
    finally:
        busy.discard(url)


def on_command(url):
    name = file_name(url)
    if name and url not in busy:
        busy.add(url)
        threading.Thread(target=fetch, args=(url, name), daemon=True).start()
