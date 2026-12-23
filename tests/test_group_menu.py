# SPDX-License-Identifier: GPL-3.0-or-later
"""A group chat's right-click menu: cm_gmenu in plugins/context_menu_api/native.c with menu_entries.h, from
the entries file to the click that runs a plugin's handler, on a menu Phoenix's stand-in made."""

import tempfile
from pathlib import Path

import check_native
from native_c import FILES, run

from parity_common import ROOT, turn_on

import oncord_api
import oncord_native

TMP = Path(tempfile.mkdtemp())
oncord_native.DIR = TMP
oncord_native.STATE = TMP / "native-state.txt"
oncord_native.REQUESTS = TMP / "native-requests.txt"
CHANNEL = "700100200300400500"

table = check_native.native_plugins()["context_menu_api"]["os"]
for system in ("linux", "windows", "mac"):
    build = table[system]["2.0.101989"]
    assert "CM_GMENU" in build["fn"] and "CM_GMENU" in build["start"], system

src = (ROOT / "plugins" / "context_menu_api" / "native.c").read_text(encoding="utf-8")
entries_h = (ROOT / "preload" / "native" / "menu_entries.h").read_text(encoding="utf-8")
assert "if (b->fn[CM_GMENU].addr)" in src, "a table without it: no group chat menu, the others stay"

CODE = (
    "#include <stdint.h>\n#include <string.h>\n#include <assert.h>\n"
    + FILES
    + r"""
#define NATIVE_MAC 0
#define LOG(...) do {} while (0)
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
#define CM_HOOK static __attribute__((used))
#define CM_NAME "ContextMenuAPI"
#define RUST_ALLOC 0
typedef uint8_t buf[0x800] __attribute__((aligned(16)));
typedef void *(*alloc_fn)(size_t size, size_t align);
static void *rust_alloc(size_t size, size_t align) { (void)align; return malloc(size); }
#define at(what) rust_alloc
static const char *folder, *off = "";
static char requests_path[600];
static void cr_path(char *out, size_t n, const char *file) { snprintf(out, n, "%s/%s", folder, file); }
static const char *kept(const char *s) { return strcpy(malloc(strlen(s) + 1), s); }
static int native_on(const char *name) { return strcmp(name, off) != 0; }
static void *icon_list(void) { return NULL; }
static uint16_t icon_named(const char *name, uint16_t none) { (void)name; return none; }
static void text(uint8_t *out, const char *s) { memcpy(out, &s, sizeof s); }
"""
    + entries_h.replace('#include "chat_rows.h"', "").replace("icon_list()[0]", "1")
    + r"""
static struct me_item_fns cm_fns;
"""
    + src[
        src.index("typedef void *(*cm_gmenu_fn)") : src.index(
            "// ---------------------------------------------------------------- macOS stubs"
        )
    ]
    + r"""
// Phoenix's: props hold the label, a row keeps its id at the end of its props
static void *props(void *out, const void *label, uint32_t a, uint32_t b) {
    (void)a, (void)b;
    memset(out, 0, ME_PROPS_SIZE);
    return memcpy(out, label, 8);
}
static void *with_id(void *out, const void *item, const char *id, size_t len) {
    (void)id, (void)len;
    return memcpy(out, item, ME_ITEM);
}
static void grow(void *vec) {
    struct me_vec *v = vec;
    v->cap = v->cap * 2 + 4;
    v->ptr = realloc(v->len ? v->ptr : NULL, v->cap * ME_ITEM);
}
static int nothing;
static uint64_t asked;
static void *builder(void *out, uint64_t channel, void *cx) {
    struct me_vec *v = out;
    assert(cx == &nothing);
    asked = channel;
    *v = (struct me_vec){0, (uint8_t *)8, 0};
    if (nothing) return out;
    const uint64_t tags[] = {ME_TAG_ACTION, ME_TAG_SEPARATOR, ME_TAG_ACTION};
    for (int i = 0; i < 3; i++) {
        buf row = {0};
        *(uint64_t *)row = tags[i];
        row[8] = (uint8_t)(i + 1);
        me_push(v, row, ME_ITEM, grow);
    }
    return out;
}
static uint8_t *row(struct me_vec *v, size_t i) { return v->ptr + i * ME_ITEM; }
static uint64_t tag(struct me_vec *v, size_t i) { return *(uint64_t *)row(v, i); }
static struct me_vec menu(uint64_t channel) {
    struct me_vec v;
    assert(cm_gmenu(&v, channel, &nothing) == &v && asked == channel);
    return v;
}
int main(int argc, char **argv) {
    assert(argc == 3);
    folder = argv[1];
    uint64_t channel = strtoull(argv[2], NULL, 10);
    snprintf(requests_path, sizeof requests_path, "%s/native-requests.txt", folder);
    cm_fns = (struct me_item_fns){props, with_id, NULL, grow};
    cm_orig_gmenu = builder;

    struct me_vec v = menu(channel);   // below the first group, with a line
    assert(v.len == 5 && row(&v, 0)[8] == 1 && row(&v, 4)[8] == 3);
    assert(tag(&v, 1) == ME_TAG_SEPARATOR && tag(&v, 2) == ME_TAG_SUBMENU && tag(&v, 3) == ME_TAG_SEPARATOR);
    struct me_sub_rc *rc = *(struct me_sub_rc **)(row(&v, 2) + ME_SUB_BUILDER_AT);
    struct me_vec sub;
    me_sub_build(&sub, &rc->d);
    for (size_t i = 0; i < sub.len; i++) printf("%s\n", *(const char **)(row(&sub, i) + ME_PROPS_AT));
    struct me_rc *click = *(struct me_rc **)(row(&sub, 0) + ME_CLICK_AT);
    me_clicked(&click->d, NULL, NULL, NULL);

    off = "GroupTest";                 // no entry applies: Phoenix's menu as it was
    assert(menu(channel).len == 3);
    off = "ContextMenuAPI";
    assert(menu(channel).len == 3);
    off = "";
    nothing = 1;                       // a channel Phoenix has no menu for
    assert(menu(channel).len == 0);
    return 0;
}
"""
)

