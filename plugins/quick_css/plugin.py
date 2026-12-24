# SPDX-License-Identifier: GPL-3.0-or-later
"""Recolours Phoenix from quickcss.css as you save it.

Phoenix has no CSS, only a palette of named tokens (quick_css_tokens.txt), so only the file's variables count.
native-palette.txt ("token<TAB>rrggbbaa") has the layers of other plugins (oncord_api.palette_layers) at the bottom,
also with QuickCSS off, then the file, then the colours picked under Your Colours (core/colours.py).
"""

import colorsys
import math
import os
import re
import threading
import time
from pathlib import Path

import colours
import gradients
import readable
import shades

import oncord_api
import paths
from files import write_atomic
from logs import log

NAME = "QuickCSS"
DESCRIPTION = "Recolours Discord with colours you pick or a CSS file"
SETUP = "pick colours on the Themes page"
LABEL = "QuickCSS"
CATEGORY = "Appearance"
RESTART_NEEDED = False

DIR = paths.config_dir()
CSS = DIR / "quickcss.css"
PALETTE = DIR / "native-palette.txt"
TOKENS = Path(__file__).with_name("quick_css_tokens.txt").read_text(encoding="utf-8").split()
TOKEN_SET = set(TOKENS)

# Discord web variable -> the Phoenix tokens it sets: older names Vencord themes use, and ones that set
# several tokens. Any other variable sets the token of the same name.
ALIASES = {
    # surfaces: Phoenix draws the chat and the member list with background-base-lower, the server and channel
    # lists with background-base-lowest, the account panel and Settings with background-base-low, the chat bar
    # with chat-background-default
    "background-primary": ("background-base-lower", "chat-background"),
    "bg-base-primary": ("background-base-lower", "chat-background"),
    "background-secondary": ("background-base-lowest", "channel-background-default"),
    "bg-base-secondary": ("background-base-lowest", "channel-background-default"),
    "background-tertiary": ("app-frame-background",),
    "bg-base-tertiary": ("app-frame-background",),
    "background-secondary-alt": ("background-secondary-alt", "background-base-low"),
    "background-floating": ("background-surface-high",),
    "bg-surface-overlay": ("background-surface-high",),
    "background-modifier-hover": ("interactive-background-hover", "message-background-hover"),
    "background-modifier-selected": ("interactive-background-selected",),
    "background-modifier-active": ("interactive-background-active",),
    "background-modifier-accent": ("border-subtle",),
    "background-message-hover": ("message-background-hover",),
    "background-mentioned": ("message-mentioned-background-default",),
    "background-mentioned-hover": ("message-mentioned-background-hover",),
    "channeltextarea-background": (
        "channeltextarea-background",
        "redesign-chat-input-background",
        "chat-background-default",
    ),
    "deprecated-card-bg": ("card-background-default",),
    "input-background": ("input-background-default",),
    # text and icons
    "text-normal": ("text-default",),
    "text-primary": ("text-default",),
    "header-primary": ("text-strong",),
    "header-secondary": ("text-muted",),
    "text-secondary": ("text-muted",),
    "text-positive": ("text-feedback-positive",),
    "text-danger": ("text-feedback-critical",),
    "text-warning": ("text-feedback-warning",),
    "interactive-normal": ("interactive-text-default", "interactive-icon-default"),
    "interactive-hover": ("interactive-text-hover", "interactive-icon-hover"),
    "interactive-active": ("interactive-text-active", "interactive-icon-active"),
    "channels-default": ("channels-default", "channel-icon"),
    # accent
    "brand-experiment": (
        "background-brand",
        "control-primary-background-default",
        "switch-background-selected-default",
    ),
    "brand-500": ("background-brand", "control-primary-background-default", "switch-background-selected-default"),
    "brand-new-500": ("background-brand", "control-primary-background-default", "switch-background-selected-default"),
    # status
    "status-positive": ("status-positive", "status-online"),
    "green-360": ("status-online",),
    "yellow-300": ("status-warning",),
    "red-400": ("status-danger",),
    "status-online": ("status-online", "text-status-online"),
    "status-idle": ("text-status-idle",),
    "status-dnd": ("text-status-dnd",),
    "status-offline": ("text-status-offline",),
}

