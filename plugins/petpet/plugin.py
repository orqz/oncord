# SPDX-License-Identifier: GPL-3.0-or-later

import io
import math
import re
import threading
import time

from desktop import open_path
from oncord_api import (
    CDN,
    data_dir,
    default_avatar,
    download,
    find_user,
    my_id,
    notify,
    user_action,
    user_id_in,
    user_menu,
)

NAME = "petpet"
DESCRIPTION = "Makes a GIF of a hand petting someone's avatar"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

FRAMES = 10
DEFAULT_DELAY = 20
DEFAULT_RESOLUTION = 128
MAX_RESOLUTION = 1024
MAX_IMAGE = 20 * 1024 * 1024
DATA = data_dir() / "petpet"
URL = re.compile(r"^<?https?://\S+$", re.I)
OPTION = re.compile(r"^-{0,2}(delay|resolution)[=:]?(\d*)$", re.I)
USAGE = "Use: `petpet <user id or @mention | image URL | me> [delay=20] [resolution=128]`"

jobs = threading.Lock()  # one GIF at a time


def fetch(url, limit=MAX_IMAGE):
    data = download(url, timeout=15, limit=limit + 1)
    if len(data) > limit:
        raise ValueError(f"The image is bigger than {limit // (1024 * 1024)} MB.")
    return data


SKIN = (250, 205, 160, 255)
LINE = (70, 45, 30, 255)


def squash(i):
    """0 at rest, 1 at the deepest pat; a cosine over one loop of FRAMES."""
    return (1 - math.cos(2 * math.pi * i / FRAMES)) / 2


def body_box(i, res):
    """Where the picture goes on frame i: (left, top, width, height) in px.
    It gets wider and flatter as the hand presses, feet staying put."""
    s = squash(i)
    w, h = (0.78 + 0.12 * s) * res, (0.70 - 0.18 * s) * res
    bottom = 0.96 * res
    left = (res - w) / 2 + 0.04 * res
    return round(left), round(bottom - h), max(1, round(w)), max(1, round(h))


def paint_hand(res, top, i):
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


def make_gif(avatar, resolution=DEFAULT_RESOLUTION, delay=DEFAULT_DELAY):
    """The petpet GIF as bytes, from a PIL image."""
    from PIL import Image

    res = resolution
    avatar = avatar.convert("RGBA")
    frames = []
    for i in range(FRAMES):
        x, y, w, h = body_box(i, res)
        canvas = Image.new("RGBA", (res, res), (0, 0, 0, 0))
        canvas.alpha_composite(avatar.resize((w, h), Image.Resampling.BILINEAR), (x, y))
        canvas.alpha_composite(paint_hand(res, y, i))
        frames.append(canvas)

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


def parse(args):
    target, delay, resolution = None, DEFAULT_DELAY, DEFAULT_RESOLUTION
    words = (args or "").split()
    i = 0
    while i < len(words):
        m = OPTION.match(words[i])
        if m:
            value = m.group(2)
            if not value and i + 1 < len(words) and words[i + 1].isdigit():
                i += 1
                value = words[i]
            if not value:
                raise ValueError(f"`{m.group(1).lower()}` needs a number.")
            if m.group(1).lower() == "delay":
                delay = int(value)
            else:
                resolution = int(value)
        elif target is None:
            target = words[i]
        i += 1
    if not target:
        raise ValueError("Say whose avatar or which picture to use.")
    if delay < 20:
        raise ValueError("delay can't go below 20 ms.")
    if not 16 <= resolution <= MAX_RESOLUTION:
        raise ValueError(f"Resolution must be between 16 and {MAX_RESOLUTION}.")
    return target, delay, resolution


def source_url(target):
    if target.lower() == "me":
        target = str(my_id() or "")
    uid = user_id_in(target)
    if uid:
        user, status, _ = find_user(uid)
        if not user:
            raise ValueError("Failed to fetch user (Discord said {}).".format(status or "nothing"))
        return avatar_url(user)
    if URL.match(target):
        return target.strip("<>")
    raise ValueError(f"`{target}` isn't a user or an image URL.")


def deliver(gif, path):
    notify(f"Your petpet GIF is ready ({max(1, len(gif) // 1024)} KB): {path.name}")
    open_path(path.parent)


def make(args):
    with jobs:
        _make(args)


def _make(args):
    try:
        from PIL import Image

        target, delay, resolution = parse(args)
        raw = fetch(source_url(target))
        with Image.open(io.BytesIO(raw)) as im:
            im.seek(0)
            avatar = im.convert("RGBA")
        gif = make_gif(avatar, resolution, delay)
        DATA.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path, n = DATA / f"petpet-{stamp}.gif", 1
        while path.exists():
            n += 1
            path = DATA / f"petpet-{stamp}-{n}.gif"
        path.write_bytes(gif)
        deliver(gif, path)
    except ValueError as e:
        notify(str(e))
    except Exception as e:
        notify(f"petpet failed: {e} ({e.__class__.__name__})")


def on_command(args):
    try:
        parse(args)
    except ValueError as e:
        return f"{e}\n{USAGE}"
    threading.Thread(target=user_action(make), args=(args,), daemon=True, name="oncord-petpet").start()
    return "Making the petpet GIF…"


user_menu(NAME, "make", "Make Petpet GIF", lambda uid, _gid: make(uid))
