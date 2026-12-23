# SPDX-License-Identifier: GPL-3.0-or-later

import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import temp_xdg  # noqa: E402

temp_xdg("CONFIG")
import check_native  # noqa: E402
from native_c import NATIVE, defines, function, run  # noqa: E402

from parity_common import ME, P, answer, dispatch, turn_on  # noqa: E402

fc = P["ForceOwnerCrown"]
assert fc.NATIVE is True and fc.RESTART_NEEDED is False and fc.DESCRIPTION
turn_on("ForceOwnerCrown")
FILE = pathlib.Path(os.environ["XDG_CONFIG_HOME"]) / "oncord" / "native-owner-crown.txt"


def owners():
    return dict(line.split("\t") for line in FILE.read_text(encoding="utf-8").splitlines() if not line.startswith("@"))


import oncord_guilds  # noqa: E402

asked = []
answers = {
    "30": (200, {"id": "30", "name": "Mine", "owner_id": ME}),
    "31": (200, {"id": "31", "owner_id": "77"}),
    "32": (403, {"message": "Missing Access"}),
    "33": (0, None),
}  # offline: asked again later


def fake_api(method, path):
    asked.append((method, path))
    return answers[path.rsplit("/", 1)[1]]


fc.api = fake_api
fc._run = lambda: None
now = [1000.0]
fc.clock = lambda: now[0]


def gateway(event, data):
    oncord_guilds.on_dispatch(event, data)
    return dispatch(event, data)


def run_until(t):
    out = []
    while True:
        wait = fc.until_next(now[0])
        if wait is None or now[0] + max(wait, 0) > t:
            now[0] = t
            return out
        now[0] += max(wait, 0)
        gid = fc.tick(now[0])
        if gid:
            out.append((now[0], gid))


gateway(
    "READY",
    {
        "user": {"id": ME},
        "guilds": [
            {
                "id": "30",
                "data_mode": "partial",
                "lazy": True,
                "version": 4,
                "partial_updates": {"channels": [], "deleted_channel_ids": [], "roles": [], "deleted_role_ids": []},
                "channel_updates": [{"id": "300", "last_message_id": "9"}],
            },
            {"id": "31", "data_mode": "partial", "partial_updates": {}, "channel_updates": []},
            {"id": "32", "data_mode": "partial", "partial_updates": {}, "channel_updates": []},
            {"id": "33", "data_mode": "partial", "partial_updates": {}, "channel_updates": []},
            {"id": "34", "data_mode": "partial", "partial_updates": {}, "channel_updates": []},
            {
                "id": "10",
                "data_mode": "full",
                "properties": {"owner_id": "20", "name": "x"},
                "roles": [],
                "channels": [],
            },
        ],
        "merged_members": [[], [], [], [], [], []],
    },
)
assert owners() == {"10": "20"}, owners()
assert sorted(g for g in fc.oncord_guilds.guild_ids() if g not in fc.FILE.lines) == ["30", "31", "32", "33", "34"]
assert sorted(fc.Q["due"]) == ["30", "31", "32", "33", "34"], fc.Q
assert run_until(1005.9) == [] and asked == [], "nothing in the first WAIT seconds"
gateway("GUILD_MEMBER_LIST_UPDATE", {"guild_id": "34", "id": "everyone", "ops": [], "groups": []})
answers["34"] = (200, {"id": "34", "owner_id": ME})
got = run_until(1030.0)
times = [t for t, _ in got]
assert got[0][1] == "34", got
assert all(b - a >= fc.GAP for a, b in zip(times, times[1:], strict=False)), "paced: one ask every GAP seconds"
assert [g for _, g in got] == ["34", "30", "31", "32", "33"], got
assert owners() == {"10": "20", "34": ME, "30": ME, "31": "77", "32": "-"}, owners()
assert fc.Q["due"] == {"33": got[-1][0] + fc.RETRY}, "a failure is tried again a minute later"
answers["33"] = (200, {"id": "33", "owner_id": "88"})
assert run_until(got[-1][0] + fc.RETRY + 1) == [(got[-1][0] + fc.RETRY, "33")]
assert owners()["33"] == "88"
asked.clear()
gateway(
    "READY",
    {"user": {"id": ME}, "guilds": [{"id": g, "data_mode": "partial"} for g in ("10", "30", "31", "32", "33", "34")]},
)
assert run_until(now[0] + 100) == [] and asked == [], "each server asked once ever"
gateway("GUILD_MEMBER_LIST_UPDATE", {"guild_id": "31"})
assert fc.Q["due"] == {}

