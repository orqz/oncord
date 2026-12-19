import sys, pathlib, re, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch  # noqa: F401

N = "AnonymiseFileNames"
pl = P[N]
turn_on(N)
SLOT = "/api/v9/channels/9/attachments"
MSG = "/api/v9/channels/9/messages"

assert pl.DESCRIPTION == "Anonymise uploaded file names"
defs = pl.SETTINGS.defs
assert defs["anonymiseByDefault"]["default"] is True
assert defs["anonymiseByDefault"]["description"] == "Whether to anonymise file names by default"
assert defs["method"]["type"] == "select" and defs["method"]["default"] == 0
assert defs["method"]["description"] == "Anonymising method"
assert [l for _v, l in defs["method"]["options"]] == ["Random Characters", "Consistent", "Timestamp"]
assert defs["randomisedLength"]["type"] == "number" and defs["randomisedLength"]["default"] == 7
assert defs["randomisedLength"]["description"] == "Random characters length"
assert defs["consistent"]["type"] == "string" and defs["consistent"]["default"] == "image"
assert defs["consistent"]["description"] == "Consistent filename"

ext = pl.extension
assert ext("IMG.JPG") == ".JPG" and ext("a.b.png") == ".png" and ext("x.tar.gz") == ".tar.gz"
assert ext("noext") == "" and ext(".bashrc") == ".bashrc" and ext("back.tar.zst") == ".tar.zst"


def upload(*names):
    _, b1 = send("POST", SLOT, {"files": [{"filename": n, "file_size": 5, "id": str(i)} for i, n in enumerate(names)]})
    _, b2 = send("POST", MSG, {"content": "", "attachments": [{"id": str(i), "filename": n, "uploaded_filename": "x"}
                                                              for i, n in enumerate(names)]})
    s = [f["filename"] for f in b1["files"]]
    m = [a["filename"] for a in b2["attachments"]]
    assert s == m, (s, m)
    return s


n, = upload("IMG_my_house.JPG")
assert re.fullmatch(r"[0-9bdfhjkmnpqrstvwxz]{7}\.JPG", n), n
n, = upload("backup.tar.gz")
assert re.fullmatch(r"[0-9bdfhjkmnpqrstvwxz]{7}\.tar\.gz", n), n
n, = upload("README")
assert re.fullmatch(r"[0-9bdfhjkmnpqrstvwxz]{7}", n), n
n, = upload("SPOILER_secret.png")
assert re.fullmatch(r"SPOILER_[0-9bdfhjkmnpqrstvwxz]{7}\.png", n), n
# the same file uploaded again gets a new name
names = {upload("same.png")[0] for _ in range(5)}
assert len(names) > 1, names

set_setting(N, "randomisedLength", 12)
n, = upload("a.webp")
assert re.fullmatch(r"[0-9bdfhjkmnpqrstvwxz]{12}\.webp", n), n
set_setting(N, "randomisedLength", 0)
n, = upload("a.webp")
assert re.fullmatch(r"[0-9bdfhjkmnpqrstvwxz]\.webp", n), "min 1"

set_setting(N, "method", "Consistent")
assert pl.SETTINGS.store.method == 1
assert upload("cat.PNG", "dog.mp4") == ["image.PNG", "image.mp4"]
set_setting(N, "consistent", "file")
assert upload("x.tar.xz") == ["file.tar.xz"]

set_setting(N, "method", "2")
t0 = int(time.time() * 1000)
n, = upload("clip.MOV")
stamp = int(n.split(".")[0])
assert n.endswith(".MOV") and t0 <= stamp <= int(time.time() * 1000) + 1, n

set_setting(N, "anonymiseByDefault", False)
assert upload("IMG_my_house.JPG") == ["IMG_my_house.JPG"]

turn_on()
assert upload("IMG_my_house.JPG") == ["IMG_my_house.JPG"], "off: unchanged"
print("AnonymiseFileNames parity ok")