# Phoenix token -> the variables that set it if nothing else in the file does, the first one there wins
FALLBACKS = {
    "background-base-lowest": (
        "background-tertiary",
        "bg-base-tertiary",
    ),  # the lists have one colour: the channel list's
    "background-base-low": ("background-secondary", "bg-base-secondary"),
}

# parts of their own in the picker (core/colours.py), so only a file's go with its chat colour
OVER_CHAT = {"background-base-low": 2, "chat-background-default": 3.5}

EXAMPLE = """\
/* oncord QuickCSS: Discord's colours, live.

   Phoenix (Discord's new app) has no CSS, so only colours carry over: set
   Discord's colour variables below and Discord recolours itself about a
   second after you save. Everything else in this file is ignored.

   Names: Discord web's (what Vencord themes use, e.g. --background-primary,
   --text-normal, --brand-experiment) or Phoenix's own tokens
   (--background-base-low, --text-default, ...).
   Colours: #hex, rgb(), hsl(), names, var(--x).

   Take the comment marks off a line to try it. Empty file: Discord's own
   colours. */

:root {
  /* --background-primary: #313338; */        /* the chat and member list */
  /* --background-secondary: #2b2d31; */      /* the server and channel lists */
  /* --background-secondary-alt: #232428; */  /* your account panel, Settings */
  /* --channeltextarea-background: #383a40; */  /* the chat bar */
  /* --background-floating: #2b2d31; */       /* menus, profiles, emoji and stickers */
  /* --text-normal: hsl(220 13% 91%); */
  /* --header-primary: #ffffff; */
  /* --text-muted: #949ba4; */
  /* --interactive-normal: #b5bac1; */
  /* --brand-experiment: #5865f2; */
  /* --oncord-gradient: linear-gradient(135deg, #0b3038, #1f2c63, #43206a); */
}
"""

