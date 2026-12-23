# SPDX-License-Identifier: GPL-3.0-or-later
"""A Translate button on messages, which shows the translation under the message, and a switch in the chat bar
(native.c) that translates what you send. Through Google Translate's keyless gtx endpoint."""

import json
import re
import urllib.parse

from oncord_api import (
    Recent,
    copy_text,
    define_settings,
    download,
    fetch_message,
    json_body,
    later,
    menu_update,
    message_button,
    message_menu,
    message_note,
    messages_in,
    notice,
    outgoing_message,
    set_json_body,
)

NAME = "Translate"
DESCRIPTION = "Translates messages with Google Translate, and your own before you send them"
CATEGORY = "Chat"
HOW = None
NATIVE = True  # the button in the chat bar
PARTLY_NATIVE = True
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
        "autoTranslate": {
            "type": "bool",
            "label": "Translate your messages",
            "description": "Sends what you write to Google first, and the translation to the chat",
            "default": False,
        },
        "sentOutput": {
            "type": "string",
            "label": "Language of your messages",
            "description": "The language your messages are translated into, such as en or fr",
            "default": "en",
        },
    },
)

URL = "https://translate.googleapis.com/translate_a/single"
SEND_TIMEOUT = 5  # seconds: your message waits for it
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


def google(text, target, timeout=8):
    """(translation, detected source code) from Google; raises on failure."""
    q = urllib.parse.urlencode({"client": "gtx", "sl": "auto", "tl": target, "dt": "t", "q": text})
    data = json.loads(download(URL + "?" + q, timeout=timeout))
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


# What must arrive as it was written: mentions, emojis, timestamps, commands and links
MARKS = re.compile(r"<(?:@[!&]?|#|a?:\w+:|t:|/[^:>\n]+:|id:)[^<>\s]*>|https?://[^\s<>]+|@everyone|@here")
SPACE = r"\s*"


def keep_marks(text, out):
    """`out` with the marks of `text` as they were (Google may put spaces into them), or None if one is lost."""
    marks = MARKS.findall(text)
    for mark in set(marks):
        if mark not in out and mark[0] == "<":
            out = re.sub(SPACE.join(map(re.escape, mark)), lambda _m, mark=mark: mark, out, flags=re.I)
    return out if sorted(MARKS.findall(out)) == sorted(marks) else None


def for_sending(text):
    """(the text to send, what went wrong or None)"""
    target = lang_code(SETTINGS.store.sentOutput) or SETTINGS.store.sentOutput.strip() or "en"
    try:
        out, src = google(text, target, SEND_TIMEOUT)
    except (OSError, ValueError, LookupError, TypeError) as e:
        why = "it refused, too many at once" if getattr(e, "code", None) == 429 else "it didn't answer"
        return text, f"Google Translate didn't work ({why})"
    if src == target:
        return text, None
    out = keep_marks(text, out)
    if not out:
        return text, "Google Translate broke a mention, an emoji or a link"
    if len(out) > 2000 >= len(text):
        return text, "The translation is too long"
    return out, None


def on_request(req):
    if not SETTINGS.store.autoTranslate or req.method != "POST":  # not in edits
        return None
    message = outgoing_message(req)
    text = message.get("content") if isinstance(message, dict) else None
    if not isinstance(text, str) or not any(c.isalpha() for c in MARKS.sub("", text)):
        return None

    def work():
        new, problem = for_sending(text)
        if problem:
            notice("Sent without a translation", f"{problem}, so your message went out as you wrote it.")
        elif new != text:
            body = json_body(req)
            body["content"] = new
            set_json_body(req, body)

    return later(work)


def on_command(args):
    """A click on the icon native.c draws."""
    if args not in ("on", "off"):
        return
    SETTINGS.set("autoTranslate", args == "on")
    if args == "on":
        name = lang_name(lang_code(SETTINGS.store.sentOutput) or SETTINGS.store.sentOutput)
        notice(
            f"Your messages go out in {name}",
            "What you send goes to Google Translate first, until you click the button again.",
        )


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
