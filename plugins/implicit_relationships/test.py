# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import ME, dispatch, load_waiting, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_implicit_relationships():
    calls = []

    N = "ImplicitRelationships"
    pl = load_waiting(N)
    assert pl.DESCRIPTION
    turn_on(N)
    aff = {
        "user_affinities": [
            {"other_user_id": "1", "communication_rank": 3},
            {"other_user_id": "2", "communication_rank": 9},
            {"other_user_id": "3", "communication_rank": 5},
        ]
    }
    pl.api = FakeApi(
        {
            ("GET", "/users/@me/affinities/users"): (200, aff),
            ("GET", "/users/@me/relationships"): (200, [{"id": "3", "type": 1, "user": {"id": "3", "username": "fr"}}]),
        },
        calls,
    )
    out = oncord.plugin_command(N, "")
    assert out.split("\n")[0] == "**Implicit — 2**" and out.index("(2)") < out.index("(1)"), out
    dispatch("READY", {"user": {"id": ME}, "relationships": [{"id": "2", "type": 1}]})
    dispatch("MESSAGE_CREATE", {"id": "9", "author": {"id": "3", "username": "zed", "global_name": "Zed"}})
    dispatch("MESSAGE_CREATE", {"id": "9", "author": {"id": "1", "username": "amy"}})
    out = oncord.plugin_command(N, "")
    assert "**Implicit — 2**" in out and "Zed (3)" in out and "amy (1)" in out and "(2)" not in out, out
    dispatch("RELATIONSHIP_ADD", {"id": "1", "type": 4})
    assert "(1)" not in oncord.plugin_command(N, "")
    dispatch("RELATIONSHIP_REMOVE", {"id": "1"})
    set_setting(N, "sortByAffinity", False)
    out = oncord.plugin_command(N, "")
    assert out.index("amy") < out.index("Zed")
    print("ImplicitRelationships ok")


if __name__ == "__main__":
    test_parity_implicit_relationships()
