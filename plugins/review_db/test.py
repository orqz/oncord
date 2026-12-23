# SPDX-License-Identifier: GPL-3.0-or-later
"""ReviewDB: what is asked for and when, what a stranger's text turns into, the window. Made-up answers, no network."""

import io
import json
import pathlib
import sys
import tempfile
import types
import urllib.error

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, dispatch, menu, set_setting, turn_on  # noqa: E402

N = "ReviewDB"


def review(i, text="nice", uid="70", **more):
    sender = {"discordID": uid, "username": f"p{i}", "profilePhoto": f"https://cdn.discordapp.com/avatars/{uid}/ab.png"}
    return {"id": i, "sender": sender, "comment": text, "type": 0, "timestamp": 1700000000, "score": 0, **more}


WARNING = review(0, "Be kind", "0", type=3, timestamp=0)


def test_parity_review_db():
    rd = P[N]
    assert "gets the ID" in rd.DESCRIPTION
    rd.sections.path = pathlib.Path(tempfile.mkdtemp()) / "native-profile-reviews.txt"
    turn_on(N)
    asked, shown, told, opened = [], [], [], []
    people = {}

    def download(url, limit=None, **_):
        asked.append(url)
        answer = people[url.split("/users/")[1].split("/")[0]]
        if isinstance(answer, int):
            raise urllib.error.HTTPError(url, answer, "", {}, io.BytesIO())
        if isinstance(answer, OSError):
            raise answer
        return json.dumps(answer).encode()

    def show(plugin, title, text="", **more):
        shown.append({"title": title, "text": text, **more})
        return True

    rd.download, rd.notify = download, told.append
    rd.open_link = lambda url: opened.append(url) or True
    real_show, rd.dialogs.show = rd.dialogs.show, show
    try:
        # opening a profile asks for nothing: the button says what a click does
        req = types.SimpleNamespace(oncord_path="/users/50/profile", path="/api/v9/users/50/profile", method="GET")
        assert rd.on_response(req, {"user": {"id": "50"}}) is False
        assert asked == [] and "See Reviews" in rd.sections.path.read_text(encoding="utf-8")

        # a click does, once: then the answer is kept, also for the button
        long = "word " * 100
        people["50"] = {"success": True, "reviewCount": 60, "reviews": [WARNING, review(1), review(2, long)]}
        rd.on_command("open 50 user")
        assert asked == [f"{rd.API}/50/reviews?limit=25&offset=0&flags=0"]
        d = shown[-1]
        assert d["text"] == "60 reviews · page 1 of 3" and [r[1] for r in d["rows"]] == ["p0", "p1", "p2"]
        assert d["rows"][0][2] == "System" and d["rows"][1][2] == "14 Nov 2023" or d["rows"][1][2] == "15 Nov 2023"
        assert len(d["rows"][1]) == 4, "a short one has no button"
        assert len(d["rows"][2][3]) <= rd.SHORT and d["rows"][2][4:] == ["open 50 user 0 2", "Read More"]
        assert [b[0] for b in d["buttons"]] == ["Write a Review", "Next"]
        assert "60 reviews" in rd.sections.path.read_text(encoding="utf-8")
        rd.on_command(d["rows"][2][4])
        assert len(asked) == 1 and shown[-1]["rows"][2][3] == long.strip() and len(shown[-1]["rows"][2]) == 4
        assert shown[-1]["place"] == d["place"], "the list stays where it was"
        rd.on_command(d["buttons"][1][1])
        assert asked[-1].endswith("offset=25&flags=0") and shown[-1]["place"] != d["place"]
        assert [b[0] for b in shown[-1]["buttons"]] == ["Write a Review", "Previous", "Next"]

        # writing is the website's
        rd.on_command("write 50")
        assert opened == ["https://reviewdb.mantikafasi.dev/users/50"]
        for bad in ("write x", "write", "open", "open x user", "open 50 user x", ""):
            rd.on_command(bad)
        assert len(opened) == 1 and len(shown) == 3

        # settings
        dispatch("READY", {"relationships": [{"id": "71", "type": 2}, {"id": "72", "type": 1}]})
        people["51"] = {
            "success": True,
            "reviewCount": 2,
            "reviews": [review(1, uid="71"), review(2, uid="72", score=3)],
        }
        set_setting(N, "showWarning", False)
        set_setting(N, "hideTimestamps", True)
        rd.on_command("open 51 user")
        assert asked[-1].endswith("flags=2") and [r[1:3] for r in shown[-1]["rows"]] == [["p2", "+3"]]
        assert shown[-1]["text"] == "2 reviews · 1 by people you blocked"
        dispatch("RELATIONSHIP_REMOVE", {"id": "71"})
        rd.on_command("open 51 user")
        assert len(shown[-1]["rows"]) == 2
        for key, value in (("showWarning", True), ("hideTimestamps", False)):
            set_setting(N, key, value)

        # answers without a window
        people.update(
            {"52": {"success": True, "hasOptedOut": True, "reviews": []}, "53": 429, "54": 500, "55": OSError()}
        )
        people.update({"56": {"success": False}, "57": []})
        n = len(shown)
        assert "opted out" in menu("user", N, "reviews", "52")
        assert "minute" in menu("user", N, "reviews", "53")
        assert "(500)" in menu("user", N, "reviews", "54")
        assert "Couldn't reach" in menu("user", N, "reviews", "55")
        assert "couldn't answer" in menu("user", N, "reviews", "56") and menu("user", N, "reviews", "57")
        assert len(shown) == n
        people["58"] = {"success": True, "reviewCount": 0, "reviews": [WARNING]}
        assert not menu("server", N, "reviews", "58")
        assert shown[-1]["text"] == "Nobody has written one so far" and shown[-1]["rows"] == []

        # what strangers write
        assert rd.plain("a\tb\nc \u202eexe.gnp <a:hi:123>", 99) == "a b c exe.gnp :hi:"
        assert rd.plain("e" + "\u0301" * 50, 99) == "e\u0301\u0301"
        odd = {
            "id": 9,
            "sender": {"username": None, "profilePhoto": "https://evil.test/avatars/1/a.png"},
            "comment": None,
        }
        face, name, *_ = rd.row({**odd, "timestamp": 10**30}, "")
        assert face.startswith("https://cdn.discordapp.com/embed/") and name == "Someone"
        assert not rd.FACE.match("https://cdn.discordapp.com.evil.test/avatars/1/a.png")
        rd.row({"id": 1, "sender": "x"}, "")

        # the count in profiles, only when switched on
        set_setting(N, "countInProfiles", True)
        n = len(asked)
        rd.count_later("51")
        rd.count_later("51")
        assert len(asked) == n + 1 and "2 reviews" in rd.sections.path.read_text(encoding="utf-8")
        set_setting(N, "countInProfiles", False)

        # where no window can be drawn
        rd.dialogs.show = lambda *a, **k: False
        assert menu("user", N, "reviews", "50").startswith("This person: 60 reviews. The newest: nice")
    finally:
        rd.dialogs.show = real_show
    print("ReviewDB ok")


if __name__ == "__main__":
    test_parity_review_db()
