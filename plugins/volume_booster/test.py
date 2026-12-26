# SPDX-License-Identifier: GPL-3.0-or-later
"""VolumeBooster: the address table on every OS, and the C that gives the media engine a volume above 200 %."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native  # noqa: E402
from native_c import LOCK, run  # noqa: E402

p = check_native.native_plugins()["volume_booster"]
assert p["name"] == "VolumeBooster" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert len(t["fn"]) == 9 and set(t["start"]) == {"VB_ACTION"}, osname
    assert t["fn"]["VB_ACTION"][1] > 0x40, f"{osname}: checked whole (the tags and vtable offsets)"

src = (ROOT / "plugins" / "volume_booster" / "native.c").read_text(encoding="utf-8")
body = src[src.index("#define VB_ENGINE_MAX") : src.index("static void vb_install")]
people = int(re.search(r"#define VB_PEOPLE (\d+)", src).group(1))
code = (
    r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
"""
    + LOCK
    + body
    + r"""
static float volume, source;              // of the last person set
static float limit(float v, float top) { return v < 0 ? 0 : v > top ? top : v; }
static void set_volume(void *e, const char *id, size_t n, float v) { volume = limit(v, 200) / 100; }
static void set_gain(void *e, const char *id, size_t n, float v) { source = limit(v, 10); }
static void engine_does(void *engine, void *const *vtable, struct vb_action *a) {
    uint64_t tag = a->tag ^ (1ull << 63);
    if (tag == VB_TAG_ADD) volume = source = 1;
    if (tag == VB_TAG_VOLUME) set_volume(engine, a->id, a->id_len, a->value);
    if (tag == VB_TAG_SOURCE_GAIN) set_gain(engine, a->id, a->id_len, a->value);
}
static void act(int engine, const char *id, int tag, float v) {
    static void *vtable[64];
    static int engines[2];
    vtable[VB_SET_SOURCE_GAIN] = (void *)set_gain;
    struct vb_action a = {(uint64_t)tag | 1ull << 63, 0, id, strlen(id), v};
    vb_on_action(&engines[engine], vtable, &a);
}
static int kept(void) {
    int n = 0;
    for (int i = 0; i < VB_PEOPLE; i++) n += vb_people[i].engine != NULL;
    return n;
}
int main(void) {
    vb_action_orig = engine_does;
    char line[128];
    while (fgets(line, sizeof line, stdin)) {
        int engine, tag;
        char id[64];
        float v;
        if (sscanf(line, "%d %63s %d %f", &engine, id, &tag, &v) != 4) return 1;
        act(engine, id, tag, v);
        printf("%.3f %d\n", volume * source, kept());
    }
    return 0;
}
"""
)
ADD, VOLUME, GAIN = 11, 18, 19


def play(*actions):
    """[(gain of the person after the action, people remembered)], or None without a C compiler."""
    out = run(code, stdin="".join(f"{e} {i} {t} {v}\n" for e, i, t, v in actions))
    return None if out is None else [(float(a), int(b)) for a, b in (line.split() for line in out.splitlines())]


got = play(
    (0, "1", ADD, 0),
    (0, "1", VOLUME, 50),
    (0, "1", VOLUME, 200),
    (0, "1", VOLUME, 398.11),
    (0, "1", VOLUME, 794.33),
    (0, "1", VOLUME, 100000),
    (0, "1", GAIN, 0.5),
    (0, "1", VOLUME, 100),
    (0, "1", GAIN, 1),
    (0, "1", VOLUME, 794.33),
    (0, "1", VOLUME, 0),
    (0, "1", VOLUME, "nan"),
)
if got is None:
    print("VolumeBooster: table ok; no C compiler, C half skipped")
    sys.exit(0)
gains = [g for g, _ in got]
want = [1, 0.5, 2, 3.981, 7.943, 7.943, 3.972, 0.5, 1, 7.943, 0]
assert all(abs(a - b) < 0.002 for a, b in zip(gains[:-1], want, strict=True)), gains
assert got[8][1] == 0 and got[10][1] == 0, "nothing is remembered at the usual gains"

got = play(
    (0, "1", VOLUME, 794.33),
    (0, "1", ADD, 0),
    (0, "1", VOLUME, 794.33),
    (1, "1", VOLUME, 398.11),
    (0, "1", GAIN, 1),
)
assert [n for _, n in got] == [1, 0, 1, 2, 2], got
assert abs(got[3][0] - 3.981) < 0.002 and got[4][0] > 3, got

got = play(*((0, str(i), VOLUME, 794.33) for i in range(people + 50)), (0, "9" * 40, VOLUME, 794.33))
assert got[-2][1] == people and abs(got[-2][0] - 7.943) < 0.002
print("VolumeBooster: table, boost, top at 400 % ok")