NAMED = {
    "aliceblue": 0xF0F8FF,
    "antiquewhite": 0xFAEBD7,
    "aqua": 0x00FFFF,
    "aquamarine": 0x7FFFD4,
    "azure": 0xF0FFFF,
    "beige": 0xF5F5DC,
    "bisque": 0xFFE4C4,
    "black": 0x000000,
    "blanchedalmond": 0xFFEBCD,
    "blue": 0x0000FF,
    "blueviolet": 0x8A2BE2,
    "brown": 0xA52A2A,
    "burlywood": 0xDEB887,
    "cadetblue": 0x5F9EA0,
    "chartreuse": 0x7FFF00,
    "chocolate": 0xD2691E,
    "coral": 0xFF7F50,
    "cornflowerblue": 0x6495ED,
    "cornsilk": 0xFFF8DC,
    "crimson": 0xDC143C,
    "cyan": 0x00FFFF,
    "darkblue": 0x00008B,
    "darkcyan": 0x008B8B,
    "darkgoldenrod": 0xB8860B,
    "darkgray": 0xA9A9A9,
    "darkgreen": 0x006400,
    "darkgrey": 0xA9A9A9,
    "darkkhaki": 0xBDB76B,
    "darkmagenta": 0x8B008B,
    "darkolivegreen": 0x556B2F,
    "darkorange": 0xFF8C00,
    "darkorchid": 0x9932CC,
    "darkred": 0x8B0000,
    "darksalmon": 0xE9967A,
    "darkseagreen": 0x8FBC8F,
    "darkslateblue": 0x483D8B,
    "darkslategray": 0x2F4F4F,
    "darkslategrey": 0x2F4F4F,
    "darkturquoise": 0x00CED1,
    "darkviolet": 0x9400D3,
    "deeppink": 0xFF1493,
    "deepskyblue": 0x00BFFF,
    "dimgray": 0x696969,
    "dimgrey": 0x696969,
    "dodgerblue": 0x1E90FF,
    "firebrick": 0xB22222,
    "floralwhite": 0xFFFAF0,
    "forestgreen": 0x228B22,
    "fuchsia": 0xFF00FF,
    "gainsboro": 0xDCDCDC,
    "ghostwhite": 0xF8F8FF,
    "gold": 0xFFD700,
    "goldenrod": 0xDAA520,
    "gray": 0x808080,
    "green": 0x008000,
    "greenyellow": 0xADFF2F,
    "grey": 0x808080,
    "honeydew": 0xF0FFF0,
    "hotpink": 0xFF69B4,
    "indianred": 0xCD5C5C,
    "indigo": 0x4B0082,
    "ivory": 0xFFFFF0,
    "khaki": 0xF0E68C,
    "lavender": 0xE6E6FA,
    "lavenderblush": 0xFFF0F5,
    "lawngreen": 0x7CFC00,
    "lemonchiffon": 0xFFFACD,
    "lightblue": 0xADD8E6,
    "lightcoral": 0xF08080,
    "lightcyan": 0xE0FFFF,
    "lightgoldenrodyellow": 0xFAFAD2,
    "lightgray": 0xD3D3D3,
    "lightgreen": 0x90EE90,
    "lightgrey": 0xD3D3D3,
    "lightpink": 0xFFB6C1,
    "lightsalmon": 0xFFA07A,
    "lightseagreen": 0x20B2AA,
    "lightskyblue": 0x87CEFA,
    "lightslategray": 0x778899,
    "lightslategrey": 0x778899,
    "lightsteelblue": 0xB0C4DE,
    "lightyellow": 0xFFFFE0,
    "lime": 0x00FF00,
    "limegreen": 0x32CD32,
    "linen": 0xFAF0E6,
    "magenta": 0xFF00FF,
    "maroon": 0x800000,
    "mediumaquamarine": 0x66CDAA,
    "mediumblue": 0x0000CD,
    "mediumorchid": 0xBA55D3,
    "mediumpurple": 0x9370DB,
    "mediumseagreen": 0x3CB371,
    "mediumslateblue": 0x7B68EE,
    "mediumspringgreen": 0x00FA9A,
    "mediumturquoise": 0x48D1CC,
    "mediumvioletred": 0xC71585,
    "midnightblue": 0x191970,
    "mintcream": 0xF5FFFA,
    "mistyrose": 0xFFE4E1,
    "moccasin": 0xFFE4B5,
    "navajowhite": 0xFFDEAD,
    "navy": 0x000080,
    "oldlace": 0xFDF5E6,
    "olive": 0x808000,
    "olivedrab": 0x6B8E23,
    "orange": 0xFFA500,
    "orangered": 0xFF4500,
    "orchid": 0xDA70D6,
    "palegoldenrod": 0xEEE8AA,
    "palegreen": 0x98FB98,
    "paleturquoise": 0xAFEEEE,
    "palevioletred": 0xDB7093,
    "papayawhip": 0xFFEFD5,
    "peachpuff": 0xFFDAB9,
    "peru": 0xCD853F,
    "pink": 0xFFC0CB,
    "plum": 0xDDA0DD,
    "powderblue": 0xB0E0E6,
    "purple": 0x800080,
    "rebeccapurple": 0x663399,
    "red": 0xFF0000,
    "rosybrown": 0xBC8F8F,
    "royalblue": 0x4169E1,
    "saddlebrown": 0x8B4513,
    "salmon": 0xFA8072,
    "sandybrown": 0xF4A460,
    "seagreen": 0x2E8B57,
    "seashell": 0xFFF5EE,
    "sienna": 0xA0522D,
    "silver": 0xC0C0C0,
    "skyblue": 0x87CEEB,
    "slateblue": 0x6A5ACD,
    "slategray": 0x708090,
    "slategrey": 0x708090,
    "snow": 0xFFFAFA,
    "springgreen": 0x00FF7F,
    "steelblue": 0x4682B4,
    "tan": 0xD2B48C,
    "teal": 0x008080,
    "thistle": 0xD8BFD8,
    "tomato": 0xFF6347,
    "turquoise": 0x40E0D0,
    "violet": 0xEE82EE,
    "wheat": 0xF5DEB3,
    "white": 0xFFFFFF,
    "whitesmoke": 0xF5F5F5,
    "yellow": 0xFFFF00,
    "yellowgreen": 0x9ACD32,
}