# the other shapes a server comes in
gateway("GUILD_CREATE", {"id": "13", "properties": {"owner_id": "23"}})
gateway("GUILD_UPDATE", {"guild": {"id": "10", "owner_id": "24"}})  # ownership moved
gateway("GUILD_UPDATE", {"id": "31", "name": "no owner here"})  # keeps the known one
answer("/api/v9/guilds/14", {"id": "14", "owner_id": "25"})
answer("/api/v9/users/@me/guilds?with_counts=true", [{"id": "15", "owner": True}, {"id": "16", "owner": False}])
answer("/api/v9/guilds/17/members", [{"user": {"id": "1"}}])  # not a server object
assert owners() == {
    "10": "24",
    "30": ME,
    "31": "77",
    "32": "-",
    "33": "88",
    "34": ME,
    "13": "23",
    "14": "25",
    "15": ME,
}, owners()
assert fc.owner_of({"id": "0", "owner_id": "5"}) is None and fc.owner_of("x") is None

# a new run reads what the last one learnt (and doesn't ask for those again)
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "fc_again", NATIVE.parent.parent / "plugins" / "force_owner_crown" / "plugin.py"
)
again = importlib.util.module_from_spec(spec)
spec.loader.exec_module(again)
assert dict(again.FILE.lines) == owners()

# the table: four row builders on every OS, checked whole
p = check_native.native_plugins()["force_owner_crown"]
assert set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert len(t["fn"]) == 4 and len(t["start"]) == 4 and all(n > 0x2000 for _, n, _ in t["fn"].values()), osname

src = (NATIVE.parent.parent / "plugins" / "force_owner_crown" / "native.c").read_text(encoding="utf-8")
HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
%(defs)s
%(mark)s
static uint64_t known(uint64_t server) { return server == 10 ? 20 : 0; }
int main(int argc, char **argv) {
    unsigned at; unsigned long long tag, server, user; int before;
    sscanf(argv[1], "%%x", &at); sscanf(argv[2], "%%llu", &tag); sscanf(argv[3], "%%llu", &server);
    sscanf(argv[4], "%%llu", &user); sscanf(argv[5], "%%d", &before);
    uint8_t props[0x300] = {0};
    uint64_t t = tag, s = server, u = user;
    memcpy(props, &t, 8); memcpy(props + 8, &s, 8); memcpy(props + at - FC_USER_BEFORE, &u, 8);
    props[at] = (uint8_t)before;
    fc_mark(props, at, known);
    int others = 0;
    for (unsigned i = 0; i < sizeof props; i++) if (i != at && i >= 16 && (i < at - FC_USER_BEFORE || i >= at - FC_USER_BEFORE + 8)) others |= props[i];
    printf("%%d %%d\n", props[at], others);
    return 0;
}
"""
code = HARNESS % {"defs": defines(src, "FC_USER_BEFORE"), "mark": function(src, "fc_mark")}
if run(code, "28e", 1, 10, 20, 0) is None:
    print("ForceOwnerCrown: Python half and table ok; no C compiler, C half skipped")
    sys.exit(0)
for at in ("28e", "29e"):
    assert run(code, at, 1, 10, 20, 0).split() == ["1", "0"]  # the owner: crowned, nothing else touched
    assert run(code, at, 1, 10, 21, 0).split() == ["0", "0"]  # someone else
    assert run(code, at, 1, 11, 20, 0).split() == ["0", "0"]  # a server whose owner isn't known
    assert run(code, at, 0, 10, 20, 0).split() == ["0", "0"]  # a group DM: left as Phoenix has it
    assert run(code, at, 1, 10, 21, 1).split() == ["1", "0"]  # Phoenix's own crown stays
print("ForceOwnerCrown native ok")
