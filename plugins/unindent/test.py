# SPDX-License-Identifier: GPL-3.0-or-later
"""Unindent: messages you send or edit, and code blocks as shown."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, answer, dispatch, send, turn_on  # noqa: E402


def test_parity_unindent():
    N = "Unindent"
    un = P[N]
    MSG = "/api/v9/channels/9/messages"
    turn_on(N)
    assert un.DESCRIPTION

    # tabs -> 4 spaces, blank lines ignored, nothing to do without indent
    assert un.unindent("    a\n\n      b") == "a\n\n  b"
    assert un.unindent("\ta\n\t\tb") == "a\n    b"
    assert un.unindent("  a\n  \n  b") == "a\n\nb"
    assert un.unindent("a\n  b") == "a\n  b"
    assert un.unindent("   \n  ") == "   \n  "
    assert un.unindent("all:\n\tcc x.c") == "all:\n\tcc x.c", "nothing to remove: a Makefile keeps its tabs"
    assert un.unindent("  a\tb\n  c") == "a\tb\nc", "tabs inside a line stay"

    # sending and editing
    code = "```py\n    def f():\n        return 1\n```"
    assert send("POST", MSG, {"content": code})[1]["content"] == "```py\ndef f():\n    return 1\n```"
    assert (
        send("PATCH", MSG + "/5", {"content": "x " + code + " y"})[1]["content"]
        == "x ```py\ndef f():\n    return 1\n``` y"
    )
    assert send("POST", MSG, {"content": "```  inline```"})[1]["content"] == "```  inline```"
    # closing fence not on its own line: nothing is added to the message
    assert send("POST", MSG, {"content": "```\n  a\n  b```"})[1]["content"] == "```\na\nb```"
    assert send("POST", MSG, {"content": "```  a\n    b\n```"})[1]["content"] == "```a\n  b\n```"
    assert send("POST", MSG, {"content": "```\n  a\n  ```"})[1]["content"] == "```\na\n```"
    for same in ("```\n  never closed", "```def f():\n    return 1```"):
        assert send("POST", MSG, {"content": same})[1]["content"] == same, same
    out = "```a\n b``` out\n  side"
    assert send("POST", MSG, {"content": out})[1]["content"] == "```a\nb``` out\n  side", "only inside the block"
    assert send("POST", MSG, {"content": "```a``` and ```\n\tx\n```"})[1]["content"] == "```a``` and ```\nx\n```"

    # everyone's code blocks, as shown
    m = dispatch("MESSAGE_CREATE", {"id": "1", "channel_id": "9", "content": "look:\n```js\n  let a\n    b\n```"})
    assert m["content"] == "look:\n```js\nlet a\n  b\n```", m
    m = dispatch(
        "MESSAGE_UPDATE",
        {
            "id": "1",
            "channel_id": "9",
            "content": "```\n\n  x\n  y\n\n```",
            "referenced_message": {"id": "0", "content": "```\n   q\n```"},
        },
    )
    assert m["content"] == "```\n\nx\ny\n\n```" and m["referenced_message"]["content"] == "```\nq\n```", m
    m = dispatch("MESSAGE_CREATE", {"id": "2", "content": "```   one line```"})
    assert m["content"] == "```one line```", m
    m = dispatch("MESSAGE_CREATE", {"id": "3", "content": "no code"})
    assert m["content"] == "no code"
    hist = answer(
        "/api/v9/channels/9/messages?limit=50",
        [
            {"id": "1", "content": "```py\n    x = 1\n```"},
            {"id": "2", "content": "hi", "message_snapshots": [{"message": {"content": "```\n  y\n```"}}]},
        ],
    )
    assert (
        hist[0]["content"] == "```py\nx = 1\n```"
        and hist[1]["message_snapshots"][0]["message"]["content"] == "```\ny\n```"
    )
    one = answer("/api/v9/channels/9/messages/1", {"id": "1", "content": "```\n\tz\n```"})
    assert one["content"] == "```\nz\n```"
    other = answer("/api/v9/users/@me", {"id": "1", "content": "```\n  z\n```"})
    assert other["content"] == "```\n  z\n```"

    print("Unindent parity ok")


if __name__ == "__main__":
    test_parity_unindent()
