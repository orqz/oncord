#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw every picture of oncord's logo from assets/logo.svg. Needs rsvg-convert and ImageMagick.
With a folder of the bunny emotes (emotes/*.gif, static/*.png): only the pages' bunnies. Needs ffmpeg too.

Phoenix keeps badge icons by name, so a changed badge needs a new name (also in site/badges.json). It shows only the
first frame of an animated one.
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS, SITE = ROOT / "assets", ROOT / "site"
BLUE, DARK = "#4043ee", "#01000b"
BADGES = {"oncord-dev-8": BLUE, "oncord-contributor-8": "#1f9e74"}  # name -> colour of the bubble
BADGE_SIZE = 64  # what Phoenix asks for: a bigger one gets blurry
BUNNIES = ("party", "think", "hype", "nom", "dance", "confused", "sleep", "cool", "love", "salute")
FPS = 15  # half the emotes' own
# sky, back and front clouds of each page (the skies are in preload/ui/strip.c)
SKIES = {
    "general": ("#1d1c5e", "#2f2f86", "#4043ee"),
    "plugins": ("#1473e6", "#2f88f2", "#55a2fa"),
    "themes": ("#d6338a", "#e34f9e", "#f072b6"),
    "updater": ("#12805c", "#1f966f", "#36ad85"),
    "backup": ("#c2560c", "#d66a1e", "#e88238"),
}

logo = (ASSETS / "logo.svg").read_text(encoding="utf-8")
x, y, w, h = map(float, re.search(r'viewBox="([^"]+)"', logo)[1].split())
drawing = re.search(r"<svg[^>]*>(.*)</svg>", logo, re.S)[1]

# small pictures: without the two strokes beside the bunny, so it can be bigger
bunny = re.sub(r"<path[^>]*/>", "", drawing, count=2)
BUNNY = (260, 121, 604, 740)


def square(inner, share, background="", box=(x, y, w, h)):
    """An svg with the drawing (its box) centred in a square and as big as `share` of it."""
    x, y, w, h = box
    side = max(w, h) / share
    left, top = x + w / 2 - side / 2, y + h / 2 - side / 2
    if background:
        background = f'<rect x="{left:.2f}" y="{top:.2f}" width="{side:.2f}" height="{side:.2f}" rx="{side * 0.22:.2f}" fill="{background}"/>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:.2f} {top:.2f} {side:.2f} {side:.2f}">'
        f"{background}{inner}</svg>\n"
    )


def png(svg, size, out):
    subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), "-o", str(out)], input=svg.encode(), check=True)


def mask():
    """Phoenix draws an svg in one colour: what is dark in the logo becomes a hole."""
    parts = re.findall(r'<(path|circle) fill="(#\w+)" ([^>]*)/>', drawing)
    sparks, head, ears, face, bubble, dots = parts[:2], parts[2:4], parts[4:6], parts[6:9], parts[10], parts[11:]
    paws = [parts[3], parts[9]]

    def draw(shapes, colour, more=""):
        return "".join(f'<{tag} fill="{colour}"{more} {where}/>' for tag, _, where in shapes)

    edge = ' stroke="#000" stroke-width="22"'
    inside = draw(sparks + head, "#fff") + draw(ears + face, "#000") + draw([bubble], "#fff", edge)
    inside += draw(dots, "#000") + draw(paws, "#fff")
    area = f'x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="{x:g} {y:g} {w:g} {h:g}">'
        f'<mask id="m" maskUnits="userSpaceOnUse" {area}>{inside}</mask><rect {area} fill="#fff" mask="url(#m)"/></svg>'
    )


def c_header(svg):
    text = svg.replace('"', '\\"')
    lines = [text[i : i + 110] for i in range(0, len(text), 110)]
    for i, line in enumerate(lines[:-1]):  # no line ends inside an escape
        if line.endswith("\\"):
            lines[i], lines[i + 1] = line[:-1], "\\" + lines[i + 1]
    body = "\n".join(f'    "{line}"' for line in lines)
    return (
        "// SPDX-License-Identifier: GPL-3.0-or-later\n"
        "// Made by tools/make-images.py from assets/logo.svg.\n"
        "// clang-format off\n"
        f"static const char LOGO_SVG[] =\n{body};\n"
        "// clang-format on\n"
    )


def clouds(back, front, low):
    """A page's two rows of clouds, on 512x128. They repeat, so the picture can follow itself. low: they stay under
    the strip's text, as white on them is hard to read."""
    rows = [
        (back, [(0, 118, 42), (58, 124, 44), (118, 112, 40), (176, 104, 46), (240, 100, 44), (300, 110, 42), (356, 122, 40), (410, 114, 44), (464, 122, 42)]),
        (front, [(20, 146, 48), (84, 138, 42), (140, 150, 46), (204, 146, 44), (262, 138, 40), (318, 148, 46), (380, 140, 46), (440, 150, 44)]),
    ]  # fmt: skip
    drop = (30, 15) if low else (0, 18)
    circles = "".join(
        f'<circle cx="{cx + shift}" cy="{cy + down}" r="{r}" fill="{colour}"/>'
        for (colour, row), down in zip(rows, drop, strict=True)
        for cx, cy, r in row
        for shift in (-512, 0, 512)
    )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 128">{circles}</svg>'


