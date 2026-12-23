# SPDX-License-Identifier: GPL-3.0-or-later
"""ForceOwnerCrown: the owners learned from traffic, the C that sets a row's owner byte with fake props of
both layouts, and which rows are made again when the owner arrives. The crown on a big server needs a
logged-in live test."""

import json
import os
import pathlib
import sys
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import temp_xdg  # noqa: E402

temp_xdg("CONFIG")
import check_native  # noqa: E402
from native_c import NATIVE, defines, function, run  # noqa: E402

from parity_common import ME, P, answer, dispatch, turn_on  # noqa: E402

import gateway  # noqa: E402

fc = P["ForceOwnerCrown"]
assert fc.NATIVE is True and fc.RESTART_NEEDED is False and fc.DESCRIPTION
turn_on("ForceOwnerCrown")
FILE = pathlib.Path(os.environ["XDG_CONFIG_HOME"]) / "oncord" / "native-owner-crown.txt"


def owners():
    return dict(line.split("\t") for line in FILE.read_text(encoding="utf-8").splitlines() if not line.startswith("@"))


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
fc.threading = SimpleNamespace(  # at once, so the test needn't wait
    Thread=lambda target, args, **_kw: SimpleNamespace(start=lambda: target(*args))
)
now = [1000.0]
fc.clock = lambda: now[0]


def open_server(gid, *others):
    """Open channel <gid>0: Phoenix names both, and Discord sends its member list (and those of others)."""
    asked.clear()
    ask = {"op": 37, "d": {"subscriptions": {gid: {"channels": {gid + "0": [[0, 99]]}}}}}
    gateway.on_client_message(SimpleNamespace(content=json.dumps(ask).encode()))
    for g in (*others, gid):
        dispatch("GUILD_MEMBER_LIST_UPDATE", {"guild_id": g, "id": "everyone", "ops": [], "groups": []})
    return [path for _method, path in asked]


# Phoenix's real READY: partial servers without properties or owner_id; one changed server still has its
# properties
partial = [{"id": g, "data_mode": "partial", "partial_updates": {}} for g in ("30", "31", "32", "33", "34")]
full = {"id": "10", "data_mode": "full", "properties": {"owner_id": "20", "name": "x"}, "roles": [], "channels": []}
dispatch("READY", {"user": {"id": ME}, "guilds": [*partial, full], "merged_members": [[]] * 6})
assert owners() == {"10": "20"}, owners()
dispatch("GUILD_MEMBER_LIST_UPDATE", {"guild_id": "31", "id": "everyone", "ops": [], "groups": []})
now[0] += 1000
assert not asked, "no server is asked for until you open it"

assert open_server("30", "31", "32") == ["/guilds/30"], "only the open one, not those that send lists too"
assert open_server("30") == [] and open_server("10") == [], "known"
assert open_server("31") == ["/guilds/31"] and open_server("32") == ["/guilds/32"]
assert open_server("32") == [], "Discord won't show it: asked once ever"
assert open_server("33") == ["/guilds/33"] and open_server("33") == []  # no answer: not kept, nor asked right away
assert owners() == {"10": "20", "30": ME, "31": "77", "32": "-"}, owners()
now[0] += fc.RETRY + 1
answers["33"] = (200, {"id": "33", "owner_id": "88"})
assert open_server("33") == ["/guilds/33"] and owners()["33"] == "88"

# an owner that came by while the plugin was off
turn_on()
dispatch("GUILD_UPDATE", {"id": "34", "properties": {"owner_id": ME}})
turn_on("ForceOwnerCrown")
assert open_server("34") == [] and owners()["34"] == ME

