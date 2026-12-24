# SPDX-License-Identifier: GPL-3.0-or-later
"""How Discord writes times and dates, so that ours beside them look the same: 13:12 or 1:12 PM, 24 Dec or 12/24.

Both come from the synced settings, which pass by here: the time format chosen in Settings > Language & Time and, while
that is on Auto, the language. native-clock.txt tells the native side.
"""

import base64

import chat_rows
import settings_proto
import volumes

APPEARANCE, HOUR_CYCLE = 13, 9  # field numbers
LOCALIZATION, LOCALE, TEXT = 12, 1, 1
AUTO, HOURS_12, HOURS_24 = 0, 1, 2
AMERICAN = "en-US"
# Languages in which Phoenix writes 12 hours by itself
TWELVE = {AMERICAN, "el", "es-419", "hi", "ko", "zh-TW"}

FILE = chat_rows.ChatFile("clock")
_now = {"locale": AMERICAN, "cycle": AUTO}


def hours_24():
    return _now["cycle"] == HOURS_24 or (_now["cycle"] == AUTO and _now["locale"] not in TWELVE)


def american():
    """Month before day?"""
    return _now["locale"] == AMERICAN


def _last(message, number, kind):
    """The last value of a field, which is the one that counts, or None."""
    found = [value for n, k, value, _at in settings_proto.placed(message) if n == number and k == kind]
    return found[-1] if found else None


def learn(packed):
    """Read synced settings, all or a part: what isn't in them stays as it was. True if something changed."""
    data = base64.b64decode(packed + "=" * (-len(packed) % 4))
    new = dict(_now)
    look = _last(data, APPEARANCE, settings_proto.BYTES)
    if look is not None:
        new["cycle"] = _last(look, HOUR_CYCLE, settings_proto.VARINT) or AUTO
    language = _last(data, LOCALIZATION, settings_proto.BYTES)
    locale = _last(language, LOCALE, settings_proto.BYTES) if language else None
    name = _last(locale, TEXT, settings_proto.BYTES) if locale else None
    if name:
        new["locale"] = name.decode("utf-8", "replace")
    changed = new != _now
    _now.update(new)
    write()
    return changed


def write():
    if FILE.option("hours24", int(hours_24())) | FILE.option("american", int(american())):
        FILE.write()


def on_answer(path, data):
    """Discord's answer to a settings request."""
    if volumes.PATH.fullmatch(path) and isinstance(data, dict) and isinstance(data.get("settings"), str):
        learn(data["settings"])


def on_dispatch(event, d):
    if not isinstance(d, dict):
        return
    if event == "READY" and isinstance(d.get("user_settings_proto"), str):
        learn(d["user_settings_proto"])
    elif event == "USER_SETTINGS_PROTO_UPDATE" and isinstance(d.get("settings"), dict):
        settings = d["settings"]
        if settings.get("type") == volumes.PRELOADED and isinstance(settings.get("proto"), str):
            learn(settings["proto"])
