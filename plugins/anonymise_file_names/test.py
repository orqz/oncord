# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, notes, send, sent, set_setting, turn_on  # noqa: F401


def test_parity_anonymise_file_names():
    N = "AnonymiseFileNames"
    pl = P[N]
    turn_on(N)
    SLOT = "/api/v9/channels/9/attachments"
    MSG = "/api/v9/channels/9/messages"

    assert pl.DESCRIPTION
    defs = pl.SETTINGS.defs
    assert defs["anonymiseByDefault"]["default"] is True
    assert defs["anonymiseByDefault"]["description"] == "Renames every upload unless you say otherwise"
    assert defs["method"]["type"] == "select" and defs["method"]["default"] == 0
    assert defs["method"]["description"] == "How the new name is made"
    assert [line for _v, line in defs["method"]["options"]] == ["Random Characters", "Consistent", "Timestamp"]
    assert defs["randomisedLength"]["type"] == "number" and defs["randomisedLength"]["default"] == 7
    assert defs["randomisedLength"]["description"] == "How many random characters the new name has"
    assert defs["consistent"]["type"] == "string" and defs["consistent"]["default"] == "image"
    assert defs["consistent"]["description"] == "The name every file gets with the Consistent method"

    def upload(*names):
        _, b1 = send(
            "POST", SLOT, {"files": [{"filename": n, "file_size": 5, "id": str(i)} for i, n in enumerate(names)]}
        )
        _, b2 = send(
            "POST",
            MSG,
            {
                "content": "",
                "attachments": [{"id": str(i), "filename": n, "uploaded_filename": "x"} for i, n in enumerate(names)],
            },
        )
        s = [f["filename"] for f in b1["files"]]
        m = [a["filename"] for a in b2["attachments"]]
        assert s == m, (s, m)
        return s

    # Random Characters: 7 characters, extension case kept
    (n,) = upload("IMG_my_house.JPG")
    assert re.fullmatch(r"[0-9a-z]{7}\.JPG", n), n
    (n,) = upload("backup.tar.gz")
    assert re.fullmatch(r"[0-9a-z]{7}\.tar\.gz", n), n
    (n,) = upload("README")
    assert re.fullmatch(r"[0-9a-z]{7}", n), n
    # only a file type is kept: not a dotfile's name, nor a name with a dot in it
    for name, ext in {
        ".bashrc": "",
        "Letter to Dr. Smith": "",
        "a.b.png": ".png",
        "back.tar.zst": ".tar.zst",
        "ends.": "",
    }.items():
        (n,) = upload(name)
        assert re.fullmatch(r"[0-9a-z]{7}" + re.escape(ext), n), (name, n)
    # a spoiler stays a spoiler
    (n,) = upload("SPOILER_secret.png")
    assert re.fullmatch(r"SPOILER_[0-9a-z]{7}\.png", n), n
    # the same file uploaded again gets a new name
    names = {upload("same.png")[0] for _ in range(5)}
    assert len(names) > 1, names

    set_setting(N, "randomisedLength", 12)
    (n,) = upload("photo.webp")
    assert re.fullmatch(r"[0-9a-z]{12}\.webp", n), n
    set_setting(N, "randomisedLength", 0)
    (n,) = upload("photo.webp")
    assert re.fullmatch(r"[0-9a-z]\.webp", n), "min 1"
    set_setting(N, "randomisedLength", 100000)
    (n,) = upload("photo.webp")
    assert re.fullmatch(r"[0-9a-z]{64}\.webp", n), "max 64"

    set_setting(N, "method", "Consistent")
    assert pl.SETTINGS.store.method == 1
    assert upload("cat.PNG", "dog.mp4") == ["image.PNG", "image.mp4"]
    set_setting(N, "consistent", "file")
    assert upload("x.tar.xz") == ["file.tar.xz"]

    set_setting(N, "method", "2")
    t0 = int(time.time() * 1000)
    (n,) = upload("clip.MOV")
    stamp = int(n.split(".")[0])
    assert n.endswith(".MOV") and t0 <= stamp <= int(time.time() * 1000) + 1, n

    set_setting(N, "anonymiseByDefault", False)
    assert upload("IMG_my_house.JPG") == ["IMG_my_house.JPG"]

    turn_on()
    assert upload("IMG_my_house.JPG") == ["IMG_my_house.JPG"], "off: unchanged"
    print("AnonymiseFileNames parity ok")


if __name__ == "__main__":
    test_parity_anonymise_file_names()
