# SPDX-License-Identifier: GPL-3.0-or-later
"""The colours picked under Your Colours on the Themes page.

Kept in settings.json: config -> QuickCSS -> "colours": {"chat": "2a1f3d"}. They win over quickcss.css, which
wins over themes, which win over ClientTheme. A gradient (core/gradients.py) is drawn instead of the first four.
"""

import functools

import gradients
from shades import contrast, fill_in

import plugin_loader
import settings_store
from plugin_settings import read_colour

PLUGIN = "QuickCSS"
KEY = "colours"
GRADIENT = "gradient"  # {"set": "aurora", "angle": 135, "colours": ["0b3038", ...]}, beside "colours"

# part -> (name, description, the token whose colour its square shows, {token: opacity})
_SOLID = 0xFF


def _solid(*tokens):
    return dict.fromkeys(tokens, _SOLID)


STATES = ("default", "hover", "active")
PARTS = {
    "chat": (
        "Chat",
        "Behind the messages and the member list",
        "background-base-lower",
        _solid("background-base-lower", "chat-background"),
    ),
    "lists": (
        "Server and channel lists",
        "The two columns on the left",
        "background-base-lowest",
        _solid("background-base-lowest", "channel-background-default"),
    ),
    "panel": (
        "Your account panel",
        "Your name in the bottom left corner, and Settings",
        "background-base-low",
        _solid("background-base-low", "background-secondary-alt"),
    ),
    "bar": (
        "Chat bar",
        "Where you type your messages",
        "chat-background-default",
        _solid("chat-background-default", "channeltextarea-background", "redesign-chat-input-background"),
    ),
    "text": (
        "Text",
        "Messages, names and titles",
        "text-default",
        _solid(
            "text-default",
            "text-strong",
            "icon-strong",
            "input-text-default",
            "interactive-text-active",
            "interactive-text-hover",
            "interactive-icon-active",
            "interactive-icon-hover",
            "redesign-channel-name-text",
            *(f"control-secondary-{what}-{state}" for what in ("text", "icon") for state in STATES),  # grey buttons
            "control-icon-only-icon-active",
            "control-icon-only-icon-hover",
        ),
    ),
    "faded": (
        "Faded text",
        "Times, channel names and small print",
        "text-muted",
        _solid(
            "text-muted",
            "text-subtle",
            "icon-muted",
            "icon-subtle",
            "channels-default",
            "channel-icon",
            "chat-text-muted",
            "channel-text-area-placeholder",
            "control-icon-only-icon-default",
            "input-placeholder-text-default",
            "interactive-text-default",
            "interactive-icon-default",
            "redesign-channel-name-muted-text",
        ),
    ),
    "links": ("Links", "Web addresses in messages", "text-link", _solid("text-link", "icon-link")),
    "buttons": (
        "Buttons and highlights",
        "Main buttons, and switches that are on",
        "background-brand",
        _solid(
            "background-brand",
            "control-primary-background-default",
            "switch-background-selected-default",
            "checkbox-background-selected-default",
            "radio-background-selected-default",
        ),
    ),
    "mentions": (
        "Mentions",
        "Your @name, and messages that mention you",
        "mention-foreground",
        {
            "mention-foreground": _SOLID,
            "mention-background": 0x33,
            "message-mentioned-background-default": 0x1A,
            "message-mentioned-background-hover": 0x26,
        },
    ),
}

BEHIND = ("chat", "lists", "panel", "bar")  # where a gradient is drawn instead

# set -> (name, its colours in the order of PARTS), made for Discord's dark themes
SETS = {
    "midnight": ("Midnight", "14172b 0d0f1f 1a1e38 20254a e6e8f5 9aa0c4 7fb2ff 4b5bd6 f2c14e"),
    "forest": ("Forest", "16241c 0f1a14 1c2e24 24392d e8f1ea 9db8a6 7fd1a0 2f7d4f e6c35c"),
    "rose": ("Rose", "2b1a22 1f1218 36212b 432936 f8e9ee c9a3b1 ff9ebc b8436b ffc2d4"),
    "ocean": ("Ocean", "0f2530 0a1a23 15313f 1b3d4e e4f2f7 93b7c6 62c8f2 1f7a9e ffd27a"),
    "cocoa": ("Cocoa", "261d18 1a1410 31261f 3d3027 f3eae2 bda695 f0b27a a0623a f5cf7a"),
}


def set_colours(name):
    return dict(zip(PARTS, SETS[name][1].split(), strict=True))


def _saved(key):
    config = settings_store.settings().get("config")
    own = config.get(PLUGIN) if isinstance(config, dict) else None
    return own.get(key) if isinstance(own, dict) else None


def picked():
    """{part: "2a1f3d"} as saved, without anything that isn't a part or a colour."""
    saved = _saved(KEY)
    out = {}
    for part in PARTS if isinstance(saved, dict) else ():
        try:
            out[part] = read_colour(saved.get(part, ""))
        except ValueError:
            pass
    return out


def gradient():
    """The picked gradient, as saved, or None."""
    saved = _saved(GRADIENT)
    try:
        angle, codes = str(saved["angle"]), [read_colour(code) for code in saved["colours"]]
        if angle in gradients.DIRECTIONS and all(codes) and gradients.FEWEST <= len(codes) <= gradients.PICKS:
            return {"set": str(saved.get("set") or ""), "angle": int(angle), "colours": codes}
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    return None


def _save(value, key=KEY):
    def change(data):
        for name in ("config", PLUGIN):
            if not isinstance(data.get(name), dict):
                data[name] = {}
            data = data[name]
        data.pop(key, None)
        if value:
            data[key] = value

    settings_store.edit_settings(change)


