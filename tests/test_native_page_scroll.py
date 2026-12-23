# SPDX-License-Identifier: GPL-3.0-or-later
"""Each of oncord's settings pages opens at the top: the box it scrolls in gets an id of its own (preload/ui/page.c)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import function, run

SRC = (ROOT / "preload" / "ui" / "page.c").read_text(encoding="utf-8")
CODE = (
    r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
enum { TAB_ONCORD, TAB_PLUGINS, TAB_THEMES };
static struct { const char *id; } TABS[] = {{"general"}, {"plugins"}, {"themes"}};
static int oncord_tab, our_page = 40;
static long open_plugin = -1;
static uint8_t page_byte = 40;
static uintptr_t oncord_page_byte;
static int page_is_ours;
static char got[32];
static void *phoenix(const char *id, size_t n, void *node, uint32_t bar) {
    assert(bar == 1);
    snprintf(got, sizeof got, "%.*s", (int)n, id);
    return node;
}
static void *(*orig_page_scroll)(const char *, size_t, void *, uint32_t) = phoenix;
"""
    + function(SRC, "oncord_is_open")
    + "\n"
    + function(SRC, "page_scroll_hook")
    + r"""
static const char *id(void) {
    assert(page_scroll_hook("us-page/", 7, got, 1) == got);
    return got;
}
int main(void) {
    assert(!strcmp(id(), "us-page"));   // Settings hasn't been open yet
    oncord_page_byte = (uintptr_t)&page_byte;
    assert(!strcmp(id(), "us-page"));   // Discord's own page 16
    page_is_ours = 1;
    assert(!strcmp(id(), "general"));
    oncord_tab = TAB_PLUGINS;
    assert(!strcmp(id(), "plugins"));
    open_plugin = 3;
    assert(!strcmp(id(), "oncord-plugin"));
    oncord_tab = TAB_THEMES;   // the plugin's settings are still open on the other tab
    assert(!strcmp(id(), "themes"));
    page_byte = 5;   // a page of Phoenix's own
    assert(!strcmp(id(), "us-page"));
    puts("ok");
    return 0;
}
"""
)

if __name__ == "__main__":
    out = run(CODE)
    assert out is None or out.strip() == "ok", out
    print("page scroll ok" if out else "page scroll: no compiler, skipped")