# the other shapes a server comes in
dispatch("GUILD_CREATE", {"id": "13", "properties": {"owner_id": "23"}})
dispatch("GUILD_UPDATE", {"guild": {"id": "10", "owner_id": "24"}})  # ownership moved
dispatch("GUILD_UPDATE", {"id": "31", "name": "no owner here"})  # keeps the known one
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
    rows = [n for name, (_, n, _) in t["fn"].items() if name.startswith("FC_ROW")]
    assert len(rows) == 4 and all(n > 0x2000 for n in rows), osname
    assert set(t["fn"]) - set(t["start"]) == {"FC_TOUCH"} and len(t["fn"]) == 6, osname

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

# a new owner, or the switch, has the old and the new owner's rows made again, once
addr = (NATIVE.parent.parent / "plugins" / "force_owner_crown" / "native.addr.h").read_text(encoding="utf-8")
LIST = (
    r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#define NATIVE_LINUX 1
#define FC_ROWS 4
static int on = 1;
static uint64_t owner = 0;
static int native_on(const char *name) { (void)name; return on; }
static uint64_t fc_owner_of(uint64_t server) { return server == 10 ? owner : 0; }
static void cr_reload(void *file) { (void)file; }
static void rd_start(void) {}
static void rd_notify(void *app, uint32_t lo, uint32_t hi) { printf("list %u/%u app %d\n", lo, hi, app == (void *)7); }
static void *fc_file;
"""
    + "\n".join(
        (
            defines(src, "FC_USER_BEFORE", "FC_LIST_ROW"),
            defines(addr, "FC_VIEW_REVS", "FC_TOUCH_REVS"),
            "static const uint16_t FC_OWNER_AT[FC_ROWS] = {0x28e, 0x29e, 0x29e, 0x29e};",
            src[src.index("struct fc_rev {") : src.index("// Set the owner byte")],
            *(function(src, f) for f in ("fc_mark", "fc_owner_now", "fc_before", "fc_list_revs", "fc_tick")),
        )
    )
    + r"""
static struct fc_rev numbers[] = {{900, 1}, {20, 2}, {21, 3}, {22, 4}};
static struct { uint8_t before[FC_VIEW_REVS]; struct fc_revs revs; } view = {{0}, {4, numbers, 4}};
static struct fc_revs *revs(const uint32_t *v, void *app) { (void)v; (void)app; return &view.revs; }
static void touch(void *list, const uint64_t *rows, size_t n) {
    printf("again %d row %llu of %zu\n", (uint8_t *)list + FC_TOUCH_REVS == (uint8_t *)&view.revs, (unsigned long long)rows[0], n);
}
static int crowned(int builder, uint64_t user) {
    uint8_t props[0x300] = {0};
    uint64_t head[2] = {1, 10};
    memcpy(props, head, 16);
    memcpy(props + FC_OWNER_AT[builder] - FC_USER_BEFORE, &user, 8);
    fc_before(builder, props);
    return props[FC_OWNER_AT[builder]];
}
static void step(const char *what) {
    const uint32_t id[2] = {61, 5};
    puts(what);
    fc_tick();
    fc_tick();
    fc_list_revs(id, (void *)7);
    fc_list_revs(id, (void *)7);
}
int main(void) {
    fc_orig_revs = revs;
    fc_touch = touch;
    step("start");
    printf("crown %d\n", crowned(3, 21));
    step("same");
    owner = 21;
    step("owner");
    printf("crown %d %d\n", crowned(3, 21), crowned(2, 20));
    owner = 22;
    step("moved");
    on = 0;
    step("off");
    printf("crown %d\n", crowned(3, 22));
    return 0;
}
"""
)
assert run(LIST).splitlines() == [
    "start",
    "crown 0",
    "same",
    "owner",
    "list 61/5 app 1",
    "again 1 row 2 of 1",
    "crown 1 0",
    "moved",
    "list 61/5 app 1",
    "again 1 row 2 of 1",
    "again 1 row 3 of 1",
    "off",
    "list 61/5 app 1",
    "again 1 row 3 of 1",
    "crown 0",
]
print("ForceOwnerCrown native ok")
