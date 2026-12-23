# SPDX-License-Identifier: GPL-3.0-or-later
"""AddAttachments with a made-up picker and a made-up Discord: which messages, the question, what is sent, and what
goes wrong. No window, no network."""

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi, message, wait_until  # noqa: E402

from parity_common import ME, P, dispatch, menu, notes, shows, turn_on  # noqa: E402

import oncord  # noqa: E402
import plugin_tools  # noqa: E402

N = "AddAttachments"
aa = P[N]
HERE = pathlib.Path(tempfile.mkdtemp(prefix="oncord-test-"))
CAT, LIST, EMPTY = HERE / "cat.png", HERE / "list.txt", HERE / "empty"
CAT.write_bytes(b"c" * 1200)
LIST.write_bytes(b"l" * 5)
EMPTY.touch()
OLD = {"id": "900", "filename": "old.png", "description": "kept", "url": "https://cdn/old.png"}
SLOTS, EDIT = "/channels/11/attachments", "/channels/11/messages/22"

picked, shown, puts = [], [], []
aa.file_picker.pick = lambda title, many: list(picked) if picked != [None] else None
aa.dialogs.show = lambda *args, **more: shown.append((args, more)) or dialog_works
dialog_works = True


def slots(_method, _path, body):
    return 200, {"attachments": [{"id": int(f["id"]), "upload_url": f"https://up/{f['id']}", "upload_filename": f"x/{f['filename']}"} for f in body["files"]][::-1]}  # fmt: skip


def new_api():
    msg = message("22", "11", "look  at\nthis", ME, attachments=[OLD])
    aa.api = FakeApi({("POST", SLOTS): slots, ("PATCH", EDIT): (200, {})})
    aa.fetch_message = (
        lambda cid, mid: (msg, None) if (cid, mid) == ("11", "22") else (None, "Couldn't find that message.")
    )
    puts.clear()
    shown.clear()
    notes.clear()


aa.upload = lambda url, path, size: puts.append((url, path, size))


def yes():
    aa.on_command(shown[-1][1]["buttons"][0][1])


def test_which_messages():
    turn_on(N)
    pictures = [dict(OLD, id=str(i)) for i in range(10)]
    for mid, wanted, fields in (
        ("22", True, {"attachments": [OLD]}),
        ("23", True, {"type": 19, "message_reference": {"type": 0, "message_id": "1"}}),
        ("24", False, {"author": "7"}),
        ("25", False, {"flags": 1 << 13}),
        ("26", False, {"type": 7}),
        ("27", False, {"attachments": pictures}),
        ("28", False, {"message_reference": {"type": 1}, "message_snapshots": [{}]}),
        ("29", False, {"poll": {"question": {}}}),
    ):
        dispatch("MESSAGE_CREATE", message(mid, "11", **{"author": ME, **fields}))
        for kind in ("message", "button"):
            assert bool(shows(kind, N, "add", mid)) == wanted, (kind, mid)
    assert not shows("message", N, "add", "99"), "one that was never seen"
    dispatch("MESSAGE_UPDATE", message("22", "11", "look  at\nthis", ME, attachments=[OLD]))


def test_added():
    new_api()
    picked[:] = [CAT, LIST]
    assert menu("message", N, "add", "11", "22") is None
    (name, title, text), more = shown[-1]
    assert (name, title, text) == (N, "Add 2 files to this message?", "look at this") and more["once"]
    assert more["fields"] == [("1.2 KB", "cat.png"), ("5 bytes", "list.txt")]
    assert more["buttons"][1] == ("Cancel", ""), "it sends no command"
    assert not aa.api.calls and not puts, "nothing leaves before the yes"
    yes()
    wait_until(lambda: len(aa.api.calls) == 2)
    assert aa.api.calls[0] == ("POST", SLOTS, {"files": [
        {"id": "0", "filename": "cat.png", "file_size": 1200, "is_clip": False},
        {"id": "1", "filename": "list.txt", "file_size": 5, "is_clip": False},
    ]})  # fmt: skip
    assert puts == [("https://up/0", CAT, 1200), ("https://up/1", LIST, 5)], "each file to its own address"
    assert aa.api.calls[1] == ("PATCH", EDIT, {"attachments": [
        OLD,
        {"id": "0", "filename": "cat.png", "uploaded_filename": "x/cat.png"},
        {"id": "1", "filename": "list.txt", "uploaded_filename": "x/list.txt"},
    ]})  # fmt: skip
    yes()  # the same button once more
    assert len(aa.api.calls) == 2 and not notes


