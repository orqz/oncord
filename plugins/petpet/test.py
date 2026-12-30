# SPDX-License-Identifier: GPL-3.0-or-later
"""petpet: the menu entry makes a GIF, saves it and opens its folder. No network."""

import io
import pathlib
import sys
import tempfile
from pathlib import Path

from PIL import Image, features

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, menu, turn_on

import discord_api


def test_parity_petpet():
    NAME = "petpet"
    pp = P[NAME]
    turn_on(NAME)
    pp.DATA = Path(tempfile.mkdtemp()) / "petpet"
    opened = []
    pp.open_path = opened.append  # never a window on screen

    def newest():
        return max(pp.DATA.glob("*.gif"), key=lambda p: (p.stat().st_mtime_ns, len(p.name), p.name))

    def png(colour, size=(64, 64), kind="PNG"):
        buf = io.BytesIO()
        Image.new("RGB", size, colour).save(buf, kind)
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

    out = menu("user", NAME, "make", "123456789012345678")
    path = newest()
    assert out.startswith("Your petpet GIF is ready (") and out.endswith(path.name) and opened == [pp.DATA], (
        out,
        opened,
    )
    assert fetched == ["https://cdn.discordapp.com/avatars/123456789012345678/abc.png?size=2048"], fetched
    gif = Image.open(path)
    assert gif.n_frames == 10 and gif.size == (128, 128) and gif.info["duration"] == 20 and gif.info["loop"] == 0
    assert gif.info["transparency"] == 255
    gif.seek(0)
    corner = gif.getpixel((0, 127))  # below the avatar, left of it: transparent
    assert corner == 255, corner
    gif.seek(0)
    top = gif.convert("RGBA").getpixel((64, 10))
    assert top[3] > 0 and top[0] > 200 and top[1] > 170, top  # the drawn hand
    gif.seek(9)
    rgb = gif.convert("RGB").getpixel((64, 100))
    assert rgb[0] > 150 and rgb[1] < 90, rgb

    first = path
    assert "is ready" in menu("user", NAME, "make", str(1 << 22)) and newest() != first
    assert fetched[-1] == "https://cdn.discordapp.com/embed/avatars/1.png" and Image.open(newest()).size == (128, 128)

    assert menu("user", NAME, "make", "999999999999999999") == "Failed to fetch user (Discord said 404)."
    assert menu("user", NAME, "make", "8").startswith("petpet failed: cannot identify image")
    assert menu("user", NAME, "make", "9") == "petpet failed: 404 (OSError)"
    assert len(opened) == 2 and len(list(pp.DATA.iterdir())) == 2

    link = "https://example.com/cat.png"
    WEB[link] = png((30, 200, 30))
    assert pp.command("1", {"url": f"<{link}>", "size": 64, "delay": 47}).startswith("Your GIF is ready")
    gif = Image.open(newest())
    assert fetched[-1] == link and gif.size == (64, 64) and gif.info["duration"] == 50
    pp.command("1", {"url": link, "size": 9000, "delay": 1})
    assert Image.open(newest()).size == (512, 512) and Image.open(newest()).info["duration"] == 20
    before = len(fetched)
    for wrong in ({}, {"user": "8", "url": link}, {"url": "file:///etc/hostname"}):
        assert pp.command("1", wrong).startswith(("Pick a person", "The address has to")), wrong
    assert len(fetched) == before

    # a link can lead to anything: only the kinds of pictures that the file window offers are read
    for kind in ("JPEG", "GIF", "WEBP", "BMP", *["AVIF"] * features.check("avif")):
        WEB[link] = png((30, 200, 30), kind=kind)
        assert pp.command("1", {"url": link}) == "Your GIF is ready.", kind
    WEB[link] = png((30, 200, 30), kind="TIFF")
    assert pp.command("1", {"url": link}).startswith("petpet failed: cannot identify image")
    before = len(fetched)

    # a file on this PC: nothing is downloaded or uploaded
    picked = Path(tempfile.mkdtemp()) / "cat.PNG"
    picked.write_bytes(png((30, 30, 220)))
    answers = [[picked], [], None]
    pp.file_picker.pick = lambda *_a, **_k: answers.pop(0)
    assert pp.command("1", {"file": True}).startswith("Your GIF is ready")
    assert Image.open(newest()).convert("RGB").getpixel((64, 100))[2] > 150
    assert pp.command("1", {"file": True}) == "No picture chosen."
    assert pp.command("1", {"file": True}).startswith("Couldn't open a window")
    assert pp.command("1", {"file": True, "user": "8"}).startswith("Pick a person") and not answers
    assert len(fetched) == before

    # their picture in the server the command was used in
    there = {"5": {"avatar": "srv"}, "6": {"avatar": None}}
    asked = []

    def profile(uid, gid=None):
        asked.append((uid, gid))
        return 200, {"user": USERS[uid], "guild_member": there[gid]}

    pp.fetch_profile = profile
    pp.oncord_guilds.channel = {"50": {"guild_id": "5"}, "60": {"guild_id": "6"}, "70": {"guild_id": None}}.get
    ann = "123456789012345678"
    own, usual = f"https://cdn.discordapp.com/guilds/5/users/{ann}/avatars/srv.png?size=2048", pp.avatar_url(USERS[ann])
    WEB[own] = png((10, 10, 10))
    for channel, wanted in (("50", own), ("60", usual), ("70", usual), ("80", usual)):
        assert pp.command(channel, {"user": ann, "server": True}).startswith("Your GIF is ready"), channel
        assert fetched[-1] == wanted, (channel, fetched[-1])
    assert asked == [(ann, "5"), (ann, "6")]
    pp.command("50", {"user": ann})
    assert fetched[-1] == usual and len(asked) == 2

    print("petpet ok")


if __name__ == "__main__":
    test_parity_petpet()
