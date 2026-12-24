#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord's rows in the Settings sidebar don't need Discord to be in English: a row is found by the page its click
opens (preload/ui/sidebar.c), on sidebars made up like Phoenix's, in a few languages."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import defines, function, run, struct

UI = ROOT / "preload" / "ui"
SIDEBAR = (UI / "sidebar.c").read_text(encoding="utf-8")

HARNESS = (
    r"""
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define LOG(...) do {} while (0)
#define CODE(p) ((void *)(p))
#define RAW(p) ((void *)(p))
typedef void (*click_fn)(void *self, void *event, void *window, void *app);
"""
    + defines((UI / "ui.h").read_text(encoding="utf-8"), "PAGE_CONNECTED_APPS", "PAGE_PHOENIX")
    + "\n"
    + defines(SIDEBAR, "ENTRY_SIZE", "ENTRY_ID", "ENTRY_NAME", "ENTRY_CLICK", "MIN_PAGE_ROWS")
    + "\nenum { ROW, BADGE_ROW, HEADING, UNTITLED, OPEN = 5, SEPARATOR = 7 };\n"
    + struct(SIDEBAR, "entries")
    + struct(SIDEBAR, "dyn_vtable")
    + r"""
static int our_page = PAGE_PHOENIX;
static uint8_t page_click[0x100];
static struct dyn_vtable own_vtable;
static click_fn own_click;
static const struct dyn_vtable *pages_click;
static size_t page_at;
static void on_own_click(void *self, void *event, void *window, void *app) { (void)self, (void)event, (void)window, (void)app; }
"""
    + "\n".join(
        function(SIDEBAR, n) for n in ("own_row", "row_click", "pages_at", "find_pages", "row_page", "row_to_borrow")
    )
    + r"""
static void open_page(void *self, void *event, void *window, void *app) { (void)self, (void)event, (void)window, (void)app; }
static void log_out(void *self, void *event, void *window, void *app) { (void)self, (void)event, (void)window, (void)app; }
#define PLACE 0x58
static const struct dyn_vtable PAGES = {0, 0x60, 8, open_page, open_page, open_page}, OTHER = {0, 0x20, 8, log_out, log_out, log_out};

static uint8_t rows[64][ENTRY_SIZE] __attribute__((aligned(16)));
static struct entries v = {64, rows[0], 0};

static void small(uint8_t *s, const char *t) {   // Phoenix's small string: a long one is on the heap
    size_t n = strlen(t);
    if (n < 24) {
        s[0] = (uint8_t)n;
        memcpy(s + 1, t, n);
        return;
    }
    uint64_t *arc = calloc(1, 17 + n);
    memcpy(arc + 2, t, n);
    s[0] = 25;
    memcpy(s + 8, &arc, 8);
    memcpy(s + 16, &n, 8);
}
static uint8_t *add(uint32_t kind, const char *label, int page) {
    uint8_t *e = rows[v.len++], *data = malloc(0x60);
    const struct dyn_vtable *vt = page < 0 ? &OTHER : &PAGES;
    char id[128];
    memset(e, 0, ENTRY_SIZE);
    memcpy(e, &kind, 4);
    snprintf(id, sizeof id, "us-%s", label);
    small(e + ENTRY_ID, id);
    small(e + ENTRY_NAME, label);
    memset(data, 0x41, 0x60);   // the same handles in every row
    if (page >= 0) data[PLACE] = (uint8_t)page;
    memcpy(e + ENTRY_CLICK, &data, 8);
    memcpy(e + ENTRY_CLICK + 8, &vt, 8);
    return e;
}
// name: Connected Apps' in some language. hidden: Discord doesn't list it
static void sidebar(const char *name, uint32_t kind, int hidden, int phoenix) {
    v.len = 0;
    rows[v.len++][0] = UNTITLED;
    rows[v.len++][0] = OPEN;
    add(ROW, "2", 2), add(ROW, "3", 3);
    if (phoenix) add(ROW, "Phoenix", PAGE_PHOENIX);
    rows[v.len++][0] = SEPARATOR;
    rows[v.len++][0] = HEADING;
    add(ROW, "26", 26), add(ROW, "10", 10), add(BADGE_ROW, "11", 11), add(ROW, "21", 21);
    if (!hidden) add(kind, name, PAGE_CONNECTED_APPS);
    add(ROW, "17", 17);
    add(ROW, "", -1);
}

int main(void) {
    const char *names[] = {"Connected Apps", "Applications connectées", "Verbundene Apps", "連携しているアプリ",
        "Подключённые приложения", "Συνδεδεμένες εφαρμογές"};
    // before the sidebar is known, and with rows that aren't what we know: nothing
    v.len = 0;
    assert(row_page(rows[0]) == -1 && !row_to_borrow(&v));
    for (int i = 0; i < 9; i++) add(ROW, "?", -1);
    find_pages(&v);
    assert(!pages_click && !row_to_borrow(&v));

    for (size_t i = 0; i < sizeof names / sizeof *names; i++)
        for (uint32_t kind = ROW; kind <= BADGE_ROW; kind++) {
            pages_click = NULL;
            sidebar(names[i], kind, 0, 0);
            find_pages(&v);
            assert(pages_click == &PAGES && page_at == PLACE);
            const uint8_t *e = row_to_borrow(&v);
            assert(e && row_page(e) == PAGE_CONNECTED_APPS);
        }
    // two places that differ from row to row: we can't say which is the page
    sidebar(names[1], ROW, 0, 0);
    for (size_t i = 0; i < v.len; i++) {
        const uint8_t *data;
        if (row_click(rows[i], &data) == &PAGES) ((uint8_t *)data)[8] = (uint8_t)i;
    }
    pages_click = NULL;
    find_pages(&v);
    assert(!pages_click);

    // Discord's own Phoenix row is found by its page too, and keeps its name while it says oncord
    sidebar(names[1], ROW, 0, 1);
    find_pages(&v);
    uint8_t *own = NULL;
    for (size_t i = 0; i < v.len; i++)
        if (row_page(rows[i]) == our_page) own = rows[i];
    assert(own);
    own_row(own);
    assert(own_click == open_page && !memcmp(own + ENTRY_ID, "\x0aus-Phoenix", 11));
    small(own + ENTRY_ID, "us-oncord"), small(own + ENTRY_NAME, "oncord");
    own_row(own);
    assert(!memcmp(own + ENTRY_ID, "\x0aus-Phoenix", 11) && !memcmp(own + ENTRY_NAME, "\x07Phoenix", 8));

    // Connected Apps isn't listed: another row will do, but not Phoenix's own
    sidebar(names[1], ROW, 1, 0);
    assert(row_page(row_to_borrow(&v)) == 17);
    v.len -= 2;
    add(ROW, "Phoenix", PAGE_PHOENIX);
    assert(row_page(row_to_borrow(&v)) == 21);
    // a search shows a few rows: oncord's go, unless Connected Apps is one of them
    v.len = 0;
    add(ROW, "10", 10), add(ROW, "21", 21);
    assert(!row_to_borrow(&v));
    add(ROW, names[3], PAGE_CONNECTED_APPS);
    assert(row_page(row_to_borrow(&v)) == PAGE_CONNECTED_APPS);
    puts("ok");
    return 0;
}
"""
)


