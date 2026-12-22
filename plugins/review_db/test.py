# SPDX-License-Identifier: GPL-3.0-or-later

import io
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import load_waiting, turn_on

import oncord


def test_parity_review_db():
    rd = load_waiting("ReviewDB")
    turn_on("ReviewDB")
    assert rd.NAME == "ReviewDB" and rd.ENABLED_BY_DEFAULT is False

    class R(io.BytesIO):
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    seen = []

    def fake_open(req, timeout=None):
        seen.append((req.full_url, timeout))
        return R(b'{"reviews": [], "reviewCount": 0}')

    real_open = rd.urllib.request.urlopen
    rd.urllib.request.urlopen = fake_open
    try:
        assert rd.fetch("123456789012345678") == (200, {"reviews": [], "reviewCount": 0})
    finally:
        rd.urllib.request.urlopen = real_open
    assert (
        seen[0][0] == "https://manti.vendicated.dev/api/reviewdb/users/123456789012345678/reviews" and seen[0][1] <= 10
    ), seen

    def review(i, ts, star=0, type_=0, comment=None):
        return {
            "id": i,
            "comment": comment or f"review {i}",
            "star": star,
            "timestamp": ts,
            "type": type_,
            "sender": {
                "id": i,
                "discordID": str(1000 + i),
                "username": f"user{i}",
                "profilePhoto": "",
                "badges": [],
            },
        }

    data = {
        "message": "",
        "updated": False,
        "hasNextPage": False,
        "hasOptedOut": False,
        "reviewCount": 13,
        "reviews": [review(0, 0, type_=3, comment="System notice")] + [review(i, 1700000000 + i) for i in range(1, 13)],
    }
    data["reviews"][1]["star"] = 4
    asked = []

    def fake_fetch(uid):
        asked.append(uid)
        return 200, data

    rd.fetch = fake_fetch

    out = oncord.plugin_command("ReviewDB", "<@!123456789012345678>")
    assert asked[-1] == "123456789012345678", asked
    assert "System notice" not in out and "(13, newest 10)" in out, out
    assert out.index("user12") < out.index("user3") and "user2**" not in out and "user1**" not in out, (
        out
    )
    assert "<t:1700000012:R>" in out and "<@1012>" in out and "review 12" in out
    data["reviews"][1]["timestamp"] = 1800000000
    out = oncord.plugin_command("ReviewDB", "123456789012345678")
    assert "user1** (<@1001>) ★★★★ · <t:1800000000:R>" in out, out
    rd.fetch = lambda uid: (200, {"reviews": [review(0, 0, type_=3)], "reviewCount": 0, "hasOptedOut": False})
    assert "no reviews" in oncord.plugin_command("ReviewDB", "123456789012345678")
    rd.fetch = lambda uid: (200, {"reviews": [], "hasOptedOut": True})
    assert "opted out" in oncord.plugin_command("ReviewDB", "123456789012345678")
    rd.fetch = lambda uid: (429, None)
    assert "slow down" in oncord.plugin_command("ReviewDB", "123456789012345678")
    rd.fetch = lambda uid: (0, None)
    assert "Couldn't reach" in oncord.plugin_command("ReviewDB", "123456789012345678")
    assert "Use:" in oncord.plugin_command("ReviewDB", "bob")
    assert oncord.plugin_command("ReviewDB", "") is None
    print("ReviewDB ok")


if __name__ == "__main__":
    test_parity_review_db()
