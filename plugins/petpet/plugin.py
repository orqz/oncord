# SPDX-License-Identifier: GPL-3.0-or-later
# Parts are based on Vencord's petpet (index.ts), GPL-3.0-or-later,
# Copyright (c) 2022 Vendicated and contributors. Changed for oncord, December 2026.
"""Makes a "pet-pet" GIF, a cartoon hand patting someone's avatar or a picture from the web. Pillow is imported where
it's used, to keep oncord's start quick."""

import io
import math
import re
import threading
import time

import file_picker
import oncord_guilds
from desktop import open_path
from logs import log
from oncord_api import (
    CDN,
    SlashCommand,
    data_dir,
    default_avatar,
    download,
    fetch_profile,
    find_user,
    notify,
    slash_option,
    user_menu,
)

NAME = "petpet"
DESCRIPTION = "Makes a GIF of a hand petting someone's avatar or any picture"
CATEGORY = "Chat"
HOW = "Type /petpet, or right-click a person, then oncord"
RESTART_NEEDED = False

FRAMES = 10
DELAY, SLOWEST = 20, 1000  # ms per frame; GIFs count in tens, and programs slow down what is faster than 20
SIZE, SMALLEST, BIGGEST = 128, 32, 512  # px
MAX_AVATAR = 20 * 1024 * 1024  # bytes
DATA = data_dir() / "petpet"
PICTURES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp")
KINDS = ("PNG", "JPEG", "GIF", "WEBP", "AVIF", "BMP")  # the same, as Pillow calls them

jobs = threading.Lock()  # one GIF at a time

SKIN = (250, 205, 160, 255)
LINE = (70, 45, 30, 255)


def squash(i):
    """0 at rest, 1 at the deepest pat; a cosine over one loop of FRAMES."""
    return (1 - math.cos(2 * math.pi * i / FRAMES)) / 2


def body_box(i, res):
    """(left, top, width, height) in px on frame i. It gets wider and flatter, feet staying put."""
    s = squash(i)
    w, h = (0.78 + 0.12 * s) * res, (0.70 - 0.18 * s) * res
    bottom = 0.96 * res
    left = (res - w) / 2 + 0.04 * res
    return round(left), round(bottom - h), max(1, round(w)), max(1, round(h))


def paint_hand(res, top, i):
    """The fingertips rest on `top`. Drawn 4x large, then shrunk for smooth edges."""
    from PIL import Image, ImageDraw

    k = 4
    big = res * k
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = big / 100.0  # 1% of the frame
    tips = top * k + 4 * u  # fingers overlap the head a little
    lean = 3 * u * squash(i)  # wrist dips as it presses
    wide = max(1, round(1.6 * u))
    palm = (38 * u, tips - 28 * u + lean, 86 * u, tips - 6 * u)
    d.rounded_rectangle(palm, radius=10 * u, fill=SKIN, outline=LINE, width=wide)
    for n, x in enumerate((40, 51, 62, 73)):
        reach = (2, 0, 1, 4)[n] * u
        d.rounded_rectangle(
            (x * u, tips - 15 * u, (x + 10) * u, tips - reach), radius=5 * u, fill=SKIN, outline=LINE, width=wide
        )
    d.ellipse((79 * u, tips - 25 * u + lean, 94 * u, tips - 12 * u + lean), fill=SKIN, outline=LINE, width=wide)
    d.rectangle((40 * u + wide, tips - 17 * u, 82 * u - wide, tips - 11 * u), fill=SKIN)  # hide knuckle seams
    return layer.resize((res, res), Image.Resampling.LANCZOS)


def make_gif(avatar, res=SIZE, delay=DELAY):
    from PIL import Image

    avatar = avatar.convert("RGBA")
    frames = []
    for i in range(FRAMES):
        x, y, w, h = body_box(i, res)
        canvas = Image.new("RGBA", (res, res), (0, 0, 0, 0))
        canvas.alpha_composite(avatar.resize((w, h), Image.Resampling.BILINEAR), (x, y))
        canvas.alpha_composite(paint_hand(res, y, i))
        frames.append(canvas)

    # one shared palette, picked from every frame side by side; 255 is the see-through background
    strip = Image.new("RGB", (res * FRAMES, res))
    for i, fr in enumerate(frames):
        strip.paste(fr.convert("RGB"), (i * res, 0), fr)
    shared = strip.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = shared.getpalette()[: 255 * 3]
    shared.putpalette(pal + [0] * (768 - len(pal)))

    out = []
    for fr in frames:
        idx = fr.convert("RGB").quantize(palette=shared, dither=Image.Dither.NONE)
        idx.paste(255, mask=fr.getchannel("A").point(lambda a: 255 if a == 0 else 0))
        out.append(idx)
    buf = io.BytesIO()
    out[0].save(
        buf,
        "GIF",
        save_all=True,
        append_images=out[1:],
        duration=delay,
        loop=0,
        transparency=255,
        disposal=2,
        optimize=False,
    )
    return buf.getvalue()


