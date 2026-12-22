# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, dispatch, menu, notes, shows, turn_on

import oncord
import oncord_api


def test_parity_copy_file_contents():
    NAME = "CopyFileContents"
    cf = P[NAME]
    assert cf.DESCRIPTION
    assert cf.ENABLED_BY_DEFAULT is False
    turn_on(NAME)

    FILES = {
        "https://cdn/a.py": b"def f():\n    return '```'\n",
        "https://cdn/big.txt": b"x" * (cf.MAX_BYTES + 50),
        "https://cdn/bin.dat": b"\x89PNG\x00\x00\x01",
        "https://cdn/u16.txt": "h\u00e9llo".encode("utf-16"),
        "https://cdn/cut.txt": ("a" * 9 + "\u00e9").encode(),  # cut inside the last character
    }
    asked = []

    def fake_api(method, path, body=None, timeout=10):
        asked.append(path)
        if "around=22" in path:
            return 200, [
                {"id": "21"},
                {
                    "id": "22",
                    "attachments": [
                        {"filename": "a.py", "url": "https://cdn/a.py", "content_type": "text/x-python; charset=utf-8"},
                        {"filename": "cat.png", "url": "https://cdn/cat.png", "content_type": "image/png"},
                        {"filename": "bin.dat", "url": "https://cdn/bin.dat"},
                        {"filename": "u16.txt", "url": "https://cdn/u16.txt", "content_type": "text/plain"},
                        {"filename": "gone.txt", "url": "https://cdn/gone.txt"},
                    ],
                },
            ]
        if "around=23" in path:
            return 200, [{"id": "23", "attachments": [{"filename": "big.txt", "url": "https://cdn/big.txt"}]}]
        if "around=24" in path:
            return 200, [{"id": "24", "attachments": []}]
        return 403, None

    def fake_download(url):
        if url not in FILES:
            raise OSError("404")
        data = FILES[url]
        return data[: cf.MAX_BYTES], len(data) > cf.MAX_BYTES

    oncord_api.api = fake_api
    cf.attachment = fake_download

    def answer_to(text, wait=3):
        n = len(notes)
        reply = oncord.plugin_command(NAME, text)
        end = time.time() + wait
        while len(notes) == n and time.time() < end:
            time.sleep(0.02)
        return reply, notes[n] if len(notes) > n else None

    reply, out = answer_to("https://discord.com/channels/5/11/22")
    assert reply == "Reading the attachments…", reply
    assert asked[-1] == "/channels/11/messages?limit=1&around=22"
    assert "**a.py**\n```py\ndef f():\n    return '`\u200b``'\n\n```" in out, out
    assert "**cat.png**: not a text file (image/png)." in out
    assert "**bin.dat**: binary file" in out
    assert "**u16.txt**\n```\nh\u00e9llo\n```" in out, out
    assert "**gone.txt**: couldn't download it (OSError)." in out

    reply, out = answer_to("https://discord.com/channels/@me/11/23")
    assert "(cut: only the start is shown)" in out and out.count("x") <= cf.LIMIT + 10, len(out)

    _, out = answer_to("https://discord.com/channels/@me/11/24")
    assert out == "That message has no attachments."
    _, out = answer_to("https://discord.com/channels/@me/11/99")
    assert out == "Discord said 403."
    assert "Use: `filecontents <message link>`" in oncord.plugin_command(NAME, "nothing here")

    assert cf.as_text(b"plain") == "plain"
    assert cf.as_text(b"\xef\xbb\xbfbom") == "bom"
    assert cf.as_text(b"bad \xff\xfe\xfd text") is None
    assert cf.as_text(FILES["https://cdn/cut.txt"][:-1], cut=True) == "a" * 9
    assert cf.code_block("x", "notes") == "```\nx\n```"

    # the menu entry copies to the clipboard, and shows only for messages with a text file
    got = []
    cf.copy_text = lambda t: got.append(t) or True
    assert menu("message", NAME, "copy", "11", "22") == "Couldn't download gone.txt (OSError)." and not got
    FILES["https://cdn/gone.txt"] = b"back"
    assert menu("message", NAME, "copy", "11", "22") == "Copied the text of a.py, u16.txt, gone.txt."
    assert got == [FILES["https://cdn/a.py"].decode() + "\nh\u00e9llo\nback"], got
    assert "only the start" in menu("message", NAME, "copy", "11", "23") and len(got[-1]) == cf.MAX_BYTES
    assert menu("message", NAME, "copy", "11", "24") == "That message has no text file."
    assert menu("message", NAME, "copy", "11", "99") == "Discord said 403."

    def file(**a):
        return {
            "id": "31",
            "channel_id": "11",
            "content": "",
            "author": {"id": "7"},
            "attachments": [{"url": "https://cdn/x", **a}],
        }

    dispatch("MESSAGE_CREATE", file(content_type="text/plain"))
    dispatch("MESSAGE_CREATE", {**file(content_type="image/png"), "id": "32"})
    assert (
        shows("message", NAME, "copy", "31")
        and not shows("message", NAME, "copy", "32")
        and not shows("message", NAME, "copy", "33")
    )
    print("CopyFileContents ok")


if __name__ == "__main__":
    test_parity_copy_file_contents()
