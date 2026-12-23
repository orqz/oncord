# SPDX-License-Identifier: GPL-3.0-or-later
"""MessageLogger's native half: the file it reads, which pieces of a message's text get a mark, and the
colour a mark turns into. Phoenix's own functions are stand-ins."""

import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native  # noqa: E402
from native_c import FILES, NATIVE, function, run  # noqa: E402

table = check_native.native_plugins()["message_logger"]
assert table["name"] == "MessageLogger" and set(table["os"]) == {"linux", "windows", "mac"}
src = (ROOT / "plugins" / "message_logger" / "native.c").read_text(encoding="utf-8")
cr = (NATIVE / "chat_rows.h").read_text(encoding="utf-8")

body = src[
    src.index("#define MLOG_NAME") : src.index(
        "// ---------------------------------------------------------------- the detours"
    )
]
CODE = (
    r"""
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <assert.h>
"""
    + FILES
    + r"""
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
static uint64_t cp_row;   // chat_pane.h's
static int is_on = 1;
static const char *style_setting = "text", *collapse = "0";
static int native_on(const char *name) { return is_on && !strcmp(name, "MessageLogger"); }
static const char *native_setting(const char *p, const char *k, const char *t) {
    (void)p; (void)t;
    return !strcmp(k, "deleteStyle") ? style_setting : !strcmp(k, "collapseDeleted") ? collapse : NULL;
}
"""
    + function(cr, "cr_hsla")
    + "\n"
    + body
    + r"""
static uint32_t got_tag, got_rgb;
static void fake_push(void *b, const char *s, size_t n, const uint8_t *style) {
    (void)b; (void)s; (void)n;
    memcpy(&got_tag, style + 0x20, 4);
    memcpy(&got_rgb, style + 0x24, 4);
}
// Phoenix's: the custom colour if there is one, else the inherited one
static void *fake_color(float *out, const void *t, const void *f, const float *in, const uint8_t *style) {
    (void)t; (void)f;
    if (style[0x20] & 1) { out[0] = out[1] = out[2] = out[3] = 9; return out; }
    memcpy(out, in, 16);
    return out;
}
static struct mlog_back got_back;
static void *fake_back(void *node, const struct mlog_back *b) { got_back = *b; return node; }
static uint8_t message[0x300];
static uint32_t why = 0xff;
static uint32_t fake_kind(void *s, const uint8_t *m, uint32_t g) { (void)s; (void)m; (void)g; return why; }
static uint32_t kind_of(uint64_t id) { memcpy(message + 0x1e8, &id, 8); return mlog_kind(NULL, message, 1); }
static int renamed(uint64_t first, uint64_t count, uint8_t kind, uint64_t asked) {
    struct mlog_label l = {"K", 1, "F", 1};
    if (first) mlog_see(&(struct mlog_group){first, count, kind});
    mlog_relabel(&l, kind, asked);
    assert(l.key_len == strlen(l.key) && l.fallback_len == strlen(l.fallback));
    return l.key_len > 1;
}
static void start(uint64_t id) { memcpy(message + 0x1e8, &id, 8); mlog_enter(message); }
static uint32_t say(const char *s, int subtext, int pill, int role) {
    uint8_t st[0x60] = {0};
    uint32_t p = pill ? 1 : UINT32_MAX, one = 1, blue = 0x0000ff;
    memcpy(st + 0x28, &p, 4);
    st[0x4d] = (uint8_t)subtext;
    if (role) { memcpy(st + 0x20, &one, 4); memcpy(st + 0x24, &blue, 4); }
    mlog_push(NULL, s, strlen(s), st);
    return got_tag ? got_rgb : 0;
}
static int near(float a, float b) { return fabsf(a - b) < 0.002f; }
static void color(uint32_t rgb, float out[4]) {
    uint8_t st[0x60] = {0};
    uint32_t one = 1;
    memcpy(st + 0x20, &one, 4);
    memcpy(st + 0x24, &rgb, 4);
    float white[4] = {0, 0, 1, 0.5f};
    mlog_color(out, NULL, NULL, white, st);
}
static void put(const char *text) {
    static int k;
    FILE *f = fopen(mlog_path, "w");
    for (int i = 0; i < k; i++) fputs("\n", f);   // the size changes, should the time not
    fputs(text, f);
    fclose(f);
    k++;
    if (mlog_file.cur) mlog_file.cur->mtime = (struct timespec){1, k};
}
int main(int argc, char **argv) {
    (void)argc;
    snprintf(mlog_path, sizeof mlog_path, "%s", argv[1]);
    mlog_orig_push = fake_push;
    mlog_orig_color = fake_color;
    start(5); assert(!say("no file", 0, 0, 0)); mlog_leave();
    put("10\t1\td\t0\n11\t1\tdh\t0\n12\t1\t-\t2\n13\t1\td\t1\nbad\n14\t1\n15 x\t1\td\t0\n16\t1\td\t0");
    // deleted: red, links and role colours too, mentions not
    start(10);
    assert(say("hi", 0, 0, 0) == (MLOG_MARK_RED | MLOG_RED));
    assert(say("role", 0, 0, 1) == (MLOG_MARK_RED | MLOG_RED));
    assert(!say("@you", 0, 1, 0));
    mlog_leave();
    assert(!say("outside a message", 0, 0, 0) && mlog_inside()->depth == 0);
    // highlight off, an unknown message, lines that aren't ours, the last line without its end
    start(11); assert(!say("hi", 0, 0, 0)); mlog_leave();
    start(99); assert(!say("hi", 0, 0, 0)); mlog_leave();
    start(14); assert(!say("hi", 0, 0, 0)); mlog_leave();
    start(15); assert(!say("hi", 0, 0, 0)); mlog_leave();
    start(16); assert(say("hi", 0, 0, 0)); mlog_leave();
    start(0); assert(!say("hi", 0, 0, 0)); mlog_leave();
    // two old versions (the first of two lines), then the text and a subtext line of its own
    start(12);
    assert(say("first", 1, 0, 0) >> 24 == 0x5b);
    assert(say("role", 1, 0, 1) == 0x0000ff);
    assert(say("line two (edited)", 1, 0, 0) >> 24 == 0x5b);
    assert(!say("\n", 0, 0, 0));
    assert(say("second (edited)", 1, 0, 0) >> 24 == 0x5b);
    assert(!say("its own subtext", 1, 0, 0) && !say("now", 0, 0, 0));
    mlog_leave();
    // no old versions in the text (your own messages): nothing darker
    start(12); assert(!say("now", 0, 0, 0) && !say("small", 1, 0, 0)); mlog_leave();
    // deleted with an old version; a message inside another keeps both apart
    start(13);
    assert(say("was (edited)", 1, 0, 0) == (MLOG_MARK_OLD_RED | MLOG_RED));
    start(99); assert(!say("hi", 0, 0, 0)); mlog_leave();
    assert(say("now", 0, 0, 0) == (MLOG_MARK_RED | MLOG_RED));
    mlog_leave();
    // the overlay style (red text where rows couldn't be hooked) and the switch
    style_setting = "overlay"; start(10); assert(say("hi", 0, 0, 0)); mlog_leave();
    mlog_rows = 1; start(10); assert(!say("hi", 0, 0, 0)); mlog_leave();
    // rows: red at 15%, no bar unless it mentions you, and only the deleted ones
    mlog_orig_back = fake_back;
    struct mlog_back plain = {NULL, 0, 1, 2}, mention = {&plain, 1, 0x11111111, 0x22222222};
    cp_row = 10;
    assert(mlog_back(message, &plain) == message && got_back.on == 1 && got_back.back == 0xf0474726);
    assert(!(got_back.bar & 0xff) && plain.on == 0);
    mlog_back(NULL, &mention);
    assert(got_back.ptr == &plain && got_back.back == 0xf0474726 && got_back.bar == 0x22222222);
    for (int i = 0; i < 3; i++) {
        cp_row = (uint64_t[]){0, 11, 12}[i];   // not a row, highlight off, only edited
        mlog_back(NULL, &plain);
        assert(!got_back.on && got_back.back == 1);
    }
    cp_row = 10;
    style_setting = "text"; mlog_back(NULL, &plain); assert(!got_back.on);
    style_setting = "overlay"; is_on = 0; mlog_back(NULL, &plain); assert(!got_back.on); is_on = 1;
    // folding: deleted ones count as blocked, whatever else hides a message stays
    mlog_orig_kind = fake_kind;
    collapse = "1"; assert(kind_of(10) == 0xff);   // the hooks aren't all in
    mlog_folds = 1; assert(kind_of(10) == 1 && kind_of(11) == 1 && kind_of(12) == 0xff && kind_of(0) == 0xff);
    message[0x2ab] = 0x18; assert(kind_of(10) == 0xff); message[0x2ab] = 0;
    why = 2; assert(kind_of(10) == 2); why = 0xff;
    // its text: only for the group just seen, once
    assert(renamed(10, 3, 1, 3) && !renamed(0, 3, 1, 3));
    assert(!renamed(12, 3, 1, 3) && !renamed(10, 3, 2, 3) && !renamed(10, 3, 1, 4));
    is_on = 0; assert(kind_of(10) == 0xff && !renamed(10, 3, 1, 3)); is_on = 1;
    collapse = "0"; assert(kind_of(10) == 0xff && !renamed(10, 3, 1, 3));
    collapse = NULL; assert(kind_of(10) == 0xff);
    style_setting = NULL; start(10); assert(say("hi", 0, 0, 0)); mlog_leave();
    is_on = 0; start(10); assert(!say("hi", 0, 0, 0)); mlog_leave(); is_on = 1;
    // deeper than there is room for: nothing written past the end
    for (int i = 0; i < MLOG_DEPTH + 3; i++) start(10);
    assert(!say("hi", 0, 0, 0));
    for (int i = 0; i < MLOG_DEPTH + 3; i++) mlog_leave();
    assert(mlog_inside()->depth == 0);
    // colours: exactly #f04747 with the text's own alpha, 80% brightness, others untouched
    float c[4], red[4], dark[4];
    cr_hsla(0xf04747ff, red);
    cr_hsla(0xc03939ff, dark);
    color(MLOG_MARK_RED | MLOG_RED, c);
    assert(near(c[0], red[0]) && near(c[1], red[1]) && near(c[2], red[2]) && near(c[3], 0.5f));
    color(MLOG_MARK_OLD | 0x9b9ca3, c);
    assert(near(c[2], 0.8f) && near(c[3], 0.5f));
    color(MLOG_MARK_OLD_RED | MLOG_RED, c);
    assert(near(c[0], dark[0]) && near(c[1], dark[1]) && near(c[2], dark[2]));
    color(0xf04747, c);
    assert(c[0] == 9);
    float black[4] = {0, 0, 0, 1};
    mlog_darken(black);
    assert(black[1] == 0 && black[2] == 0);
    // a new file, then none
    put("20\t1\td\t0\n");
    start(20); assert(say("hi", 0, 0, 0)); mlog_leave();
    start(10); assert(!say("hi", 0, 0, 0)); mlog_leave();
    remove(mlog_path);
    start(20); assert(!say("hi", 0, 0, 0)); mlog_leave();
    assert(!mlog_file.cur && !nf_replaced);   // the replaced ones are freed
    puts("ok");
    return 0;
}
"""
)
with tempfile.TemporaryDirectory() as d:
    out = run(CODE, os.path.join(d, "native-message-logger.txt"))
    if out is None:
        print("MessageLogger native: no C compiler, only its table checked")
    else:
        assert out.strip() == "ok", out
        print("MessageLogger native ok")
