# SPDX-License-Identifier: GPL-3.0-or-later
"""ReverseImageSearch: the engines' links. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, dispatch, menu, set_setting, shows, turn_on  # noqa: E402

import oncord
import oncord_api  # noqa: E402
from plugin_commands import plugin_command  # noqa: E402


def test_parity_reverse_image_search():
    N = "ReverseImageSearch"
    rs = P[N]
    assert rs.DESCRIPTION
    assert rs.ENABLED_BY_DEFAULT is False
    # names that saved settings may hold
    assert {"Google", "Yandex", "SauceNAO", "IQDB", "Bing", "TinEye", "ImgOps"} <= set(rs.ENGINES)
    # encodeURIComponent
    assert rs.encode("https://a.b/c d?x=1&y=(2)!*'~") == "https%3A%2F%2Fa.b%2Fc%20d%3Fx%3D1%26y%3D(2)!*'~"
    turn_on(N)

    def cmd(a):
        return oncord.plugin_command(N, a)

    IMG = "https://cdn.discordapp.com/attachments/1/2/cat.png?ex=a&hm=b"
    E = rs.encode(IMG)
    out = cmd(IMG)
    lines = out.split("\n")
    assert sorted(lines) == sorted(
        [
            "Google: https://lens.google.com/uploadbyurl?url=" + E,
            "Yandex: https://yandex.com/images/search?rpt=imageview&url=" + E,
            "SauceNAO: https://saucenao.com/search.php?url=" + E,
            "IQDB: https://iqdb.org/?url=" + E,
            "Bing: https://www.bing.com/images/search?view=detailv2&iss=sbi&q=imgurl:" + E,
            "TinEye: https://www.tineye.com/search?url=" + E,
            "ImgOps: https://imgops.com/start?url=" + E,
            "trace.moe: https://trace.moe/?url=" + E,
        ]
    ), lines
    assert cmd("<" + IMG + ">") == out

    msgs = {
        "22": {
            "id": "22",
            "attachments": [
                {"url": IMG, "content_type": "image/png", "width": 5},
                {"url": "https://cdn/a.zip", "content_type": "application/zip"},
            ],
            "embeds": [
                {"type": "image", "thumbnail": {"url": "https://i.imgur.com/x.jpg"}},
                {"type": "rich", "image": {"url": "https://e/big.png"}, "thumbnail": {"url": "https://e/small.png"}},
            ],
        },
        "23": {"id": "23", "content": "no pics", "attachments": [], "embeds": []},
        "24": {
            "id": "24",
            "attachments": [{"url": f"https://c/{i}.png", "content_type": "image/png"} for i in range(6)],
        },
    }
    oncord_api.api = lambda m, path, body=None, timeout=10: (
        200,
        [msgs[path.rsplit("=", 1)[1]]] if path.rsplit("=", 1)[1] in msgs else [],
    )
    out = cmd("https://discord.com/channels/5/11/22")
    assert out.count("**Image") == 3 and E in out and rs.encode("https://i.imgur.com/x.jpg") in out
    assert rs.encode("https://e/big.png") in out and rs.encode("https://e/small.png") not in out and "a.zip" not in out
    assert cmd("https://discord.com/channels/5/11/23") == "That message has no images."
    out = cmd("https://discord.com/channels/5/11/24")
    assert out.count("**Image") == 4 and out.endswith("(2 more images not shown)")
    assert cmd("hello").startswith("Use:")
    assert plugin_command("ReverseImageSearch", IMG).startswith("Google: ")

    # the menu entry: the message's first picture, on the chosen engine
    opened, PIC = (
        [],
        {
            "id": "71",
            "channel_id": "11",
            "author": {"id": "7"},
            "content": "",
            "attachments": [
                {"url": "https://cdn/a b.png", "content_type": "image/png"},
                {"url": "https://cdn/2.png", "width": 5},
            ],
        },
    )
    rs.open_link = lambda url: opened.append(url) or True
    oncord_api.api = lambda *a, **k: (200, [PIC, {**PIC, "id": "72", "attachments": []}])
    N = "ReverseImageSearch"
    assert menu("message", N, "search", "11", "71") is None
    assert opened == ["https://lens.google.com/uploadbyurl?url=https%3A%2F%2Fcdn%2Fa%20b.png"], opened
    set_setting(N, "engine", "TinEye")
    assert menu("message", N, "search", "11", "71") is None and opened[-1].startswith(
        "https://www.tineye.com/search?url=https%3A"
    )
    assert menu("message", N, "search", "11", "72") == "That message has no pictures." and len(opened) == 2
    dispatch("MESSAGE_CREATE", dict(PIC))
    dispatch("MESSAGE_CREATE", {**PIC, "id": "72", "attachments": []})
    assert shows("message", N, "search", "71") and not shows("message", N, "search", "72")
    print("ReverseImageSearch ok")


if __name__ == "__main__":
    test_parity_reverse_image_search()