MAX_VALUE = 1000  # characters; no colour is longer
MAX_LINKS = 200  # variables that lead to each other, one after another

_NUM = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?"


def _channel(text, scale):
    """A number or percentage -> 0..1 of `scale` (255 for rgb, 1 for alpha/hsl)."""
    text = text.strip()
    if text.lower() == "none":
        return 0.0
    if not re.fullmatch(_NUM + "%?", text, re.I):
        raise ValueError(text)
    if text.endswith("%"):
        return float(text[:-1]) / 100
    return float(text) / scale


def _hue(text):
    m = re.fullmatch(f"({_NUM})(deg|grad|rad|turn)?", text.strip().lower())
    if not m:
        raise ValueError(text)
    v, unit = float(m.group(1)), m.group(2) or "deg"
    return {"deg": v, "grad": v * 0.9, "rad": math.degrees(v), "turn": v * 360}[unit] % 360 / 360


def _args(inner):
    """rgb()/hsl() arguments, comma or space syntax, with an optional "/ alpha"."""
    alpha = None
    if "/" in inner:
        inner, alpha = inner.split("/", 1)
    parts = [p for p in re.split(r"[\s,]+", inner.strip()) if p]
    if alpha is None and len(parts) == 4:
        parts, alpha = parts[:3], parts[3]
    if len(parts) != 3:
        raise ValueError(inner)
    return parts, alpha


def _byte(x):
    return max(0, min(255, round(x * 255)))


def parse_color(value):
    """A CSS colour -> 0xRRGGBBAA, or None if it isn't one we read."""
    v = value.strip().lower()
    if v.endswith("!important"):
        v = v[:-10].strip()
    if v == "transparent":
        return 0
    if v in NAMED:
        return NAMED[v] << 8 | 0xFF
    m = re.fullmatch(r"#([0-9a-f]{3,8})", v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) == 6:
            h += "ff"
        return int(h, 16) if len(h) == 8 else None
    m = re.fullmatch(r"(rgba?|hsla?)\((.*)\)", v)
    if not m:
        return None
    try:
        parts, alpha = _args(m.group(2))
        a = 1.0 if alpha is None else _channel(alpha, 1)
        if m.group(1).startswith("rgb"):
            r, g, b = (_channel(p, 255) for p in parts)
        else:
            h = _hue(parts[0])
            s, line = (_channel(p, 100) for p in parts[1:])  # CSS 4 allows bare numbers here
            r, g, b = colorsys.hls_to_rgb(h, max(0.0, min(1.0, line)), max(0.0, min(1.0, s)))
    except (ValueError, ZeroDivisionError):
        return None
    return _byte(r) << 24 | _byte(g) << 16 | _byte(b) << 8 | _byte(a)