clicked = []
for kind in list(oncord_api.MENUS):  # only this test's entries
    for plugin in {e[0] for e in oncord_api.menu_entries() if e[4] == kind}:
        oncord_api.remove_entries(kind, plugin)
oncord_api.group_menu("GroupTest", "first", "First", lambda cid: clicked.append(cid))
oncord_api.group_menu("GroupTest", "hidden", "Hidden", clicked.append, when=lambda cid: False, shown_unknown=True)
oncord_api.group_menu("GroupTest", "second", "Second", clicked.append, when=lambda cid: True)
oncord_api.user_menu("GroupTest", "person", "Person", lambda uid, gid: None)
oncord_api.menu_update("group", CHANNEL)
oncord_native.hooks["menu_entries"] = oncord_api.menu_entries
oncord_native.hooks["menu_when_lines"] = oncord_api.menu_when_lines
oncord_native.write_menu()
oncord_native.write_when_now()
assert "GroupTest\tfirst\tFirst\t\tgroup\n" in oncord_native.menu_path().read_text(encoding="utf-8")

out = run(CODE, TMP, CHANNEL)
if out is None:
    print("(no C compiler: the native half wasn't run)")
    oncord_native.REQUESTS.write_text(f"?GroupTest\tfirst\t{CHANNEL}\t0\tgroup\n")
else:
    assert out.split() == ["First", "Second"], out
line = oncord_native.REQUESTS.read_text(encoding="utf-8")
assert line == f"?GroupTest\tfirst\t{CHANNEL}\t0\tgroup\n", line

# the click comes back to the handler
turn_on("ContextMenuAPI")
told = []
oncord_native.hooks["menu_click"] = lambda plugin, action, a, b, menu: told.append(
    oncord_api.menu_click(menu, plugin, action, a, b, wait=True)
)
oncord_native.apply_requests()
assert told and told[0] and clicked == [CHANNEL], (told, clicked)

# a plugin's entries can be taken out of one menu
oncord_api.remove_entries("group", "GroupTest")
assert [e[1] for e in oncord_api.menu_entries()] == ["person"]
print("group chat menu ok")
