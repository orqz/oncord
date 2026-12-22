# SPDX-License-Identifier: GPL-3.0-or-later

import io
import pathlib
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, menu, notes, turn_on

import discord_api
import discord_users
import oncord


def test_parity_petpet():
    NAME = "petpet"
    pp = P[NAME]
    assert "pet" in pp.DESCRIPTION and "headpet gifs" not in pp.DESCRIPTION
    assert not hasattr(pp, "FRAME_URL")  # no third-party frames
    assert pp.ENABLED_BY_DEFAULT is False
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
    WEB["https://example.com/cat.png"] = png((30, 200, 30), (300, 200))
    WEB["https://example.com/notes.txt"] = b"not an image"
    WEB[f"https://cdn.discordapp.com/embed/avatars/{(int(ME) >> 22) % 6}.png"] = png((90, 90, 250))

    def fake_fetch(url, limit=pp.MAX_IMAGE):
        fetched.append(url)
        if url not in WEB:
            raise OSError("404")
        return WEB[url]

    def fake_api(method, path, body=None, timeout=10):
        assert discord_api.user_triggered(), "your command, so the limits for automatic requests don't apply"
        assert path.endswith("/profile"), "user accounts get 403 for GET /users/{id}: " + path
        if path == "/users/123456789012345678/profile":
            return 200, {"user": {"id": "123456789012345678", "username": "ann", "avatar": "abc"}}
        return 404, {"message": "Unknown User"}

    pp.fetch = fake_fetch
    discord_api.api = fake_api
    discord_users.on_dispatch("READY", {"user": {"id": ME, "username": "me", "avatar": None, "discriminator": "0"}})

    assert pp.parse("<@123456789012345678>") == ("<@123456789012345678>", 20, 128)
    assert pp.parse("https://x/y.png delay=40 resolution 256") == ("https://x/y.png", 40, 256)
    assert pp.parse("--delay 30 me") == ("me", 30, 128)
    for bad, why in (
        ("", "Say whose avatar or which picture to use."),
        ("me delay=10", "delay can't go below 20 ms."),
        ("me resolution=5000", "Resolution must be between"),
        ("me delay", "needs a number"),
    ):
        try:
            pp.parse(bad)
            raise AssertionError(bad)
        except ValueError as e:
            assert why in str(e), (bad, e)
    assert "Say whose avatar or which picture to use." in oncord.plugin_command(NAME, "delay=30")

    def run(args, wait=5):
        n = len(notes)
        reply = oncord.plugin_command(NAME, args)
        end = time.time() + wait
        while len(notes) == n and time.time() < end:
            time.sleep(0.02)
        assert len(notes) > n, "no answer to " + args
        return reply, notes[n]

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

    fetched.clear()
    reply, msg = run("https://example.com/cat.png delay=60 resolution=64")
    assert reply == "Making the petpet GIF…" and "is ready" in msg and fetched == ["https://example.com/cat.png"], (
        fetched
    )
    gif = Image.open(newest())
    assert gif.size == (64, 64) and gif.info["duration"] == 60

    _, msg = run("me")
    assert "is ready" in msg and fetched[-1] == f"https://cdn.discordapp.com/embed/avatars/{(int(ME) >> 22) % 6}.png"
    _, out = run("999999999999999999")
    assert out == "Failed to fetch user (Discord said 404).", out
    _, out = run("https://example.com/notes.txt")
    assert out.startswith("petpet failed:"), out
    _, out = run("nobody")
    assert out == "`nobody` isn't a user or an image URL.", out

    print("petpet ok")


if __name__ == "__main__":
    test_parity_petpet()