MISSING = (
    r"""
#include <assert.h>
#include <stdio.h>
#include <string.h>
static const char *requests_path = "/dev/stdout";
static unsigned rows_added, sidebars_ended;
static int page = 1, writes;
static void fit_write(int in) { page = in, writes++; }
"""
    + defines(SIDEBAR, "DRAWS_WITHOUT_ROWS")
    + "\n"
    + function(SIDEBAR, "check_rows")
    + r"""
int main(void) {
    check_rows();
    assert(page && !writes);   // one draw can still be too early
    for (int i = 0; i < 5; i++) sidebars_ended++, check_rows();
    assert(!page && writes == 1);   // said once
    rows_added++, check_rows(), check_rows();
    assert(page && writes == 2);   // they came after all
    for (int i = 0; i < 5; i++) check_rows();   // a search, which has none of them
    assert(page && writes == 2);
    return 0;
}
"""
)


def test_rows_missing():
    """Settings without oncord's rows: the proxy hears it once."""
    if sys.platform != "win32":
        out = run(MISSING)
        assert out is None or out == "*no_page_rows\n", out


def test_rows_in_every_language():
    out = run(HARNESS)
    assert out is None or out.strip() == "ok", out


if __name__ == "__main__":
    test_rows_in_every_language()
    test_rows_missing()
    print("sidebar rows ok")
