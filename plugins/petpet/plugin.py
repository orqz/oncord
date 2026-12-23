# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes a "pet-pet" GIF, a cartoon hand patting someone's avatar.
GIFs go to petpet/ in the data folder. Pillow is imported where it's used, to keep oncord's start quick."""

import io
import math
import threading
import time

from desktop import open_path
from logs import log
from oncord_api import CDN, data_dir, default_avatar, download, find_user, notify, user_menu

NAME = "petpet"
DESCRIPTION = "Makes a GIF of a hand petting someone's avatar"
CATEGORY = "Chat"
HOW = "Right-click a person, then oncord"
RESTART_NEEDED = False

FRAMES = 10
DELAY = 20  # ms per frame
SIZE = 128  # px, both ways
MAX_AVATAR = 20 * 1024 * 1024  # bytes
DATA = data_dir() / "petpet"

jobs = threading.Lock()  # one GIF at a time

SKIN = (250, 205, 160, 255)
LINE = (70, 45, 30, 255)


def squash(i):
    """0 at rest, 1 at the deepest pat; a cosine over one loop of FRAMES."""
    return (1 - math.cos(2 * math.pi * i / FRAMES)) / 2


def body_box(i, res):
    """Where the picture goes on frame i: (left, top, width, height) in px. It gets wider and flatter as
    the hand presses, feet staying put."""
    s = squash(i)
    w, h = (0.78 + 0.12 * s) * res, (0.70 - 0.18 * s) * res
    bottom = 0.96 * res
    left = (res - w) / 2 + 0.04 * res
    return round(left), round(bottom - h), max(1, round(w)), max(1, round(h))


def paint_hand(res, top, i):
    """A cartoon hand whose fingertips rest on `top`, the picture's upper edge. Drawn 4x large, then shrunk
    for smooth edges."""
    from PIL import Image, ImageDraw

    k = 4
    big = res * k
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = big / 100.0  # drawing unit: 1% of the frame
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


def make_gif(avatar):
    """The petpet GIF as bytes, from a PIL image."""
    from PIL import Image

    res = SIZE
    avatar = avatar.convert("RGBA")
    frames = []
    for i in range(FRAMES):
        x, y, w, h = body_box(i, res)
        canvas = Image.new("RGBA", (res, res), (0, 0, 0, 0))
        canvas.alpha_composite(avatar.resize((w, h), Image.Resampling.BILINEAR), (x, y))
        canvas.alpha_composite(paint_hand(res, y, i))
        frames.append(canvas)

    # one shared palette of 255 colours, picked from every frame side by side; 255 is the see-through
    # background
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
        duration=DELAY,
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


def save(gif):
    DATA.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path, n = DATA / f"petpet-{stamp}.gif", 1
    while path.exists():
        n += 1
        path = DATA / f"petpet-{stamp}-{n}.gif"
    path.write_bytes(gif)
    return path


def make(uid):
    """Make the GIF of this person's avatar, say where it is and open its folder."""
    with jobs:
        user, status, _ = find_user(uid)
        if not user:
            return "Failed to fetch user (Discord said {}).".format(status or "nothing")
        try:
            from PIL import Image

            with Image.open(io.BytesIO(download(avatar_url(user), timeout=15, limit=MAX_AVATAR))) as im:
                gif = make_gif(im)
            path = save(gif)
        except Exception as e:
            log.exception("petpet: could not make the GIF")
            return f"petpet failed: {e} ({e.__class__.__name__})"
        notify(f"Your petpet GIF is ready ({max(1, len(gif) // 1024)} KB): {path.name}")
        open_path(path.parent)
        return None


user_menu(NAME, "make", "Make Petpet GIF", lambda uid, _gid: make(uid))
