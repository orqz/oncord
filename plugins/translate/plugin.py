# SPDX-License-Identifier: GPL-3.0-or-later
"""A Translate button on messages, which shows the translation under the message.
Through Google Translate's keyless gtx endpoint, and only when you click."""

import json
import urllib.parse

from oncord_api import (
    Recent,
    copy_text,
    define_settings,
    download,
    fetch_message,
    menu_update,
    message_button,
    message_menu,
    message_note,
    messages_in,
)

NAME = "Translate"
DESCRIPTION = "Translates a message into your language with Google Translate"
CATEGORY = "Chat"
HOW = None
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "receivedOutput": {
            "type": "string",
            "label": "Language",
            "description": "The language to translate into, such as en or fr",
            "default": "en",
        },
    },
)

URL = "https://translate.googleapis.com/translate_a/single"
NOTICE = 250  # characters of a translation that fit in a notice

# Google's language codes (a subset of Vencord's languages.ts)
LANGUAGES = {
    "af": "Afrikaans",
    "ar": "Arabic",
    "bg": "Bulgarian",
    "bn": "Bangla",
    "bs": "Bosnian",
    "ca": "Catalan",
    "cs": "Czech",
    "cy": "Welsh",
    "da": "Danish",
    "de": "German",
    "el": "Greek",
    "en": "English",
    "eo": "Esperanto",
    "es": "Spanish",
    "et": "Estonian",
    "fa": "Persian",
    "fi": "Finnish",
    "fil": "Filipino",
    "fr": "French",
    "ga": "Irish",
    "he": "Hebrew",
    "iw": "Hebrew",
    "hi": "Hindi",
    "hr": "Croatian",
    "hu": "Hungarian",
    "hy": "Armenian",
    "id": "Indonesian",
    "is": "Icelandic",
    "it": "Italian",
    "ja": "Japanese",
    "ka": "Georgian",
    "kk": "Kazakh",
    "ko": "Korean",
    "la": "Latin",
    "lt": "Lithuanian",
    "lv": "Latvian",
    "mk": "Macedonian",
    "ms": "Malay",
    "nl": "Dutch",
    "no": "Norwegian",
    "pl": "Polish",
    "pt": "Portuguese",
    "ro": "Romanian",
    "ru": "Russian",
    "sk": "Slovak",
    "sl": "Slovenian",
    "sq": "Albanian",
    "sr": "Serbian",
    "sv": "Swedish",
    "sw": "Swahili",
    "ta": "Tamil",
    "th": "Thai",
    "tl": "Filipino",
    "tr": "Turkish",
    "uk": "Ukrainian",
    "ur": "Urdu",
    "vi": "Vietnamese",
    "zh-CN": "Chinese (Simplified)",
    "zh-TW": "Chinese (Traditional)",
}


def lang_code(text):
    """A language code or name ("es", "Spanish", "chinese") as Google's code, or None."""
    t = text.strip()
    for code, name in LANGUAGES.items():
        if t.lower() in (code.lower(), name.lower()):
            return code
    hits = [c for c, n in LANGUAGES.items() if len(t) >= 3 and n.lower().startswith(t.lower())]
    return hits[0] if hits else None


def lang_name(code):
    return LANGUAGES.get(code) or code or "?"


def google(text, target):
    """(translation, detected source code) from Google; raises on failure."""
    q = urllib.parse.urlencode({"client": "gtx", "sl": "auto", "tl": target, "dt": "t", "q": text})
    data = json.loads(download(URL + "?" + q, timeout=8))
    # [[["translated", "original", ...], ...], null, "detected", ...]
    out = "".join(part[0] for part in data[0] or [] if isinstance(part, list) and part and part[0])
    return out, data[2] if len(data) > 2 else None


def message_text(cid, mid):
    msg, problem = fetch_message(cid, mid)
    if problem:
        return None, problem
    text = (
        msg.get("content")
        or " ".join(
            e.get("description") or e.get("title") or "" for e in msg.get("embeds") or [] if isinstance(e, dict)
        ).strip()
    )
    return (text, None) if text else (None, "That message has no text.")


def my_language():
    return lang_code(SETTINGS.store.receivedOutput) or SETTINGS.store.receivedOutput or "en"


no_text = Recent(5000)  # ids of messages without anything to translate
translated = Recent(1000)  # message id -> the text that was translated, while its translation is shown


def has_text(msg):
    embeds = [e for e in msg.get("embeds") or [] if isinstance(e, dict)]
    return bool(msg.get("content") or any(e.get("description") or e.get("title") for e in embeds))


def note(msg):
    mid = str(msg["id"])
    if "content" not in msg:  # only its embeds or pins changed
        return
    if has_text(msg):
        no_text.pop(mid, None)
    else:
        no_text[mid] = True
    if mid in translated and msg["content"] and msg["content"] != translated[mid]:
        hide(mid)  # edited: the translation is of the old text
    menu_update("button", mid)


EVENTS = ("MESSAGE_CREATE", "MESSAGE_UPDATE")


def on_dispatch(event, data):
    for msg in messages_in(event, data):
        note(msg)


def on_response(req, data):
    for msg in messages_in(data=data, path=req.oncord_path):
        note(msg)


def hide(mid):
    translated.pop(mid, None)
    message_note(NAME, mid, None)
    menu_update("button", mid)


def translate(cid, mid):
    text, problem = message_text(cid, mid)
    if problem:
        return problem
    target = my_language()
    try:
        out, src = google(text, target)
    except (OSError, ValueError, LookupError, TypeError) as e:
        return f"Couldn't translate ({e.__class__.__name__})."
    if not out:
        return "Google gave no translation."
    if message_note(NAME, mid, out, f"Translated from {lang_name(src)}"):
        translated[mid] = text
        menu_update("button", mid)
        return None
    # this Phoenix can't show it under the message
    if len(out) <= NOTICE:
        return f"{out} ({lang_name(src)} to {lang_name(target)})"
    if copy_text(out):
        return f"Copied the whole translation, it's a long one: {out[: NOTICE - 60].rstrip()}…"
    return out


message_button(
    NAME,
    "translate",
    "Translate",
    translate,
    icon="Language",
    when=lambda mid: mid not in translated and mid not in no_text,
    shown_unknown=True,
)
message_button(
    NAME, "hide", "Hide Translation", lambda _cid, mid: hide(mid), icon="Language", when=lambda mid: mid in translated
)
message_menu(NAME, "translate", "Translate", translate, icon="Language")