def test_not_added():
    new_api()
    for files, says in (
        ([], None),  # cancelled
        ([None], "zenity"),
        ([CAT] * 10, "room for 9 files more"),
        ([EMPTY], "empty is empty"),
        ([HERE], "can't be read"),
        ([HERE / "gone"], "can't be read"),
    ):
        picked[:] = files
        got = menu("message", N, "add", "11", "22")
        assert got == says or says in got, (files, got)
    assert not aa.api.calls and not shown
    add = lambda mid="22", files=((CAT, 1200),): aa.add("11", mid, list(files))  # noqa: E731
    for answer, says in (
        ((400, {"code": 40005, "message": "Request entity too large"}), "too large for your account"),
        ((403, {"message": "Missing Permissions"}), "403: Missing Permissions"),
        ((429, {"oncord": True, "message": "x"}), "Try again in a minute"),
        ((0, None), "said nothing"),
        ((200, {"attachments": []}), "said 200"),
    ):
        new_api()
        aa.api.routes = {("POST", SLOTS): answer}
        got = add()
        assert got.startswith("No files were added") and says in got, got
        assert not puts and len(aa.api.calls) == 1, "no upload and no edit"
    new_api()
    aa.api.routes["PATCH", EDIT] = (403, {"message": "No"})
    assert add() == "No files were added. Discord said 403: No"
    aa.api.routes["PATCH", EDIT] = (0, None)
    assert "Look at your message" in add(), "it may have worked"
    assert "Couldn't find" in add("33") and "room for 9" in add(files=[(CAT, 1200)] * 10)
    real = aa.upload

    def broken(url, path, size):
        raise OSError("no")

    new_api()
    aa.upload = broken
    assert "cat.png couldn't be uploaded" in add() and len(aa.api.calls) == 1, "the message stays as it was"
    aa.upload = real


def test_without_dialog():
    """Where Phoenix can't draw one: the notice, and "Yes" in the menu."""
    global dialog_works
    dialog_works = False
    new_api()
    picked[:] = [CAT]
    got = menu("message", N, "add", "11", "22")
    assert "Add 1 file to this message? cat.png" in got and '"Yes, Add 1 File"' in got and not aa.api.calls
    assert menu("message", N, "add-yes", "11", "22") is None and len(aa.api.calls) == 2
    dialog_works = True


def test_other_names():
    """AnonymiseFileNames renames these files too, while it's on."""
    new_api()
    aa.add("11", "22", [(CAT, 1200)])
    assert aa.api.calls[0][2]["files"][0]["filename"] == "cat.png"
    turn_on("AnonymiseFileNames")
    aa.add("11", "22", [(CAT, 1200)])
    name = aa.api.calls[2][2]["files"][0]["filename"]
    assert name.endswith(".png") and "cat" not in name and aa.api.calls[3][2]["attachments"][1]["filename"] == name


def test_upload():
    asked = []

    class Answer:
        read = lambda self: b""  # noqa: E731
        __enter__ = lambda self: self  # noqa: E731
        __exit__ = lambda *_: None  # noqa: E731

    def urlopen(req, timeout):
        asked.append((req.get_method(), req.full_url, req.data.read(), {k.lower(): v for k, v in req.header_items()}))
        return Answer()

    real, plugin_tools.urllib.request.urlopen = plugin_tools.urllib.request.urlopen, urlopen
    try:
        plugin_tools.upload("https://up/1", LIST, 5)
        for url, size in (("http://up/1", 5), (None, 5), ("https://up/1", 6), ("https://discord.com/api/v9/x", 5)):
            try:
                plugin_tools.upload(url, LIST, size)
            except OSError:
                continue
            raise AssertionError((url, size))
    finally:
        plugin_tools.urllib.request.urlopen = real
    headers = {"content-type": "application/octet-stream", "content-length": "5"}
    assert asked == [("PUT", "https://up/1", b"lllll", headers)], "the bytes and no login"
    assert [aa.size_of(n) for n in (1, 999, 1500, 25_000, 3_000_000, 5e9)] == [
        "1 bytes", "999 bytes", "1.5 KB", "25 KB", "3.0 MB", "5.0 GB"]  # fmt: skip


if __name__ == "__main__":
    assert oncord.restart_needed(N) is False
    test_which_messages()
    test_added()
    test_not_added()
    test_without_dialog()
    test_other_names()
    test_upload()
    print("AddAttachments ok")