def declarations(css):
    """The custom properties in a CSS file, in order: [(name without --, value)]."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [
        (m.group(1).lower(), m.group(2).strip()) for m in re.finditer(r"--([a-z0-9_-]+)\s*:\s*([^;{}]*)", css, re.I)
    ]


def resolve(value, defined, known, depth=0):
    """Put in var(--x) and var(--x, fallback) from the file's own variables. None if one isn't there, they
    lead back to each other, or the value gets too long. known: the variables resolved so far, filled in
    here."""

    def sub(m):
        name, fallback = m.group(1).lower(), m.group(2)
        if name in defined and name not in known and depth < MAX_LINKS:
            known[name] = None  # what a loop finds when it gets back here
            known[name] = resolve(defined[name], defined, known, depth + 1)
        if known.get(name) is not None:
            return known[name]
        return fallback.strip() if fallback is not None else m.group(0)

    for _ in range(10):
        if len(value) > MAX_VALUE:
            return None
        new = re.sub(r"var\(\s*--([a-z0-9_-]+)\s*(?:,\s*([^()]*(?:\([^()]*\))?[^()]*))?\)", sub, value, flags=re.I)
        if new == value:
            break
        value = new
    return None if "var(" in value.lower() else value


def tokens_for(name):
    if name in ALIASES:
        return ALIASES[name]
    return (name,) if name in TOKEN_SET else ()


def compile_css(css):
    """{"colors": {token: 0xRRGGBBAA}} of a CSS file. Variables that aren't a colour or a token are
    skipped."""
    decls = declarations(css)
    defined = dict(decls)
    colors, known, found = {}, {}, {}
    for name, value in decls:
        rgba = parse_color(resolve(value, defined, known) or "")
        if rgba is not None:
            found[name] = rgba
            colors.update(dict.fromkeys(tokens_for(name), rgba))
    for token, names in FALLBACKS.items():
        rgba = next((found[n] for n in names if n in found), None)
        if token not in colors and rgba is not None:
            colors[token] = rgba
    drawn = gradients.parse(resolve(defined.get(gradients.VARIABLE, ""), defined, known), parse_color)
    if drawn:
        return {"colors": gradients.layer(*drawn, colors)}
    shades.fill_in(colors, OVER_CHAT)
    return {"colors": shades.fill_in(colors)}


def palette_text(colors):
    """native-palette.txt's text, in palette order (as the C side reads it)."""
    order = {t: i for i, t in enumerate(TOKENS)}
    plain = sorted((t for t in colors if t[0] != "@"), key=lambda t: order.get(t, len(order)))
    return "".join(f"{t}\t{colors[t]:08x}\n" for t in plain) + gradients.lines(colors)


def _known(colors):
    return {t: value for t, value in colors.items() if t.removeprefix("@") in TOKEN_SET}


state = {"mtime": None, "colors": {}, "merged": None, "written": None}
_lock = threading.Lock()
_logged = set()


def log_once(text):
    """Log the error being handled. sync() runs twice a second, so each only once."""
    if text not in _logged:
        _logged.add(text)
        log.exception("QuickCSS: %s", text)


def enabled():
    data = oncord_api.hooks["settings"]()
    return bool(data.get("plugins", {}).get(NAME, False))


def ensure_file():
    if not CSS.exists():
        DIR.mkdir(parents=True, exist_ok=True)
        CSS.write_text(EXAMPLE, encoding="utf-8")


def open_file():
    """The path of quickcss.css, made if missing. Works with the plugin off too."""
    ensure_file()
    return CSS


def write_palette(text):
    if state["written"] != text or not PALETTE.exists():
        write_atomic(PALETTE, text)
        state["written"] = text


def layer_colors():
    """{token: rgba} of the other plugins that are on, merged in name order."""
    colors = {}
    for name in sorted(oncord_api.palette_layers):
        if not oncord_api.hooks["plugin_enabled"](name):
            continue
        try:
            layer = oncord_api.palette_layers[name]() or {}
        except Exception:  # one bad layer mustn't stop the others
            log_once(f"{name}'s colours failed")
            continue
        colors.update(_known(layer))
    return colors


def sync():
    """Write native-palette.txt from the other plugins' layers and, if QuickCSS is on, quickcss.css and the
    picked colours."""
    with _lock:
        colors = layer_colors()
        if not enabled():
            state["mtime"] = None
        else:
            try:
                ensure_file()
                mtime = CSS.stat().st_mtime_ns
                if mtime != state["mtime"]:
                    css = CSS.read_text(encoding="utf-8", errors="replace")
                    state.update(mtime=mtime, colors=compile_css(css)["colors"])
            except OSError:
                log_once("quickcss.css could not be read")
            colors.update(state["colors"])
            colors.update(_known(colours.tokens()))
        if colors != state["merged"] or not PALETTE.exists():  # twice a second, and filling in takes a while
            merged = dict(colors)
            write_palette(palette_text(_known(readable.fill_in(colors))))
            state["merged"] = merged


def watch(interval=0.5):
    while True:
        time.sleep(interval)  # first: the proxy hands plugins its settings once it has loaded them
        try:
            sync()
        except Exception:
            log_once("the colours could not be updated")


# not in the tests, which only import the module
if not os.environ.get("ONCORD_NO_NATIVE_BRIDGE"):
    threading.Thread(target=watch, daemon=True, name="oncord-quickcss").start()
