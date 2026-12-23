# SPDX-License-Identifier: GPL-3.0-or-later
"""NoNameplates: only the nameplate goes, and never your own. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, answer, dispatch, turn_on  # noqa: E402


def user(uid, **worn):
    return {"id": uid, "username": "bob", "collectibles": worn or None}


def test_no_nameplates():
    turn_on("NoNameplates")
    plate, effect = {"sku_id": "1"}, [{"sku_id": "2", "type": 3}]
    p = {"user": user("9", nameplate=plate), "user_profile": {"collectibles": effect}}
    p = answer("/api/v9/users/9/profile", p)
    assert p["user"]["collectibles"] is None
    assert p["user_profile"]["collectibles"] == effect, "the profile effect stays"
    got = dispatch("USER_UPDATE", user("9", nameplate=plate, other=plate))
    assert got["collectibles"] == {"other": plate}
    assert dispatch("USER_UPDATE", user(ME, nameplate=plate)) == user(ME, nameplate=plate)


if __name__ == "__main__":
    test_no_nameplates()
    print("NoNameplates ok")