def tiles(svg, count, name, under):
    """Phoenix draws only square pictures, so a wide one is cut into them (twice their size on the page).
    under: the colour of see-through pixels, which shows a little at the edges."""
    with tempfile.TemporaryDirectory() as folder:
        whole = f"{folder}/whole.png"
        subprocess.run(["rsvg-convert", "-w", str(256 * count), "-o", whole], input=svg.encode(), check=True)
        out = ["-define", "webp:lossless=true", "-define", "webp:exact=true", str(ASSETS / f"page/{name}-%d.webp")]
        subprocess.run(
            ["magick", whole, "-background", under, "-alpha", "background", "-crop", "256x256", "+repage", *out],
            check=True,
        )


def bunnies(folder):
    """The bunnies on oncord's pages. The page shows the first frame when they rest, so that is the one most like
    the emote's still picture."""
    for name in BUNNIES:
        with tempfile.TemporaryDirectory() as tmp:
            gif = str(folder / f"emotes/{name}.gif")
            subprocess.run(["ffmpeg", "-v", "error", "-i", gif, "-vf", f"fps={FPS}", f"{tmp}/%03d.png"], check=True)
            frames = sorted(Path(tmp).glob("*.png"))
            still = f"{tmp}/still"
            subprocess.run(
                ["magick", str(folder / f"static/{name}.png"), "-resize", "128x128", f"png:{still}"], check=True
            )

            def unlike(frame, still=still):
                cmd = ["magick", str(frame), f"png:{still}", "-background", DARK, "-alpha", "remove"]
                cmd += ["-metric", "RMSE", "-compare", "-format", "%[distortion]", "info:"]
                return float(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)

            first = frames.index(min(frames, key=unlike))
            # a white edge, so hearts and confetti show on a bright sky
            edge = "( +clone -alpha extract -morphology Dilate Disk:2.5 -background white -alpha shape )"
            edge += " +swap -background none -compose over -composite"
            for i, frame in enumerate(frames[first:] + frames[:first]):
                subprocess.run(["magick", str(frame), *edge.split(), f"{tmp}/turned-{i:03}.png"], check=True)
            out = ["-c:v", "libwebp_anim", "-loop", "0", "-q:v", "70", "-compression_level", "6"]
            out.append(str(ASSETS / f"page/{name}.webp"))
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{tmp}/turned-%03d.png", *out],
                check=True,
            )


def main():
    for page, (_sky, back, front) in SKIES.items():
        tiles(clouds(back, front, page != "general"), 4, f"clouds-{page}", back)
    tiles((ASSETS / "banner-bunny.svg").read_text(encoding="utf-8"), 2, "bunny", SKIES["general"][1])
    (ROOT / "preload/ui/logo.h").write_text(c_header(mask()), encoding="utf-8")
    icon = square(bunny, 0.84, DARK, BUNNY)  # without the two strokes, which push it off centre
    (ASSETS / "icon.svg").write_text(icon, encoding="utf-8")
    png(icon, 256, ASSETS / "icon-256.png")
    for name in "icon.svg", "icon-256.png":
        (SITE / "assets" / name).write_bytes((ASSETS / name).read_bytes())
    (SITE / "assets/logo.svg").write_text(logo, encoding="utf-8")
    (SITE / "assets/banner.png").write_bytes((ASSETS / "banner.png").read_bytes())

    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
        for size in sizes:
            svg = square(bunny, 0.92, DARK, BUNNY) if size < 48 else icon
            png(svg, size, tmp / f"{size}.png")
        subprocess.run(["magick", *(str(tmp / f"{s}.png") for s in sizes), str(ROOT / "windows/app.ico")], check=True)
        tile = tmp / "tile.png"
        png(square("", 0.8, DARK), 128, tile)
        frames = ["(", str(ASSETS / "logo-animated.gif"), "-coalesce", ")"]
        out = ["-resize", "44x44", "-layers", "optimize", str(ASSETS / "icon-animated-44.gif")]
        subprocess.run(["magick", str(tile), "null:", *frames, "-layers", "composite", *out], check=True)

    for name, colour in BADGES.items():
        svg = square(bunny.replace(BLUE, colour), 0.96, box=BUNNY)
        (SITE / f"badges/{name}.svg").write_text(svg, encoding="utf-8")
        png(svg, BADGE_SIZE, SITE / f"badges/{name}.png")


if __name__ == "__main__":
    bunnies(Path(sys.argv[1])) if len(sys.argv) > 1 else main()
