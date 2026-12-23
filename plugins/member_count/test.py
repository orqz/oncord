# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi  # noqa: E402

from parity_common import P, menu, turn_on  # noqa: E402


def test_parity_member_count():
    N = "MemberCount"
    mc = P[N]
    assert mc.DESCRIPTION
    turn_on(N)
    asked = []
    mc.api = FakeApi(
        {
            "/guilds/5*": (
                200,
                {
                    "id": "5",
                    "name": "No Matter What",
                    "approximate_member_count": 12345,
                    "approximate_presence_count": 678,
                },
            )
        },
        asked,
        record=METHOD_PATH,
        miss=(403, {"message": "Missing Access"}),
        fresh=True,
    )

    assert menu("server", N, "count", "5") == "No Matter What: 678 online, 12,345 members"
    assert asked == [("GET", "/guilds/5?with_counts=true")]
    assert menu("server", N, "count", "6") == "Couldn't read the server (403)."
    print("MemberCount ok")


if __name__ == "__main__":
    test_parity_member_count()
