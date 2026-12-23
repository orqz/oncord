# SPDX-License-Identifier: GPL-3.0-or-later
"""ReverseImageSearch: the engines' links. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, dispatch, menu, set_setting, shows, turn_on  # noqa: E402

import oncord_api  # noqa: E402


def test_parity_reverse_image_search():
    N = "ReverseImageSearch"
    rs = P[N]
    assert rs.DESCRIPTION
    # names that saved settings may hold
    assert {"Google", "Yandex", "SauceNAO", "IQDB", "Bing", "TinEye", "ImgOps"} <= set(rs.ENGINES)
    # encodeURIComponent
    assert rs.encode("https://a.b/c d?x=1&y=(2)!*'~") == "https%3A%2F%2Fa.b%2Fc%20d%3Fx%3D1%26y%3D(2)!*'~"
    turn_on(N)

    # files before embeds, an embed's picture before its thumbnail, nothing that isn't a picture
    zip_file = {"url": "https://cdn/a.zip", "content_type": "application/zip"}
    thumb = {"type": "image", "thumbnail": {"url": "https://i.imgur.com/x.jpg"}}
    rich = {"type": "rich", "image": {"url": "https://e/big.png"}, "thumbnail": {"url": "https://e/small.png"}}
    IMG = "https://cdn.discordapp.com/attachments/1/2/cat.png?ex=a&hm=b"
    assert rs.first_picture({"attachments": [zip_file, {"url": IMG}], "embeds": [thumb]}) == IMG
    assert rs.first_picture({"attachments": [zip_file], "embeds": [rich, thumb]}) == "https://e/big.png"
    assert rs.first_picture({"embeds": [{"type": "rich"}, thumb]}) == "https://i.imgur.com/x.jpg"
    assert rs.first_picture({"attachments": [zip_file], "embeds": None}) is None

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
    for name, address in rs.ENGINES.items():
        set_setting(N, "engine", name)
        assert menu("message", N, "search", "11", "71") is None
        assert opened.pop() == address + "https%3A%2F%2Fcdn%2Fa%20b.png", name
    set_setting(N, "engine", "Google")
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
    # the picture's own menu: that picture, any engine
    for name, address in rs.ENGINES.items():
        assert menu("picture", N, name.lower(), "11", "71", target="https://cdn/2.png?a=1") is None
        assert opened[-1] == address + "https%3A%2F%2Fcdn%2F2.png%3Fa%3D1", name
    print("ReverseImageSearch ok")


if __name__ == "__main__":
    test_parity_reverse_image_search()
