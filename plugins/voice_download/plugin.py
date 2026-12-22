# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import (
    IS_VOICE_MESSAGE,
    MESSAGE_LINK,
    Recent,
    fetch_message,
    menu_update,
    message_menu,
    messages_in,
    open_link,
)

NAME = "VoiceDownload"
DESCRIPTION = "Downloads voice messages as audio files"
CATEGORY = "Voice"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False


def voice_files(msg):
    voice = (msg.get("flags") or 0) & IS_VOICE_MESSAGE
    return [
        a
        for a in msg.get("attachments") or []
        if isinstance(a, dict)
        and a.get("url")
        and ("waveform" in a or (voice and str(a.get("content_type", "")).startswith("audio/")))
    ]


def length(a):
    try:
        s = round(float(a.get("duration_secs")))
    except (TypeError, ValueError):
        return ""
    return f" ({s // 60}:{s % 60:02d})"


def on_command(args):
    m = MESSAGE_LINK.search(args)
    if not m:
        return "Use: voicedl <message link>"
    msg, err = fetch_message(m.group(1), m.group(2))
    if err:
        return err
    files = voice_files(msg)
    if not files:
        return "That message has no voice message."
    return "\n".join("Voice message{}: {}".format(length(a), a["url"]) for a in files)


KEEP = 5000
is_voice = Recent(KEEP)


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


def on_dispatch(event, data):
    for msg in messages_in(event, data):
        note(msg)
    return False


def on_response(req, data):
    for msg in messages_in(data=data, path=getattr(req, "oncord_path", "")):
        note(msg)
    return False


message_menu(
    NAME, "download", "Get Voice Message File", menu_download, icon="Download", when=lambda mid: is_voice.get(mid)
)