def avatar_url(user):
    uid = str(user.get("id") or 0)
    if user.get("avatar"):
        return f"{CDN}/avatars/{uid}/{user['avatar']}.png?size=2048"
    return default_avatar(uid, user.get("discriminator"))


def server_avatar(uid, gid):
    """None if they have no own picture there."""
    status, data = fetch_profile(uid, gid) if gid else (0, None)
    member = data.get("guild_member") if status == 200 and isinstance(data, dict) else None
    picture = member.get("avatar") if isinstance(member, dict) else None
    return f"{CDN}/guilds/{gid}/users/{uid}/avatars/{picture}.png?size=2048" if picture else None


def save(gif):
    DATA.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path, n = DATA / f"petpet-{stamp}.gif", 1
    while path.exists():
        n += 1
        path = DATA / f"petpet-{stamp}-{n}.gif"
    path.write_bytes(gif)
    return path


def read(path):
    with open(path, "rb") as f:
        return f.read(MAX_AVATAR)


def make(uid=None, link=None, size=SIZE, delay=DELAY, path=None):
    with jobs:
        if link is None and path is None:
            user, status, _ = find_user(uid)
            if not user:
                return "Failed to fetch user (Discord said {}).".format(status or "nothing")
            link = avatar_url(user)
        try:
            from PIL import Image

            data = read(path) if path else download(link, timeout=15, limit=MAX_AVATAR, anywhere=True)
            with Image.open(io.BytesIO(data), formats=KINDS) as im:
                im.draft("RGB", (2048, 2048))  # a huge JPEG is read smaller
                gif = make_gif(im, size, delay)
            path = save(gif)
        except Exception as e:
            log.exception("petpet: could not make the GIF")
            return f"petpet failed: {e} ({e.__class__.__name__})"
        notify(f"Your petpet GIF is ready ({max(1, len(gif) // 1024)} KB): {path.name}")
        open_path(path.parent)
        return None


user_menu(NAME, "make", "Make Petpet GIF", lambda uid, _gid: make(uid))


def command(channel, values):
    who, link = values.get("user"), str(values.get("url") or "").strip().strip("<>")
    if [bool(who), bool(link), bool(values.get("file"))].count(True) != 1:
        return "Pick a person, give a picture's address or choose a file, one of the three."
    if link and not re.match(r"https?://", link):
        return "The address has to start with https://"
    size = min(max(int(values.get("size") or SIZE), SMALLEST), BIGGEST)
    delay = min(max(round(int(values.get("delay") or DELAY), -1), DELAY), SLOWEST)
    path = None
    if values.get("file"):
        paths = file_picker.pick("Choose a picture", ending=PICTURES, about="Pictures")
        if paths is None:
            return "Couldn't open a window to pick a file. On Linux it needs a desktop portal, zenity or kdialog."
        if not paths:
            return "No picture chosen."
        path = paths[0]
    elif who and values.get("server"):
        link = server_avatar(str(who), (oncord_guilds.channel(channel) or {}).get("guild_id"))
    return make(who, link or None, size, delay, path) or "Your GIF is ready."


def slash_commands():
    options = [
        slash_option("user", "Whose avatar", "person"),
        slash_option("url", "Or the address of a picture"),
        slash_option("file", "Or a picture on your PC: opens a window to choose it", "switch"),
        slash_option("server", "Their picture in this server, if they have one", "switch"),
        slash_option("size", f"How many pixels wide, {SMALLEST} to {BIGGEST}", "whole"),
        slash_option("delay", f"Milliseconds for each frame, from {DELAY}; more is slower", "whole"),
    ]
    return [SlashCommand("petpet", "Makes a GIF of a hand petting someone or something", command, options)]
