# SPDX-License-Identifier: GPL-3.0-or-later
"""WhoReacted's native half: which emoji a pill is for, and that a row is drawn again once when who
reacted, the switch or a setting changed; the file it reads; and which clicks open a profile."""

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import FILES, KEEP, NATIVE, defines, function, run, struct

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
#define WR "WhoReacted"
#define RQ_MAX 4
static struct { uint64_t mid; } rq_list[RQ_MAX];
static int shut, limit = 8;
static int cp_is_shut(uint64_t mid) { return mid == 12 && shut; }
static int native_setting_on(const char *p, const char *k, int def) { (void)p, (void)k, (void)def; return shut; }
static int native_setting_int(const char *p, const char *k, int def, int lo, int hi) {
    (void)p, (void)def, (void)lo, (void)hi;
    return !strcmp(k, "reactionLimit") ? limit : 0;
}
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
    puts("the number");
    known[0].more = (struct rstr){"+1", 2};
    pills_tick();
    known[0].more = (struct rstr){"+2", 2};
    pills_tick();
    pills_tick();
    puts("another person with the same picture");
    known[0].user[1] = 7;
    pills_tick();
    pills_tick();
    puts("can't write there");
    shut = 1;
    pills_tick();
    pills_tick();
    shut = 0;
    pills_tick();
    puts("a setting");
    rq_list[1].mid = 5;
    limit = 9;
    pills_tick();
    printf("asked before: %d\n", (int)rq_list[1].mid);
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
    tick = "\n".join(function(SRC, f) for f in ("pill_allowed", "pills_changed", "pills_tick"))
    out = run(
        HARNESS
        + defines(SRC, "MAX_REACTORS", "PILL_ELEMENT", "PILLS", "VIEWS_AT")
        + "\n"
        + struct
        + pill
        + "\n".join(function(SRC, f) for f in ("pill_emoji", "reactors_sum", "pill_drawn"))
        + CODE.replace("static void emoji(", tick + "\nstatic void emoji(", 1)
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
        "the number",
        "again 1/5 app 1",
        "again 1/5 app 1",
        "another person with the same picture",
        "again 1/5 app 1",
        "can't write there",
        "again 1/5 app 1",  # gone
        "again 1/6 app 1",  # the setting is new, so the pill of 13, where you can write, may be asked for
        "again 1/5 app 1",  # back
        "again 1/6 app 1",
        "a setting",
        "again 1/6 app 1",  # nobody known yet: drawn again so that it's asked for
        "asked before: 0",
        "off",
        "again 1/5 app 1",
    ], out


def test_file():
    """Each line's people with their ids, and the number after them."""
    code = (
        FILES
        + """
#define LOG(...) do {} while (0)
static char reactors_path[600];
"""
        + defines(SRC, "MAX_REACTORS")
        + "\n"
        + SRC[SRC.index("struct reactors {") : SRC.index("static uint64_t rx_hash")]
        + "\n".join(function(SRC, f) for f in ("rx_hash", "load_reactors", "reactors_for"))
        + r"""
int main(int argc, char **argv) {
    snprintf(reactors_path, sizeof reactors_path, "%s", argv[argc - 1]);
    load_reactors();
    for (uint64_t mid = 1; mid <= 6; mid++) {
        const struct reactors *e = reactors_for(mid, "x", 1);
        printf("%d:", (int)mid);
        for (int i = 0; e && i < e->n; i++) printf(" %s=%d", e->url[i].p, (int)e->user[i]);
        printf("%s%s\n", e && e->more.n ? " " : "", e && e->more.n ? e->more.p : "");
    }
    return 0;
}
"""
    )
    five = "\t".join(f"u{i}\tn{i}\t{i}" for i in range(1, 6))
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "reactors.txt"
        path.write_text(
            f"1\tx\tu1\tann\t1\n2\tx\tu1\tann\t1\t+3\n3\tx\t{five}\n4\tx\t{five}\t+99\n"
            "5\tx\tu1\tann\tu2\tbob\n6\tx\tu1\n",  # 5: as it was before the ids
            encoding="utf-8",
            newline="\n",
        )
        out = run(code, path)
    if out is not None:
        all_five = " ".join(f"u{i}={i}" for i in range(1, 6))
        assert out.splitlines() == ["1: u1=1", "2: u1=1 +3", f"3: {all_five}", f"4: {all_five} +99", "5:", "6:"], out


