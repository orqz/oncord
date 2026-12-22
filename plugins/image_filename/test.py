# SPDX-License-Identifier: GPL-3.0-or-later
"""ImageFilename: which links get a name, and what it is. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_image_filename():
    calls = []

    N = "ImageFilename"
    pl = P[N]
    assert pl.DESCRIPTION
    turn_on(N)

    def shown(link):
        """The lines for a message with only this picture, as an attachment and as an embed."""
        return [
            pl.picture_names({"id": "1", "attachments": [{"url": link}]}),
            pl.picture_names({"id": "1", "embeds": [{"type": "image", "url": link}]}),
        ]

    assert shown("https://cdn.discordapp.com/attachments/1/2/cat.PNG?ex=1") == [["cat.PNG"]] * 2
    assert shown("https://cdn.discordapp.com/attachments/1/2/my%20cat.png") == [["my cat.png"]] * 2
    assert shown("https://cdn.discordapp.com/attachments/1/2/file.txt") == [[], []]
    assert shown("https://media.tenor.com/abc/x")[1] == ["https://media.tenor.com/abc/x"]
    assert shown("https://i.imgur.com/a.gif") == [["https://i.imgur.com/a.gif"]] * 2
    assert shown("https://notimgur.com/a.gif") == [["a.gif"]] * 2
    assert shown("not a url") == shown("http://[broken/a.png") == [[], []]
    # an image type without a known ending still has the name Discord gives
    heic = {
        "url": "https://cdn.discordapp.com/attachments/1/2/a.heic",
        "filename": "a.heic",
        "content_type": "image/heic",
    }
    assert pl.picture_names({"id": "1", "attachments": [heic]}) == ["a.heic"]
    msg = {
        "id": "2",
        "attachments": [
            {"url": "https://cdn.discordapp.com/attachments/1/2/dog.jpg", "content_type": "image/jpeg"},
            {"url": "https://cdn.discordapp.com/attachments/1/2/a.zip", "content_type": "application/zip"},
        ],
        "embeds": [
            {"type": "rich", "image": {"url": "https://x.com/pic.webp"}},
            {"type": "gifv", "url": "https://tenor.com/view/x"},
        ],
    }
    pl.api = FakeApi({("GET", "/channels/1/messages?limit=1&around=2"): (200, [msg])}, calls)
    out = oncord.plugin_command(N, "https://discord.com/channels/@me/1/2")
    assert out.split("\n") == ["dog.jpg", "pic.webp", "https://tenor.com/view/x"], out
    set_setting(N, "showFullUrl", True)
    out = oncord.plugin_command(N, "https://discord.com/channels/@me/1/2")
    assert out.split("\n")[0] == "https://cdn.discordapp.com/attachments/1/2/dog.jpg"
    assert "Use" in oncord.plugin_command(N, "")
    print("ImageFilename ok")


if __name__ == "__main__":
    test_parity_image_filename()
