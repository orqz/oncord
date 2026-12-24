# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings page 16 is oncord's and Discord's own "Phoenix" page: each row opens its own (preload/ui/sidebar.c)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import defines, function, run

UI = ROOT / "preload" / "ui"
SIDEBAR = (UI / "sidebar.c").read_text(encoding="utf-8")
PAGE = (UI / "page.c").read_text(encoding="utf-8")
CODE = (
    "#include <assert.h>\n#include <stdint.h>\n#include <stdio.h>\n#include <string.h>\n"
    + defines((UI / "ui.h").read_text(encoding="utf-8"), "PAGE_CONNECTED_APPS", "PAGE_PHOENIX")
    + "\n"
    + defines(SIDEBAR, "ENTRY_SIZE", "ENTRY_ID", "ENTRY_NAME", "ENTRY_CLICK")
    + r"""
#define CODE(p) ((void *)(p))
#define RAW(p) ((void *)(p))
#define LOG(...) (void)0
enum { NTABS = 5 };
typedef void (*click_fn)(void *self, void *event, void *window, void *app);
struct dyn_vtable { void *drop; size_t size, align; void *call_once, *call_mut, *call; };
static int our_page = PAGE_PHOENIX, oncord_tab, page_is_ours;
static const char *search = "", *shown_type = "";
static char name[8] = "Phoenix", *page_name = name;
static uint8_t page_click[0x100], byte = 1;
static int page_click_opens = PAGE_CONNECTED_APPS;
static uintptr_t oncord_page_byte = (uintptr_t)&byte;
static int changes;   // Discord's clicks change the page only to another one
static void go(void *self, void *event, void *window, void *app) {
    (void)event, (void)window, (void)app;
    if (byte != *(uint8_t *)self) byte = *(uint8_t *)self, changes++;
}
static click_fn page_click_call = go;
static void page_reset(void) {}
"""
    + "\n".join(function(SIDEBAR, name) for name in ("name_page", "on_menu_click"))
    + "\n"
    + function(PAGE, "page_left")
    + "\nstatic struct dyn_vtable own_vtable;\nstatic click_fn own_click;\n"
    + "\n".join(function(SIDEBAR, name) for name in ("on_own_click", "own_row"))
    + "\n"
    + "\n".join(function(PAGE, name) for name in ("oncord_is_open", "page_selected"))
    + r"""
int main(void) {
    uint64_t tab = 2, row[ENTRY_SIZE / 8] = {0};
    uint8_t *e = (uint8_t *)row, sixteen = PAGE_PHOENIX;
    page_click[0] = PAGE_CONNECTED_APPS;
    struct dyn_vtable discords = {NULL, 1, 1, go, go, go}, *seen;

    on_menu_click(&tab, NULL, NULL, NULL);
    assert(byte == PAGE_PHOENIX && oncord_is_open() && oncord_tab == 2 && !strcmp(name, "oncord "));
    assert(page_selected(byte) == 0xff);

    // Discord's row, drawn while oncord's page is open
    memcpy(e + ENTRY_ID, "\x09us-oncord", 10);
    memcpy(e + ENTRY_NAME, "\x06oncord", 7);
    row[ENTRY_CLICK / 8] = (uintptr_t)&sixteen;
    row[ENTRY_CLICK / 8 + 1] = (uintptr_t)&discords;
    own_row(e);
    own_row(e);   // a second look changes nothing
    assert(!memcmp(e + ENTRY_ID, "\x0aus-Phoenix", 11) && !memcmp(e + ENTRY_NAME, "\x07Phoenix", 8));
    seen = (struct dyn_vtable *)row[ENTRY_CLICK / 8 + 1];
    changes = 0;
    ((click_fn)seen->call)((void *)row[ENTRY_CLICK / 8], NULL, NULL, NULL);
    assert(byte == PAGE_PHOENIX && changes == 1 && !oncord_is_open() && !strcmp(name, "Phoenix"));
    assert(page_selected(byte) == PAGE_PHOENIX);

    on_menu_click(&tab, NULL, NULL, NULL);   // and back
    assert(oncord_is_open());
    search = "pin", shown_type = "Chat";
    page_left();
    assert(!oncord_is_open() && !search[0] && !shown_type[0]);
    puts("ok");
    return 0;
}
"""
)


def test_page_16():
    out = run(CODE)
    assert out is None or out.strip() == "ok", out


if __name__ == "__main__":
    test_page_16()
    print("page 16 ok")