def test_clicks():
    """A left click that starts and ends on the same avatar opens the profile, and Phoenix gets no half of it."""
    pane = (NATIVE / "chat_pane.h").read_text(encoding="utf-8")
    card = (NATIVE / "person_card.h").read_text(encoding="utf-8")
    mouse = (NATIVE / "mouse.h").read_text(encoding="utf-8")
    code = (
        r"""
#include <stdint.h>
#include <string.h>
#define LOG(...) do {} while (0)
#define NATIVE_MAC 0
#define WR "WhoReacted"
#define CP_TAKE 1
"""
        + defines(
            pane,
            "CP_TAG_MOUSE_DOWN",
            "CP_TAG_MOUSE_UP",
            "CP_TAG_MOUSE_MOVE",
            "CP_MOUSE_AT",
            "CP_MOUSE_BUTTON",
            "CP_LEFT",
        )
        + "\n"
        + defines(SRC, "WR_MOVE_AT", "WR_MOVE_END")
        + "\n"
        + mouse[mouse.index("enum ms_kind {") : mouse.index("typedef void (*ms_draw_fn)")]
        + struct(card, "pc_click")
        + r"""
static int on = 1, clickable = 1, ready = 1, cp_not_real;
static int whoreacted_on(void) { return on; }
static int pc_ready(void) { return ready; }
static int native_setting_on(const char *p, const char *k, int d) { (void)p, (void)k, (void)d; return clickable; }
static long long cp_clicked_ours;
static long long oncord_now_ms(void) { return 1; }
static int pc_run(struct pc_click *k, void *app) {
    (void)app;
    printf("opens %d at %.0f ", (int)k->person, k->at[0]);
    return k->opened = 1;
}
static float scrolled;
static void phoenix(void *window, void *event, void *app);
static void *oncord_cp_orig_dispatch = (void *)phoenix;
"""
        + SRC[SRC.index("static uint64_t *faces;") : SRC.index("static int face_of(")]
        + "\n".join(function(SRC, f) for f in ("face_of", "face_heard", "face_at", "face_event"))
        + r"""
// two avatars, 24 wide from 100 and from 120, the second one above
static void phoenix(void *window, void *event, void *app) {
    (void)window, (void)app;
    uint32_t tag;
    float x;
    memcpy(&tag, event, 4);
    if (tag != CP_TAG_MOUSE_MOVE) return;
    memcpy(&x, (uint8_t *)event + WR_MOVE_AT, 4);
    for (int k = 0; k < 2; k++) {
        float left = 100 + 20 * (float)k + scrolled;
        struct ms_event e = {.kind = MS_MOVE, .over = x >= left && x < left + 24};
        face_heard(face_of(501 + (uint64_t)k), &e);
    }
}
static void send(uint32_t tag, float x, uint8_t button) {
    uint8_t e[0x40] = {0};
    memcpy(e, &tag, 4);
    memcpy(e + (tag == CP_TAG_MOUSE_MOVE ? WR_MOVE_AT : CP_MOUSE_AT), &x, 4);
    if (tag != CP_TAG_MOUSE_MOVE) e[CP_MOUSE_BUTTON] = button;
    int took = face_event(NULL, e, NULL);
    if (took) printf("taken ");
    else if (tag != CP_TAG_MOUSE_MOVE) printf("passed ");
}
int main(void) {
    int button, elsewhere;
    float from, to, moved;
    face_of(501), face_of(502);
    while (scanf("%d %d %d %d %f %f %f %d", &on, &clickable, &ready, &button, &from, &to, &moved, &elsewhere) == 8) {
        scrolled = 0;
        send(CP_TAG_MOUSE_MOVE, from, 0);
        scrolled = moved;
        send(CP_TAG_MOUSE_DOWN, from + (float)elsewhere, (uint8_t)button);
        send(CP_TAG_MOUSE_MOVE, to, 0);
        send(CP_TAG_MOUSE_UP, to, (uint8_t)button);
        puts("");
    }
    return 0;
}
"""
    )
    left, right = 2, 3
    cases = {  # on, the setting, ready, button, pressed at, let go at, scrolled in between, no move to there before
        (1, 1, 1, left, 105, 105, 0, 0): "taken opens 501 at 105 taken",
        (1, 1, 1, left, 122, 122, 0, 0): "taken opens 502 at 122 taken",  # both are there, this one is seen
        (1, 1, 1, left, 90, 90, 0, 0): "passed passed",  # the emoji
        (1, 1, 1, left, 150, 150, 0, 0): "passed passed",  # the number
        (1, 1, 1, left, 105, 130, 0, 0): "taken taken",
        (1, 1, 1, left, 105, 300, 0, 0): "taken taken",
        (1, 1, 1, left, 300, 105, 0, 0): "passed passed",
        (1, 1, 1, right, 105, 105, 0, 0): "passed passed",
        (1, 1, 1, left, 105, 105, 50, 0): "passed passed",  # it moved away under the mouse
        (1, 1, 1, left, 155, 155, 50, 0): "taken opens 501 at 155 taken",
        (1, 1, 1, left, 105, 105, 0, 9): "passed passed",
        (0, 1, 1, left, 105, 105, 0, 0): "passed passed",
        (1, 0, 1, left, 105, 105, 0, 0): "passed passed",
        (1, 1, 0, left, 105, 105, 0, 0): "passed passed",
    }
    out = run(code, stdin="".join(" ".join(map(str, c)) + "\n" for c in cases))
    if out is not None:
        assert [line.strip() for line in out.splitlines()] == list(cases.values()), out


def test_shut():
    """Whether you can write where a message is, from its row."""
    pane = (NATIVE / "chat_pane.h").read_text(encoding="utf-8")
    code = (
        "#include <stdint.h>\n#define CP_SHUT 3\nstatic uint64_t cp_shut[CP_SHUT];\n"
        + "\n".join(function(pane, f) for f in ("cp_shut_at", "cp_is_shut", "cp_note_shut"))
        + r"""
int main(void) {
    cp_note_shut(1, 1), cp_note_shut(1, 1), cp_note_shut(2, 1), cp_note_shut(3, 0);
    printf("%d%d%d%d ", cp_is_shut(1), cp_is_shut(2), cp_is_shut(3), cp_is_shut(0));
    cp_note_shut(1, 0), cp_note_shut(4, 1), cp_note_shut(5, 1);   // 5 takes the oldest place
    printf("%d%d%d%d\n", cp_is_shut(1), cp_is_shut(2), cp_is_shut(4), cp_is_shut(5));
    return 0;
}
"""
    )
    out = run(code)
    assert out in (None, "1100 0111\n"), out


if __name__ == "__main__":
    test_pills()
    test_file()
    test_clicks()
    test_shut()
    print("WhoReacted native ok")
