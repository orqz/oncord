# SPDX-License-Identifier: GPL-3.0-or-later
"""A download button on voice messages, also in their menu, which opens the .ogg in your browser.
Discord signs these links, so the message is fetched again each time to get a fresh one."""

from oncord_api import (
    IS_VOICE_MESSAGE,
    Recent,
    fetch_message,
    menu_update,
    message_button,
    message_menu,
    open_link,
    watch_messages,
)

NAME = "VoiceDownload"
DESCRIPTION = "Downloads voice messages as audio files"
CATEGORY = "Voice"
HOW = None
RESTART_NEEDED = False

is_voice = Recent(5000)  # message id -> whether it is a voice message


def voice_files(msg):
    voice = (msg.get("flags") or 0) & IS_VOICE_MESSAGE
    return [
        a
        for a in msg.get("attachments") or []
        if isinstance(a, dict)
        and a.get("url")
        and ("waveform" in a or (voice and str(a.get("content_type", "")).startswith("audio/")))
    ]


def menu_download(cid, mid):
    msg, problem = fetch_message(cid, mid)
    if problem:
        return problem
    files = voice_files(msg)
    if not files:
        return "That message has no voice message."
    return None if open_link(files[0]["url"]) else "Couldn't open your browser."


def note(msg):
    mid = str(msg["id"])
    is_voice[mid] = bool(voice_files(msg))
    menu_update("message", mid)
    menu_update("button", mid)


EVENTS, on_dispatch, on_response = watch_messages(note)


message_button(
    NAME, "download", "Get Voice Message File", menu_download, icon="Download", when=lambda mid: is_voice.get(mid)
)
message_menu(
    NAME, "download", "Get Voice Message File", menu_download, icon="Download", when=lambda mid: is_voice.get(mid)
)
