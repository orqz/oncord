# SPDX-License-Identifier: GPL-3.0-or-later

import json
import re
import urllib.parse

from oncord_api import MESSAGE_LINK, copy_text, define_settings, download, fetch_message, message_menu

NAME = "Translate"
DESCRIPTION = "Translates a message into your language with Google Translate"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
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

TO = re.compile(r"\s+(?:to|->)\s+([A-Za-z][A-Za-z\- ]{1,30})\s*$", re.I)
URL = "https://translate.googleapis.com/translate_a/single"
LIMIT = 1900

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
    t = (text or "").strip()
    for code, name in LANGUAGES.items():
        if t.lower() in (code.lower(), name.lower()):
            return code
    hits = [c for c, n in LANGUAGES.items() if len(t) >= 3 and n.lower().startswith(t.lower())]
    return hits[0] if hits else None


def lang_name(code):
    return LANGUAGES.get(code) or code or "?"


def google(text, target, source="auto"):
    """(translation, detected source code) from Google; raises on failure."""
    q = urllib.parse.urlencode({"client": "gtx", "sl": source, "tl": target, "dt": "t", "q": text})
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


def on_command(args):
    text = args.strip()
    if not text:
        return None
    target = my_language()
    m = TO.search(text)
    if m and lang_code(m.group(1)):
        target = lang_code(m.group(1))
        text = text[: m.start()].strip()
    link = MESSAGE_LINK.search(text)
    if link:
        text, err = message_text(link.group(1), link.group(2))
        if err:
            return err
    if not text:
        return "Use: translate <text or message link> [to <language>]"
    try:
        out, src = google(text, target)
    except Exception as e:
        return f"Couldn't translate ({e.__class__.__name__})."
    if not out:
        return "Google gave no translation."
    if len(out) > LIMIT:
        out = out[:LIMIT] + "…"
    return f"{out}\n-# {lang_name(src)} → {lang_name(target)}"


NOTICE = 250  # characters of a translation that fit in a notice


def menu_translate(cid, mid):
    text, problem = message_text(cid, mid)
    if problem:
        return problem
    target = my_language()
    try:
        out, src = google(text, target)
    except Exception as e:
        return f"Couldn't translate ({e.__class__.__name__})."
    if not out:
        return "Google gave no translation."
    if len(out) <= NOTICE:
        return f"{out} ({lang_name(src)} to {lang_name(target)})"
    if copy_text(out):
        return f"Copied the whole translation, it's a long one: {out[: NOTICE - 60].rstrip()}…"
    return out


message_menu(NAME, "translate", "Translate", menu_translate, icon="Language")
