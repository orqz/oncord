# SPDX-License-Identifier: GPL-3.0-or-later
"""A plugin's own settings, stored in settings.json -> "config" -> NAME.

    SETTINGS = define_settings(NAME, {
        "showCount": {"type": "bool", "description": "Put the number next to the name", "default": True},
        "colour": {"type": "select", "description": "Which red to use", "default": "soft",
                   "options": [("soft", "A soft red"), ("loud", "A loud red")]},
    })

Read them with SETTINGS.store.showCount or SETTINGS.get("showCount"). Other types: "string", and "color" (six hex
digits; "" puts the default back). "on_change": fn is called with the new value.

Two types save nothing: "button", whose options are buttons and "on_click": fn gets the clicked one's value, "info", only a label
and a text, and "add", a field for something new that "set": fn gets. define_settings(NAME, defs, more=fn) adds fn()'s settings after the others each time the page is
written, for a list that changes. Those have "get": fn() -> value and "set": fn(value) instead of a place in the config. A
"string" may have options too: buttons beside its Edit that set that value. "options" may be a function.
"""

import math
import re

from host import config, save_config

TYPES = ("bool", "select", "string", "number", "color", "button", "info", "add")


def read_colour(text):
    """'#2A1F3D', '2a1f3d' or '#abc' -> '2a1f3d', else ValueError."""
    m = re.fullmatch(r"#?([0-9a-f]{3}|[0-9a-f]{6})", str(text).strip().lower(), re.A)
    if not m:
        raise ValueError("a colour such as #2a1f3d")
    code = m.group(1)
    return code if len(code) == 6 else "".join(c * 2 for c in code)


class _Store:
    def __init__(self, owner):
        object.__setattr__(self, "_owner", owner)

    def __getattr__(self, key):
        return self._owner.get(key)

    def __setattr__(self, key, value):
        self._owner.set(key, value)


class PluginSettings:
    def __init__(self, name, defs, more=None):
        for key, d in defs.items():
            assert d.get("type") in TYPES, f"{name}.{key}: type must be one of {TYPES}"
            if d["type"] == "color":
                d["default"] = read_colour(d["default"])
                d["options"] = [("default", d["default"])]  # the page's Reset
            if d["type"] == "select" and not callable(d["options"]):
                d["options"] = [tuple(o) for o in d["options"]]
        self.name = name
        self.defs = defs
        self.more = more or dict
        self.store = _Store(self)

    def definition(self, key):
        """KeyError if there's none."""
        return self.defs.get(key) or self.more()[key]

    def options(self, d):
        """[(value, label)]"""
        options = d.get("options", [])
        return [tuple(o) for o in (options() if callable(options) else options)]

    def get(self, key):
        return self._value(key, self.definition(key))

    def _value(self, key, d):
        if d["type"] in ("button", "info", "add"):
            return ""
        value = d["get"]() if "get" in d else config(self.name).get(key, d.get("default"))
        try:
            return self._parse(d, value)
        except ValueError:
            return d.get("default")

    def parse(self, key, value):
        """Convert a value, also typed text like "on", to this setting's type. ValueError if it doesn't
        fit."""
        return self._parse(self.definition(key), value)

    def _parse(self, d, value):
        t = d["type"]
        if t == "bool":
            if isinstance(value, bool):
                return value
            s = str(value).strip().lower()
            if s in ("1", "on", "true", "yes", "enable", "enabled"):
                return True
            if s in ("0", "off", "false", "no", "disable", "disabled"):
                return False
            raise ValueError("on or off")
        if t in ("select", "button"):
            s, options = str(value).strip(), self.options(d)
            for v, label in options:
                if s.lower() in (str(v).lower(), label.lower()):
                    return v
            raise ValueError(" or ".join(str(v) for v, _l in options))
        if t == "info":
            raise ValueError("nothing: it's only a text")
        if t == "color":
            return read_colour(value or d["default"])
        if t == "number":
            try:
                n = float(value)
            except (TypeError, ValueError) as e:
                raise ValueError("a number") from e
            if not math.isfinite(n):  # "inf", or too big for a float
                raise ValueError("a number")
            return int(n) if n == int(n) else n
        return "" if value is None else str(value)

    def set(self, key, value):
        d = self.definition(key)
        value = self._parse(d, value)
        if d["type"] == "button" or "set" in d:
            d["on_click" if d["type"] == "button" else "set"](value)
            return value
        cfg = config(self.name)
        cfg[key] = value
        save_config(self.name, cfg)
        change = d.get("on_change")
        if change:
            change(value)
        return value

    def items(self):
        """[(key, definition, current value)] in declaration order."""
        fixed = [(k, d, self.get(k)) for k, d in self.defs.items()]
        return fixed + [(k, d, self._value(k, d)) for k, d in self.more().items()]


def define_settings(name, defs, more=None):
    return PluginSettings(name, defs, more)
