# SPDX-License-Identifier: GPL-3.0-or-later
"""MemberCount: the menu entry's answer, and the numbers native.c shows above the member list. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi, wait_for  # noqa: E402

from parity_common import P, menu, turn_on  # noqa: E402

mc = P["MemberCount"]


def test_parity_member_count():
    N = "MemberCount"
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


def lines():
    """The file for native.c: {id: text}"""
    rows = (line.split("\t") for line in mc.FILE.path.read_text(encoding="utf-8").splitlines() if "\t" in line)
    return {int(k): v for k, v in rows}


def opens(gid, *channels):
    mc.on_send(37, {"subscriptions": {gid: {"channels": {c: [[0, 99]] for c in channels}}}})


def update(gid, lid, groups, members, online, sync=True):
    mc.on_dispatch(
        "GUILD_MEMBER_LIST_UPDATE",
        {
            "guild_id": gid,
            "id": lid,
            "member_count": members,
            "online_count": online,
            "groups": [{"id": k, "count": n} for k, n in groups.items()],
            "ops": [{"op": "SYNC" if sync else "UPDATE"}],
        },
    )


def test_above_the_list():
    turn_on(mc.NAME)
    asked = []
    counts = {"id": "77", "approximate_member_count": 50, "approximate_presence_count": 9}
    mc.api = FakeApi({"/guilds/77*": (200, counts)}, asked, record=METHOD_PATH, miss=(403, {}), fresh=True)
    mc.on_dispatch("READY", {"guilds": [{"id": "70", "member_count": 1234}, {"id": "71", "unavailable": True}]})
    assert lines()[70] == "- 1,234 -" and 71 not in lines()

    # The server's numbers, and those of a channel that isn't for everyone
    opens("70", "700")
    update("70", "everyone", {"1": 5, "online": 600, "offline": 900}, 1235, 640)
    opens("70", "700", "701")
    update("70", "abc", {"online": 3, "offline": 1}, 1235, 640)
    assert lines()[70] == "640 1,235 -"
    assert lines()[700 | mc.OWN_LIST] == "605" and lines()[701 | mc.OWN_LIST] == "3"
    update("70", "abc", {"online": 4, "offline": 0}, 1235, 641, sync=False)
    assert lines()[701 | mc.OWN_LIST] == "4" and lines()[700 | mc.OWN_LIST] == "605"

    # A change that is no answer isn't taken for the new channel's list
    opens("70", "702")
    update("70", "everyone", {"online": 606}, 1235, 641, sync=False)
    assert 702 | mc.OWN_LIST not in lines()

    # A thread has its own members
    def member(uid, status):
        return {"user_id": uid, "presence": {"status": status}}

    people = [member("1", "online"), member("2", "offline"), member("3", "dnd")]
    mc.on_dispatch("THREAD_MEMBER_LIST_UPDATE", {"guild_id": "70", "thread_id": "710", "members": people})
    assert lines()[710 | mc.OWN_LIST] == "2"
    mc.on_dispatch("PRESENCE_UPDATE", {"user": {"id": "2"}, "status": "idle"})
    assert lines()[710 | mc.OWN_LIST] == "3"
    mc.on_dispatch(
        "THREAD_MEMBERS_UPDATE", {"id": "710", "added_members": [member("4", "idle")], "removed_member_ids": ["1", "2"]}
    )
    assert lines()[710 | mc.OWN_LIST] == "2"
    mc.on_dispatch("THREAD_MEMBERS_UPDATE", {"id": "711", "added_members": [member("4", "idle")]})
    assert 711 | mc.OWN_LIST not in lines()  # never opened: only a part is known

    # People in voice, as the setting says
    real, mc.oncord_guilds.voice_counts = mc.oncord_guilds.voice_counts, lambda: {"70": 7}
    try:
        mc.on_dispatch("VOICE_STATE_UPDATE", {})
        assert lines()[70] == "641 1,235 7"
    finally:
        mc.oncord_guilds.voice_counts = real

    # Looked up once, and only when there's nothing
    mc.on_command("count 70")
    mc.on_command("count 77")
    mc.on_command("count 77")
    mc.on_command("count x")
    assert wait_for(lambda: lines().get(77) == "9 50 -")
    assert asked == [("GET", "/guilds/77?with_counts=true")]

    # Left; an outage forgets nothing
    mc.on_dispatch("GUILD_DELETE", {"id": "77", "unavailable": True})
    assert 77 in lines()
    mc.on_dispatch("GUILD_DELETE", {"id": "70"})
    assert not {70, 700 | mc.OWN_LIST, 701 | mc.OWN_LIST} & set(lines())
    print("MemberCount above the list ok")


def test_voice_counts():
    g = mc.oncord_guilds
    g.voice.update({"1": ("90", "900"), "2": ("90", "901"), "3": ("91", "902")})
    g.channels["901"] = {"hidden": True}
    assert g.voice_counts()["90"] == 1 and g.voice_counts()["91"] == 1
    for u in "123":
        del g.voice[u]
    del g.channels["901"]
    print("voice counts ok")


if __name__ == "__main__":
    test_parity_member_count()
    test_above_the_list()
    test_voice_counts()
