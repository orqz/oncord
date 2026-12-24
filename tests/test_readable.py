#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every text can be read on a theme, by numbers: on its own background, in all of Discord's looks."""

import os
import random
import sys
import tempfile
from pathlib import Path

os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
os.environ["ONCORD_DATA_DIR"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

import colours
import gradients
import readable
import shades

import oncord  # noqa: F401
import plugin_loader

Q = plugin_loader.find("QuickCSS")
assert Q

# Phoenix's own see-through backgrounds, from its palettes: token -> ash, light, onyx, dark (or all the same)
LOOKS = ("ash", "light", "onyx", "dark")
OWN = {
    "mention-background": "5865f23d",
    "message-mentioned-background-default": "f8a30014",
    "message-mentioned-background-hover": "f8a3000a f8a3001f f8a3000a f8a3000a",
    "message-highlight-background-default": "5865f229",
    "message-highlight-background-hover": "5865f21f 5865f233 5865f21f 5865f21f",
    "message-automod-background-default": "da3e440d da3e440d f6777414 f6777414",
    "message-background-hover": "97979f1f",
    "background-code": "5865f214 5865f20a 5865f214 5865f214",
    "background-code-addition": "0085451f",
    "background-code-deletion": "d22d391f",
    "interactive-background-selected": "97979f33 97979f3d 97979f3d 97979f33",
    "interactive-background-active": "97979f29 97979f29 97979f33 97979f29",
    "interactive-background-hover": "97979f1f",
    "control-secondary-background-default": "97979f1f",
    "reaction-background-default": "97979f1f",
    "reaction-background-reacted-default": "5865f23d",
}
MESSAGES = [t for t in OWN if t.startswith("message-")]
ROWS = [t for t in OWN if t.startswith("interactive-")]
CODE = [t for t in Q.TOKENS if t.startswith("text-code") and t not in ("text-code-addition", "text-code-deletion")]
FEEDBACK = [f"text-feedback-{kind}" for kind in ("critical", "info", "positive", "warning")]
STATUS = [f"text-status-{kind}" for kind in ("online", "idle", "dnd", "offline")]
SURFACES = [CHAT := "background-base-lower", "background-surface-high", "background-surface-highest"]
SURFACES += ["input-background-default"]
# (texts, what lies behind them on a surface, contrast)
PAIRS = [
    (["mention-foreground"], ["mention-background"], 4.5),
    (["text-default", "text-link"], MESSAGES, 4.4),
    (["text-muted", *FEEDBACK, *STATUS, "text-brand", "input-placeholder-text-default", "input-icon-default"], [], 2.9),
    (CODE, ["background-code"], 4.4),
    (["text-code-addition"], ["background-code-addition"], 4.4),
    (["text-code-deletion"], ["background-code-deletion"], 4.4),
    (["interactive-text-active", "interactive-text-hover"], ROWS, 4.4),
    (["channels-default", "interactive-text-default"], ["interactive-background-hover"], 2.9),
    (["control-secondary-text-default"], ["control-secondary-background-default"], 4.4),
    (["reaction-text-default"], ["reaction-background-default"], 2.9),
    (["reaction-text-reacted-default"], ["reaction-background-reacted-default"], 4.4),
]


def values(token):
    codes = OWN[token].split()
    return [int(code, 16) for code in (codes if len(codes) == 4 else codes * 4)]


def check(made, what):
    """made: a filled-in palette."""
    behind = []
    for token in SURFACES:
        piece = made.get("@" + token)
        behind += [rgb for rgb, _at in piece.stops] if piece else [made[token] >> 8]
    for look, name in enumerate(LOOKS):
        for texts, backgrounds, least in PAIRS:
            for text in texts:
                for rgb in behind:
                    for between in [made.get(t, values(t)[look]) for t in backgrounds] or [0]:
                        got = shades.contrast(made[text] >> 8, readable.over(rgb, between))
                        assert got >= least, (what, name, text, hex(rgb), hex(between), hex(made[text]), got)
    # a spoiler's words, once it's open
    for rgb in behind:
        got = shades.contrast(made["text-default"] >> 8, readable.over(rgb, made["spoiler-revealed-background"]))
        assert got >= 4.4, (what, "spoiler", got)


def test_gradients():
    kinds = [(name, codes.split()) for name, (_label, _angle, codes) in gradients.SETS.items()]
    kinds += [(codes, codes.split()) for codes in ("000000 ffffff", "ffff00 ff00ff", "808080 7f7f7f", "ffffff ffe3ec")]
    dice = random.Random(25)
    kinds += [("picked", [f"{dice.randrange(1 << 24):06x}" for _ in range(dice.randint(2, 4))]) for _ in range(60)]
    for name, codes in kinds:
        stops = gradients.spread([[int(code, 16), None] for code in codes])
        check(readable.fill_in(gradients.layer(135, stops)), (name, codes))


def test_themes():
    """A theme file with only backgrounds, dark or light, and the ready-made sets."""
    for chat, lists in (("313338", "2b2d31"), ("7a1030", "106030"), ("fff0c0", "ffd0d0"), ("000000", "000000")):
        css = f":root {{--background-primary: #{chat}; --background-secondary: #{lists};}}"
        made = readable.fill_in(Q.compile_css(css)["colors"])
        check(made, css)
        assert made["input-background-default"] & 0xFF == 0xFF
        for text in ("channels-default", "interactive-text-default"):  # in the lists
            assert shades.contrast(made[text] >> 8, int(lists, 16)) >= 2.9, (css, text)
    for name in colours.SETS:
        made = {}
        for part, code in colours.set_colours(name).items():
            made.update({t: int(code, 16) << 8 | alpha for t, alpha in colours.PARTS[part][3].items()})
        check(readable.fill_in(shades.fill_in(made)), name)


def test_what_stays():
    """The theme's own colours, and Discord's where the theme leaves the chat alone."""
    made = {CHAT: 0x202030FF, "mention-foreground": 0x123456FF}
    assert readable.fill_in(made)["mention-foreground"] == 0x123456FF
    assert readable.fill_in({"text-link": 0xFF0000FF}) == {"text-link": 0xFF0000FF}
    assert readable.fill_in({CHAT: 0x20203040}) == {CHAT: 0x20203040}  # see-through
    named = {t for *_rest, tokens in readable.TEXTS for t in tokens} | {token for *_rest, token in readable.REST}
    assert named <= Q.TOKEN_SET, named - Q.TOKEN_SET


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
