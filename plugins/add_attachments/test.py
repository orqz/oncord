# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, load_waiting, notes, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_add_attachments():
    N = "AddAttachments"
    a = load_waiting(N)
    assert a.DESCRIPTION
    assert a.ENABLED_BY_DEFAULT is False

    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "cat.png").write_bytes(b"PNG1")
    (tmp / "my dog.jpg").write_bytes(b"JPG22")
    LINK = "https://discord.com/channels/1/9/55"
    msg = {
        "id": "55",
        "channel_id": "9",
        "type": 0,
        "flags": 0,
        "author": {"id": ME},
        "attachments": [{"id": "1", "filename": "old.txt", "url": "https://cdn.discordapp.com/x"}],
    }
    calls, puts = [], []

    def fake_api(method, path, body=None):
        calls.append((method, path, body))
        if method == "GET":
            return 200, [dict(msg), {"id": "54"}]
        if path.endswith("/attachments"):
            return 200, {
                "attachments": [
                    {
                        "id": f["id"],
                        "upload_url": "https://up/" + f["filename"],
                        "upload_filename": "u/" + f["filename"],
                    }
                    for f in body["files"]
                ]
            }
        if method == "PATCH":
            return 200, {"id": "55"}
        return 404, None

    a.uploads.api = fake_api
    a.uploads.put = lambda url, data: puts.append((url, data)) or 200
    a._run = lambda fn: fn()
    turn_on(N)

    assert "Use: addattach" in oncord.plugin_command(N, "")
    assert "Use: addattach" in oncord.plugin_command(N, "https://discord.com/channels/1/9 x.png")
    assert "No file" in oncord.plugin_command(N, LINK + " C:/nope.png")

    out = oncord.plugin_command(N, '{} {} "{}"'.format(LINK, tmp / "cat.png", tmp / "my dog.jpg"))
    assert out == "Uploading the file(s); big ones take a moment…"
    assert calls[1] == (
        "POST",
        "/channels/9/attachments",
        {
            "files": [
                {"filename": "cat.png", "file_size": 4, "id": "0", "is_clip": False},
                {"filename": "my dog.jpg", "file_size": 5, "id": "1", "is_clip": False},
            ]
        },
    )
    assert puts == [("https://up/cat.png", b"PNG1"), ("https://up/my dog.jpg", b"JPG22")]
    method, path, body = calls[-1]
    assert (method, path) == ("PATCH", "/channels/9/messages/55")
    assert body["attachments"] == msg["attachments"] + [
        {"id": "0", "filename": "cat.png", "uploaded_filename": "u/cat.png"},
        {"id": "1", "filename": "my dog.jpg", "uploaded_filename": "u/my dog.jpg"},
    ], body
    assert notes[-1] == "**AddAttachments**: Your message now has 2 more files."

    for change, why in (
        ({"author": {"id": "7"}}, "Someone else"),
        ({"flags": 8192}, "voice message"),
        ({"type": 7}, "kind of message"),
        ({"attachments": [{"id": str(i)} for i in range(10)]}, "as many files as"),
        ({"attachments": [{"id": str(i)} for i in range(9)]}, "only take 1 more"),
    ):
        saved = dict(msg)
        msg.update(change)
        calls.clear()
        oncord.plugin_command(N, '{} {} "{}"'.format(LINK, tmp / "cat.png", tmp / "my dog.jpg"))
        assert why in notes[-1], (change, notes[-1])
        assert all(m == "GET" for m, _, _ in calls)
        msg.clear()
        msg.update(saved)

    msg["type"] = 19
    oncord.plugin_command(N, "{} {}".format(LINK, tmp / "cat.png"))
    assert notes[-1] == "**AddAttachments**: Your message now has cat.png."

    one = "{} {}".format(LINK, tmp / "cat.png")
    late = {"id": "2", "filename": "late.txt"}
    a.uploads.put = lambda url, data: msg.update(attachments=[late]) or 200
    oncord.plugin_command(N, one)
    assert [f["id"] for f in calls[-1][2]["attachments"]] == ["2", "0"], calls[-1]
    a.uploads.put = lambda url, data: msg.update(id="56") or 200
    calls.clear()
    oncord.plugin_command(N, one)
    assert "Couldn't find" in notes[-1] and "PATCH" not in [m for m, _, _ in calls]
    print("AddAttachments ok")


if __name__ == "__main__":
    test_parity_add_attachments()
