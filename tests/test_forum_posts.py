# SPDX-License-Identifier: GPL-3.0-or-later
"""A new forum post has its message inside the request that makes it (POST /channels/<id>/threads), so
plugins have to change that one too."""

import re

from parity_common import P, send, set_setting, turn_on

POSTS = "/api/v9/channels/9/threads"
REST = {"name": "a `18:30` title", "applied_tags": ["1"]}


def post(message):
    """The message Discord gets; the rest of the post stays as it was."""
    f, body = send("POST", POSTS, {**REST, "message": message})
    assert f.request.path == POSTS and {k: v for k, v in body.items() if k != "message"} == REST, body
    return body["message"]


def test_text():
    link = "https://shop.com/p?id=5&utm_source=nl"
    turn_on()
    assert post({"content": link}) == {"content": link}
    turn_on("ClearURLs")
    assert post({"content": link}) == {"content": "https://shop.com/p?id=5"}
    turn_on("Unindent")
    assert post({"content": "```\n    a\n      b\n```"}) == {"content": "```\na\n  b\n```"}
    turn_on("SendTimestamps")
    assert re.fullmatch(r"at <t:\d+:t>", post({"content": "at `18:30`"})["content"])
    turn_on("TextReplace")
    set_setting("TextReplace", "replacements", "brb => be right back")
    assert post({"content": "brb"}) == {"content": "be right back"}


def test_files():
    turn_on("AnonymiseFileNames")
    slot = {"files": [{"filename": "my_house.png", "file_size": 5, "id": "0"}]}
    new = send("POST", "/api/v9/channels/9/attachments", slot)[1]["files"][0]["filename"]
    got = post({"content": "", "attachments": [{"id": "0", "filename": "my_house.png", "uploaded_filename": "x"}]})
    assert got["attachments"][0]["filename"] == new != "my_house.png", got
    assert not P["AnonymiseFileNames"]._names  # the next upload of it gets another name


def test_silent():
    turn_on("SilentMessages")
    set_setting("SilentMessages", "silent", True)
    set_setting("SilentMessages", "autoDisable", True)
    # a thread without a message doesn't use it up
    assert send("POST", POSTS, {"name": "t", "type": 11})[1] == {"name": "t", "type": 11}
    assert post({"content": "x"}) == {"content": "x", "flags": 4096}
    assert post({"content": "x"}) == {"content": "x"}


def test_without_a_message():
    turn_on("ClearURLs", "Unindent", "SendTimestamps", "TextReplace", "AnonymiseFileNames")
    for body in ({"name": "t", "type": 11}, {"name": "t", "message": None}, {"name": "t", "message": "x"}, [1]):
        assert send("POST", POSTS, body)[1] == body


if __name__ == "__main__":
    test_text()
    test_files()
    test_silent()
    test_without_a_message()
    print("forum posts ok")
