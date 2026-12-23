# SPDX-License-Identifier: GPL-3.0-or-later
"""WhoReacted's native half: which emoji a pill is for, and that a row is drawn again once when who
reacted, or the switch, changed."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import KEEP, defines, function, run

SRC = pathlib.Path(__file__).with_name("native.c").read_text(encoding="utf-8")
HARNESS = (
    KEEP
    + r"""
static size_t smol_get(const uint8_t *s, const char **p) {
    *p = *(const char *const *)(s + 8);
    return *(const size_t *)(s + 16);
}
static int mem_read(void *out, const void *p, size_t n) { memcpy(out, p, n); return 1; }
static int on = 1;
static int whoreacted_on(void) { return on; }
static void rd_notify(void *app, uint32_t lo, uint32_t hi) { printf("again %u/%u app %d\n", lo, hi, app == (void *)7); }
"""
)
CODE = r"""
static struct reactors known[2];
static void load_reactors(void) {}
static const struct reactors *reactors_for(uint64_t mid, const char *key, size_t n) {
    for (int i = 0; i < 2; i++)
        if (known[i].mid == mid && known[i].key.n == n && !memcmp(known[i].key.p, key, n)) return &known[i];
    return NULL;
}
static void emoji(uint64_t mid, const char *id) {
    uint8_t self[PILL_ELEMENT + 24] = {0};
    size_t n = strlen(id);
    memcpy(self + PILL_ELEMENT + 8, &id, 8);
    memcpy(self + PILL_ELEMENT + 16, &n, 8);
    const char *key = "";
    size_t kn = pill_emoji(self, mid, &key);
    printf("emoji '%.*s'\n", (int)kn, key);
}
int main(void) {
    emoji(12, "reaction-12-555000000000000001-n");
    emoji(12, "reaction-12-\xf0\x9f\x91\x8d-n");
    emoji(12, "reaction-13-5-n");
    emoji(12, "reaction-12-");
    emoji(12, "reaction-12--n");
    static uint8_t window[VIEWS_AT + 24];
    uint64_t views[2] = {1ull << 32 | 9, 5ull << 32 | 1}, vec[3] = {4, (uintptr_t)views, 2};
    memcpy(window + VIEWS_AT, vec, sizeof vec);
    pill_drawn(window, (void *)7, 12, "a", 1, 0);
    views[1] = 6ull << 32 | 1;
    pill_drawn(window, (void *)7, 13, "a", 1, 0);
    pills_tick();
    puts("known");
    known[0] = (struct reactors){.mid = 12, .key = {"a", 1}, .url = {{"u1", 2}}, .n = 1};
    pills_tick();
    pills_tick();
    puts("one more");
    known[0].url[1] = (struct rstr){"u2", 2}, known[0].n = 2;
    pills_tick();
    puts("drawn");
    views[1] = 5ull << 32 | 1;
    pill_drawn(window, (void *)7, 12, "a", 1, reactors_sum(&known[0]));
    pills_tick();
    puts("off");
    on = 0;
    pills_tick();
    pills_tick();
    return 0;
}
"""


def test_pills():
    struct = SRC[SRC.index("struct reactors {") : SRC.index("static struct reactors *rx_table;")]
    pill = SRC[SRC.index("struct pill {") : SRC.index("static uint64_t reactors_sum")]
    out = run(
        HARNESS
        + defines(SRC, "MAX_REACTORS", "PILL_ELEMENT", "PILLS", "VIEWS_AT")
        + "\n"
        + struct
        + pill
        + "\n".join(function(SRC, f) for f in ("pill_emoji", "reactors_sum", "pill_drawn"))
        + CODE.replace("static void emoji(", function(SRC, "pills_tick") + "\nstatic void emoji(", 1)
    )
    if out is None:
        print("no C compiler, skipped")
        return
    assert out.splitlines() == [
        "emoji '555000000000000001'",
        "emoji '\U0001f44d'",
        "emoji ''",
        "emoji ''",
        "emoji ''",
        "known",
        "again 1/5 app 1",  # only the row whose reactors changed, once
        "one more",
        "again 1/5 app 1",
        "drawn",
        "off",
        "again 1/5 app 1",
    ], out


if __name__ == "__main__":
    test_pills()
    print("WhoReacted native ok")
