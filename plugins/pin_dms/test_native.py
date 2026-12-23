# SPDX-License-Identifier: GPL-3.0-or-later
"""PinDMs' native half: the file it reads, the order it makes, which rows get a title, and what goes into
such a row. Phoenix's own functions and lists are stand-ins."""

import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native  # noqa: E402
from native_c import FILES, NATIVE, THEME, function, run  # noqa: E402

table = check_native.native_plugins()["pin_dms"]
assert table["name"] == "PinDMs" and set(table["os"]) == {"linux", "windows", "mac"}
src = (ROOT / "plugins" / "pin_dms" / "native.c").read_text(encoding="utf-8")
cr = (NATIVE / "chat_rows.h").read_text(encoding="utf-8")
body = src[src.index("#define PD_NAME") : src.index("#if NATIVE_WINDOWS\n// The ids come back")]
tick = function(src, "pd_tick")

CODE = (
    r"""
#include <stdint.h>
#include <string.h>
#include <assert.h>
"""
    + FILES
    + THEME
    + (NATIVE / "text_colour.h").read_text(encoding="utf-8")
    + r"""
#define LOG(...) ((void)0)
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
enum { PD_ORDER, PD_SYNC, PD_ROWS, PD_ITEMS, PD_ITEM, PD_ROW, PD_DIV_NEW, PD_DIV_INTO_ANY, PD_CHILDREN_PUSH,
       PD_TEXT_NEW, PD_TEXT_INTO_ANY, PD_THEME, PD_COUNT };
struct str { const char *p; size_t n; };
struct native_fn { uint64_t addr; };
struct native_build { struct native_fn fn[PD_COUNT]; };
static struct { uintptr_t div_location, token_names; uint32_t ntokens; uint64_t tokens_fnv; } page_build, *B = &page_build;
static uintptr_t base;
static void *fns[PD_COUNT];
#define NATIVE_AT(b, i) fns[i]
static int is_on = 1, redraws;
static void *shown;                // whose Context slot 3 has: the view a redraw is for
static int native_on(const char *name) { return is_on && !strcmp(name, "PinDMs"); }
static void rd_view(int slot, void **cx) { if (slot == 3) shown = cx; }
static void rd_start(void) {}
static void rd_redraw(int slot) { redraws += slot == 3; }
"""
    + "\n".join(function(cr, n) for n in ("cr_slot", "cr_rgb"))
    + "\n"
    + body
    + tick
    + r"""
// Phoenix's elements: a Div has its style behind two pointers, and gets children
struct child { int kind; uint8_t any[32]; };   // 1 text, 2 div, 3 a row of Phoenix's
static struct made { uint8_t style[0x400], inter[0x500]; const uint8_t *style_at; int n; struct child child[4]; } divs[64];
static int ndivs, no_style;
static char last_text[64];
static uint32_t last_style;
static uint32_t last_color;
static struct made *made_of(const uint8_t *div) { return *(struct made *const *)div; }
static void *fake_div(void *out, const void *loc) {
    (void)loc;
    struct made *m = &divs[ndivs++ % 64];
    memset(m, 0, sizeof *m);
    m->style_at = no_style ? NULL : m->style;
    memcpy(m->inter + 0x448, &m->style_at, 8);
    void *inter = m->inter;
    memset(out, 0, 0x100);
    memcpy(out, &m, 8);
    memcpy((char *)out + 8, &inter, 8);
    return out;
}
static void fake_push(void *children, void *any) {
    struct made *m = made_of((uint8_t *)children - 0x40);
    struct child *c = &m->child[m->n++];
    memcpy(&c->kind, any, 4);
    memcpy(c->any, any, 32);
}
static void *fake_div_any(void *out, void *div) {
    memset(out, 0, 32);
    *(int *)out = 2;
    memcpy((char *)out + 8, div, 8);
    return out;
}
static void *fake_text(void *out, uint32_t style, void *text, const void *loc) {
    (void)loc;
    const uint64_t *t = text;
    assert((t[0] & 0xff) == 24 && t[2] < sizeof last_text);
    memcpy(last_text, (const char *)(uintptr_t)t[1], t[2]);
    last_text[t[2]] = 0;
    last_style = style;
    return out;
}
static void *fake_text_any(void *out, void *text) {
    assert(*(uint32_t *)((char *)text + 0x2d8) == 10);   // a colour of our own, not one of the theme's
    memcpy(&last_color, (char *)text + 0x2dc, 4);
    memset(out, 0, 32);
    *(int *)out = 1;
    return out;
}

static uint64_t phoenix[64];      // Phoenix's order
static size_t nphoenix;
static struct pd_ids ask(void) { return pd_order((struct pd_ids){phoenix, nphoenix}); }
static void is(const char *want) {   // the order, one letter per DM
    struct pd_ids o = ask();
    assert(o.n == strlen(want));
    for (size_t i = 0; i < o.n; i++) assert(o.p[i] == (uint64_t)(unsigned char)want[i]);
}
static void list(const char *s) {
    nphoenix = strlen(s);
    for (size_t i = 0; i < nphoenix; i++) phoenix[i] = (unsigned char)s[i];
}
static int sync_changed;
static void fake_sync(void *ws, void *v, uint64_t *section, uint8_t active, uint8_t changed, void *nav, void **cx) {
    (void)ws; (void)v; (void)section; (void)active; (void)nav; (void)cx;
    sync_changed = changed;
}
static void *drawn;
static void *fake_region(void *out, const uint8_t *view, void *window, void **cx) {
    assert(out && view && window && cx);
    drawn = cx;
    return out;
}
static int synced(int active, uint64_t section, int changed) {
    uint64_t s[2] = {section, 0};
    void *cx[2] = {0};
    pd_sync(NULL, NULL, s, (uint8_t)active, (uint8_t)changed, NULL, cx);
    return sync_changed;
}
static void put(const char *text) {
    static int k;
    FILE *f = fopen(pd_path, "w");
    for (int i = 0; i < k; i++) fputs("\n", f);   // the size changes, should the time not
    fputs(text, f);
    fclose(f);
    pd_mtime = (struct timespec){1, k++};
}

static uint64_t top_count;
static uint8_t is_empty;
static int spare;            // rows more than there should be
static void *fake_items(void *out, void *from) {
    (void)from;
    struct pd_items *v = out;
    ask();
    v->n = top_count + nphoenix + 1 + spare;
    v->cap = v->n;
    v->p = calloc(v->n, sizeof *v->p);
    for (size_t i = 0; i < v->n; i++) v->p[i] = (struct pd_item){i, 0, 176, 7};
    return out;
}
static uint32_t heights[80];
static void build_items(uint64_t start) {
    struct pd_items v;
    void *from[7] = {NULL, NULL, (void *)(uintptr_t)start, &is_empty, &top_count, NULL, NULL};
    assert(pd_items(&v, from) == &v);
    for (size_t i = 0; i < v.n; i++) {
        heights[i] = v.p[i].height;
        assert(v.p[i].key == i && !v.p[i].zero && v.p[i].flags == 7);
    }
    free(v.p);
}
// A row as Phoenix builds it: DM rows ask for the order. The title over it, or "".
static const char *row(size_t index, struct pd_slots slots) {
    uint8_t out[32] __attribute__((aligned(16))) = {3};
    memset(out + 8, 0x5a, 24);
    uint8_t before[32];
    memcpy(before, out, 32);
    if (index >= slots.n + slots.more + 1) ask();
    void *cx[2] = {0};
    last_text[0] = 0;
    pd_row_after(out, index, &slots, cx);
    assert(!pd_last);
    if (!last_text[0]) {
        assert(!memcmp(out, before, 32));
        return "";
    }
    struct made *m = *(struct made **)(out + 8);   // our column: the title's line, then Phoenix's row
    assert(*(int *)out == 2 && m->n == 2 && m->child[0].kind == 2 && !memcmp(m->child[1].any, before, 32));
    assert(m->style[0x277] == 1 && m->style[0x278] == 1 && *(float *)(m->style + 0x1ec) == 1.0f);
    struct made *line = *(struct made **)(m->child[0].any + 8);
    assert(line->n == 1 && line->child[0].kind == 1 && *(float *)(line->style + 0x19c) == 14.0f);
    return last_text;
}
#define ROW(i, want) assert(!strcmp(row(i, slots), want))

static uint64_t theme[26];
static uint8_t *fake_theme(void *app) { return app; }
static const struct native_build with_theme = {.fn[PD_THEME] = {1}};

int main(int argc, char **argv) {
    (void)argc;
    snprintf(pd_path, sizeof pd_path, "%s", argv[1]);
    static const struct native_build build;
    pd_b = &build;
    fns[PD_DIV_NEW] = fake_div;
    fns[PD_DIV_INTO_ANY] = fake_div_any;
    fns[PD_CHILDREN_PUSH] = fake_push;
    fns[PD_TEXT_NEW] = fake_text;
    fns[PD_TEXT_INTO_ANY] = fake_text_any;
    pd_orig_sync = fake_sync;
    pd_orig_items = fake_items;
    pd_orig_region = fake_region;
    struct pd_slots slots = {4, 8, 2, 1};   // Friends and two more, then the heading: DMs from row 4
    top_count = 4;

    // no file: Phoenix's own list, the very same slice
    list("abcdef");
    assert(ask().p == phoenix && !pd_last);
    assert(synced(1, 0, 1) == 1 && synced(1, 0, 0) == 0);
    ROW(4, "");

    // a title's colour: the theme's, whichever way the theme refers to its colours; else the fixed one
    static uint32_t data[64];
    static const int in[] = {0, 0x70 / 4, 0x10 / 4};
    void *app[1] = {theme};
    fns[PD_THEME] = fake_theme;
    pd_token = 5;
    assert(pd_muted(app) == 0xa0a0aaff);   // this build has no THEME
    pd_b = &with_theme;
    for (uint64_t tag = 0; tag < 4; tag++) {
        memset(data, 0, sizeof data);
        if (tag < 3) data[in[tag] + 5] = 0x112233ff;
        theme[2] = tag;
        theme[3] = (uintptr_t)data;
        assert(pd_muted(app) == (tag < 3 ? 0x112233ff : 0xa0a0aaff));
    }
    pd_b = &build;
    pd_token = -1;

    // two groups; a DM that isn't in the list; bad lines
    put("#0\t-\tImportant\n#1\t00ff00\tCalm\n#2\t-\tEmpty\n100\t0\t0\n98\t1\t0\n102\t0\t0\n120\t1\t0\n"
        "bad\n97\t9\t0\n97\t3\t0\nx97\t0\t0\n0\t0\t0\n#77\t-\tToo many\n97\t0\t0");
    assert(ask().p == phoenix);   // not before the list is built again
    assert(synced(0, 0, 0) == 0); // another part of Discord is showing
    assert(synced(1, 1, 0) == 0);
    assert(synced(1, 0, 0) == 1 && synced(1, 0, 0) == 0);
    is("dfbace");
    assert(!memcmp(phoenix, (uint64_t[]){97, 98, 99, 100, 101, 102}, 48));
    assert(ask().p == ask().p);   // the same copy while nothing changes
    ROW(0, "");
    ROW(3, "");
    ROW(4, "Important");
    assert(last_style == 15 && last_color == 0xa0a0aaff);
    ROW(5, "");
    ROW(6, "Calm");
    assert(last_color == 0x00ff00ff);
    ROW(7, "Other");
    ROW(8, "");
    ROW(9, "");
    ROW(10, "");                  // the space below
    slots.more = 2;
    assert(!strcmp(row(7, slots), ""));   // not a flag we know
    slots.more = 1;
    no_style = 1;                 // a Div without a style: the row stays Phoenix's
    ROW(4, "");
    no_style = 0;

    // the items' heights: only the title rows, and only for a list we know
    build_items(0);
    uint32_t more = 36 * 4 + pd_version % 4;
    for (int i = 0; i < 11; i++) assert(heights[i] == 176 + (i == 4 || i == 6 || i == 7 ? more : 0));
    spare = 1; build_items(0); assert(heights[4] == 176);
    spare = 0; build_items(1); assert(heights[4] == 176);
    is_empty = 1; build_items(0); assert(heights[4] == 176);
    is_empty = 0;

    // a new message moves a DM up in its own group; a new DM; every DM grouped
    list("fadebc"); is("fdbaec");
    list("gfadebc"); is("fdbgaec");
    list("db"); is("db"); ROW(4, "Important"); ROW(5, "Calm"); ROW(6, "");
    list("b"); is("b"); ROW(4, "Calm");
    list("ace"); is("ace"); ROW(4, "");   // none of the groups' DMs: no title at all
    assert(ask().p != NULL);
    list(""); assert(ask().p == phoenix && !pd_last);
    assert(pd_order((struct pd_ids){NULL, 5}).p == NULL);
    assert(pd_order((struct pd_ids){phoenix, PD_MAX_DMS + 1}).p == phoenix && !pd_last);

    // more lists than copies: each answer stays right
    for (int r = 0; r < 3; r++)
        for (int n = 1; n < 30; n++) {
            nphoenix = (size_t)n;
            for (int i = 0; i < n; i++) phoenix[i] = 200 - (uint64_t)i * 3;
            struct pd_ids o = ask();
            uint64_t sum = 0, want = 0;
            for (int i = 0; i < n; i++) sum += o.p[i], want += phoenix[i];
            assert(o.n == (size_t)n && sum == want);
        }

    // own order, then another name: the items differ so the title is drawn again
    list("abcdef");
    uint32_t version = pd_version;
    put("#0\t-\tImportant\n#1\t-\tCalm\n102\t0\t1\n98\t0\t2\n97\t0\t3\n99\t1\t4\n");
    assert(synced(1, 0, 0) == 1 && pd_version != version);
    is("fbacde");
    put("#0\t-\tUrgent\n102\t0\t0\n102\t0\t0\n");
    is("fbacde");                 // the rows stay as they are until then
    assert(synced(1, 0, 0) == 1);
    is("fabcde");
    ROW(4, "Urgent"); ROW(5, "Other");

    // switched off and on; the tick asks for the redraw, twice, then rests
    for (int i = 0; i < 4; i++) pd_tick();
    redraws = 0; pd_tick(); assert(!redraws);
    is_on = 0;
    for (int i = 0; i < 4; i++) pd_tick();
    assert(redraws == 2);
    assert(synced(1, 0, 0) == 1 && ask().p == phoenix);
    ROW(4, "");
    is_on = 1;
    put("#0\t-\tUrgent\n101\t0\t0\n");
    for (int i = 0; i < 4; i++) pd_tick();
    assert(redraws == 4);
    is("abcdef");                 // read, but not shown before the sync
    assert(synced(1, 0, 0) == 1);
    is("eabcdf");
    put("");                      // no groups left
    assert(synced(1, 0, 0) == 1 && ask().p == phoenix);

    // what a redraw is for is the sidebar's own view: not the workspace (all the
    // sync gets), which leaves the list as it was drawn, nor another region
    assert(!shown);
    static uint8_t region[0x1400];
    void *cx[7][2] = {{0}};
    for (int kind = 0; kind < 7; kind++) {
        region[0x1358] = (uint8_t)kind;
        assert(pd_region(region, region, region, cx[kind]) == region && drawn == cx[kind]);
        assert(shown == (kind ? cx[1] : NULL));
    }
    synced(1, 0, 0);
    assert(shown == cx[1]);
    puts("PinDMs native ok");
    return 0;
}
"""
)
with tempfile.TemporaryDirectory() as d:
    out = run(CODE, os.path.join(d, "native-pin-dms.txt"))
print("PinDMs native: no C compiler, only the table checked" if out is None else out.strip())
