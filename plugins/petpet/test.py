# SPDX-License-Identifier: GPL-3.0-or-later
"""petpet: the menu entry makes a GIF, saves it and opens its folder.
No network: Discord and the image are faked."""

import io
import pathlib
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, menu, turn_on

import discord_api


def test_parity_petpet():
    NAME = "petpet"
    pp = P[NAME]
    assert "pet" in pp.DESCRIPTION and "headpet gifs" not in pp.DESCRIPTION
    assert not hasattr(pp, "FRAME_URL")  # no third-party frames
    turn_on(NAME)
    pp.DATA = Path(tempfile.mkdtemp()) / "petpet"
    opened = []
    pp.open_path = opened.append  # never a window on screen

    def newest():
        return max(pp.DATA.glob("*.gif"), key=lambda p: (p.stat().st_mtime_ns, len(p.name), p.name))

    def png(colour, size=(64, 64)):
        buf = io.BytesIO()
        Image.new("RGB", size, colour).save(buf, "PNG")
        return buf.getvalue()

    fetched = []
    WEB = {}
    WEB["https://cdn.discordapp.com/avatars/123456789012345678/abc.png?size=2048"] = png((200, 30, 30))
    WEB["https://cdn.discordapp.com/embed/avatars/1.png"] = png((90, 90, 250), (300, 200))
    WEB["https://cdn.discordapp.com/avatars/8/broken.png?size=2048"] = b"not an image"

    def fake_download(url, **_kw):
        fetched.append(url)
        if url not in WEB:
            raise OSError("404")
        return WEB[url]

    def fake_api(method, path, body=None, timeout=10):
        assert discord_api.user_triggered(), "your click, so the limits for automatic requests don't apply"
        assert path.endswith("/profile"), "user accounts get 403 for GET /users/{id}: " + path
        user = USERS.get(path.split("/")[2])
        return (200, {"user": user}) if user else (404, {"message": "Unknown User"})

    USERS = {
        "123456789012345678": {"id": "123456789012345678", "username": "ann", "avatar": "abc"},
        str(1 << 22): {"id": str(1 << 22), "username": "bob", "avatar": None, "discriminator": "0"},
        "8": {"id": "8", "username": "cat", "avatar": "broken"},
        "9": {"id": "9", "username": "dan", "avatar": "gone"},
    }
    pp.download = fake_download
    discord_api.api = fake_api

    # a person's avatar, saved, its folder opened
    out = menu("user", NAME, "make", "123456789012345678")
    path = newest()
    assert out.startswith("Your petpet GIF is ready (") and out.endswith(path.name) and opened == [pp.DATA], (
        out,
        opened,
    )
    assert fetched == ["https://cdn.discordapp.com/avatars/123456789012345678/abc.png?size=2048"], (
        fetched
    )  # only the avatar
    gif = Image.open(path)
    assert gif.n_frames == 10 and gif.size == (128, 128) and gif.info["duration"] == 20 and gif.info["loop"] == 0
    assert gif.info["transparency"] == 255
    gif.seek(0)
    corner = gif.getpixel((0, 127))  # below the avatar, left of it: transparent
    assert corner == 255, corner
    gif.seek(0)
    top = gif.convert("RGBA").getpixel((64, 10))
    assert top[3] > 0 and top[0] > 200 and top[1] > 170, top  # the drawn hand, skin coloured, above the head
    gif.seek(9)
    rgb = gif.convert("RGB").getpixel((64, 100))
    assert rgb[0] > 150 and rgb[1] < 90, rgb  # the red avatar shows through

    # no avatar: the default one, squeezed into the same size
    first = path
    assert "is ready" in menu("user", NAME, "make", str(1 << 22)) and newest() != first
    assert fetched[-1] == "https://cdn.discordapp.com/embed/avatars/1.png" and Image.open(newest()).size == (128, 128)

    # what went wrong becomes a message
    assert menu("user", NAME, "make", "999999999999999999") == "Failed to fetch user (Discord said 404)."
    assert menu("user", NAME, "make", "8").startswith("petpet failed: cannot identify image")
    assert menu("user", NAME, "make", "9") == "petpet failed: 404 (OSError)"
    assert len(opened) == 2 and len(list(pp.DATA.iterdir())) == 2

    print("petpet ok")


if __name__ == "__main__":
    test_parity_petpet()