def _shade(rgb, light):
    return sum(min(255, round((rgb >> at & 0xFF) * light)) << at for at in (0, 8, 16))


@functools.lru_cache(maxsize=1)
def _gradient_tokens(angle, codes, own):  # QuickCSS asks twice a second
    return gradients.layer(angle, gradients.spread([[int(code, 16), None] for code in codes]), dict(own))


def tokens():
    """{Phoenix token: 0xRRGGBBAA} of the picked colours."""
    out, under = {}, gradient()
    for part, code in picked().items():
        if under and part in BEHIND:
            continue  # kept for when the gradient is off
        rgb = int(code, 16)
        out.update({token: rgb << 8 | alpha for token, alpha in PARTS[part][3].items()})
        if part == "buttons":  # darker under the mouse, and words that show on it
            on_it = 0xFFFFFF if contrast(rgb, 0xFFFFFF) >= 3 else 0x111111
            for state, light in (("default", 1), ("hover", 0.85), ("active", 0.75)):
                out[f"control-primary-background-{state}"] = _shade(rgb, light) << 8 | _SOLID
                out[f"control-primary-text-{state}"] = out[f"control-primary-icon-{state}"] = on_it << 8 | _SOLID
            for what in ("switch", "checkbox", "radio"):
                out[f"{what}-background-selected-hover"] = _shade(rgb, 0.85) << 8 | _SOLID
    if under:
        return dict(_gradient_tokens(under["angle"], tuple(under["colours"]), tuple(out.items())))
    return fill_in(out)


def _gradient_rows(part, now):
    sets = [("", "None"), *((k, v[0]) for k, v in gradients.SETS.items())]
    out = [(part, GRADIENT, "select", (now["set"] or "own") if now else "", "Gradient", "", sets)]
    if now:
        counts = [(str(n), str(n)) for n in range(gradients.FEWEST, gradients.PICKS + 1)]
        ways = list(gradients.DIRECTIONS.items())
        out.append((part, "gradient_angle", "select", str(now["angle"]), "Direction", "", ways))
        out.append((part, "gradient_count", "select", str(len(now["colours"])), "How many colours", "", counts))
        for i, code in enumerate(now["colours"]):
            out.append((part, f"gradient{i + 1}", "color", code, f"Colour {i + 1}", "", [("default", code)]))
    return out


def rows(part):
    """The section's lines for native-state.txt, as settings of `part` (core/settings_page.py)."""
    colours, on = picked(), plugin_loader.is_on(PLUGIN)
    under = gradient()
    shown = colours if on else {}  # a square shows the colour Discord has now
    current = next((name for name in SETS if set_colours(name) == shown and not under), "")
    out = [(part, "set", "select", current, "Ready-made colours", "", [(k, v[0]) for k, v in SETS.items()])]
    out += _gradient_rows(part, under if on else None)
    if colours or under:
        text = "Switch this off to see Discord without them. They are kept."
        out.append((part, "on", "bool", on, "Use my colours", text, ()))
    for key, (name, text, token, _tokens) in PARTS.items():
        if not (under and on and key in BEHIND):
            out.append((part, key, "color", shown.get(key, ""), name, text, [("token", token)]))
    return out


def change(key, value):
    """A click in the section: a part's new colour or a ready-made set ("" for neither), or the switch.
    Picking one switches QuickCSS on.
    """
    on = plugin_loader.is_on(PLUGIN)
    if key == "on":
        _switch(value == "1")
        return
    if key.startswith(GRADIENT):
        _change_gradient(key, value)
        if value and not on:
            _switch(True)
        _apply()
        return
    if key == "set" and (value in SETS or not value):
        colours = set_colours(value) if value else {}
        _save(None, GRADIENT)
    elif key in PARTS:
        colours = picked()
        colours.pop(key, None)
        if value:
            colours[key] = read_colour(value)
    else:
        raise ValueError("no such colour")
    _save(colours)
    if value and not on:
        _switch(True)
    _apply()


def _change_gradient(key, value):
    """The set ("" for no gradient), "gradient_angle", "gradient_count", or "gradient1" and so on: a colour, "" for the
    set's own."""

    def of_set(name):
        _label, angle, codes = gradients.SETS.get(name) or gradients.SETS["aurora"]
        return {"set": name, "angle": angle, "colours": codes.split()}

    now = gradient()
    if key == GRADIENT and (value in gradients.SETS or not value):
        _save(of_set(value) if value else None, GRADIENT)
        return
    if not now:
        raise ValueError("no gradient")
    codes, own = now["colours"], of_set(now["set"])["colours"]
    if key == "gradient_angle" and value in gradients.DIRECTIONS:
        now["angle"] = int(value)
    elif key == "gradient_count" and value.isascii() and value.isdigit() and int(value) <= gradients.PICKS:
        while len(codes) < int(value):
            codes.append(own[len(codes)] if len(codes) < len(own) else f"{gradients.another(int(codes[-1], 16)):06x}")
        now["colours"] = codes[: max(int(value), gradients.FEWEST)]
    elif key in [f"{GRADIENT}{i + 1}" for i in range(len(codes))]:
        i = int(key[len(GRADIENT) :]) - 1
        codes[i] = read_colour(value) if value else own[min(i, len(own) - 1)]
    else:
        raise ValueError("no such part of a gradient")
    _save(now, GRADIENT)


def _switch(on):
    import plugin_switch  # circular: it imports settings_page, which imports this

    plugin_switch.set_plugin(PLUGIN, on)
    _apply()


def _apply():
    """Hand Discord the colours now, not at QuickCSS's next look."""
    plugin = plugin_loader.find(PLUGIN)
    if plugin is not None:
        plugin.sync()
