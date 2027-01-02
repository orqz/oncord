# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, dispatch, send, turn_on


def test_experiments():
    turn_on()
    assert dispatch("READY", {"user": {"id": ME, "flags": 0}})["user"]["flags"] == 0

    turn_on("Experiments")
    ready = dispatch("READY", {"user": {"id": ME, "flags": 64, "public_flags": 64}, "users": [{"id": "7", "flags": 0}]})
    assert ready["user"]["flags"] == 65 and ready["user"]["public_flags"] == 64 and ready["users"][0]["flags"] == 0

    assert dispatch("USER_UPDATE", {"id": ME, "flags": 64})["flags"] == 65, "also after you changed your profile"
    assert dispatch("USER_UPDATE", {"id": "7", "flags": 0})["flags"] == 0, "only you"
    assert "flags" not in dispatch("USER_UPDATE", {"id": ME})

    turn_on()
    assert "flags" not in send("PATCH", "/api/v9/users/@me", {"flags": 65, "bio": "x"})[1]


if __name__ == "__main__":
    test_experiments()
    print("experiments ok")
