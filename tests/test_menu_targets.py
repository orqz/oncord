# SPDX-License-Identifier: GPL-3.0-or-later
"""Where plugin entries stand in Phoenix's menus, and those about a picture, an emoji or marked text."""

import pathlib
import tempfile
import time

import native_c
from mitmproxy.test import tflow, tutils

from parity_common import P, menus, oncord_api, turn_on

import http_traffic
import oncord_native

TMP = pathlib.Path(tempfile.mkdtemp())
oncord_native.DIR = TMP
oncord_native.STATE = TMP / "native-state.txt"
oncord_native.REQUESTS = TMP / "requests.txt"
N = "ContextMenuAPI"
turn_on(N)

seen = []


def handler(*got):
    seen.append(got)


oncord_api.message_menu(N, "deep", "Deep", handler)
oncord_api.message_menu(N, "high", "High", handler, top=True)
oncord_api.server_menu(N, "below", "Below", handler, manage=True, below="some-row")
oncord_api.picture_menu(N, "one", "One", handler, submenu="Look  Up")
oncord_api.emoji_menu(N, "own", "Own", handler, custom=True)
oncord_api.text_menu(N, "words", "Words", handler)
oncord_native.hooks["menu_entries"] = oncord_api.menu_entries
oncord_native.write_menu()
lines = oncord_native.menu_path().read_text(encoding="utf-8").splitlines()
ours = [x.split("\t") for x in lines if x.startswith(f"{N}\t")]
assert {f[1]: f[4:] for f in ours} == {
    "deep": [],
    "high": ["message", "", "", "", "top"],
    "below": ["server", "", "", "manage", "by/some-row"],
    "one": ["picture", "", "", "", "top/Look Up"],
    "own": ["emoji", "", "", "custom", "top"],
    "words": ["text", "", "", "", "top"],
}, ours

(TMP / oncord_native.WHEN_FILE).write_text(
    "MessageLogger\thistory\tmessage\t7\nMessageLogger\tclear\tmessage\t7\nMessageLogger\tclear\tmessage\t8\n"
    "MessageLogger\tclear\tserver\t7\n"
)
cm = (native_c.ROOT / "plugins" / "context_menu_api" / "native.c").read_text(encoding="utf-8")
code = (
    native_c.MENU
    + native_c.defines(cm, "CM_ID_PREFIX", "CM_SITEM", "CM_SSEPARATOR", "CM_ROW_ID", "CM_COLOR_AT")
    + r"""
static uint64_t cm_sguild;
#define NATIVE_AT(build, name) server_row
typedef void *(*cm_snew_fn)(void *, const char *, size_t, const void *);
static void *server_row(void *out, const char *id, size_t len, const void *label) {
    uint8_t *row = memset(out, 0, CM_SITEM);
    row[CM_ROW_ID] = (uint8_t)len;
    memcpy(row + CM_ROW_ID + 1, id, len);
    return out;
}
"""
    + "\n".join(native_c.function(cm, fn) for fn in ("cm_server_row", "cm_find_row", "cm_add_beside", "cm_our_slot"))
    + r"""
static void check_server(uint64_t guild, int report, int leave, int clear) {
    uint8_t rows[4][CM_SITEM] __attribute__((aligned(16))) = {0};
    struct me_vec v = {4, rows[0], 1};
    server_row(rows[0], "move-to", 7, NULL);
    if (report) server_row(rows[v.len++], "report-guild", 12, NULL);
    if (leave) server_row(rows[v.len++], "leave", 5, NULL);
    cm_sguild = guild;
    cm_add_beside(&v, NULL);
    assert(v.len == 1 + report + leave + clear && cm_find_row(&v, "move-to") == 0);
    if (report) assert(cm_find_row(&v, "report-guild") == 1 + clear);
    if (leave) assert(cm_find_row(&v, "leave") == v.len - 1);
    if (clear) {
        int slot = cm_our_slot(rows[1] + CM_ROW_ID);
        assert(slot >= 0 && rows[1][CM_COLOR_AT] == 2);
        assert(!strcmp(me_slots[slot].plugin, "MessageLogger") && !strcmp(me_slots[slot].action, "clear"));
    }
}
static void check_history(const char *id, uint64_t message, int clear) {
    struct me_item_fns f = {props, with_id, NULL, grow};
    struct me_vec v = {0};
    buf row = {0};
    *(uint64_t *)row = ME_TAG_ACTION;
    me_push(&v, row, ME_ITEM, grow);
    *(uint64_t *)row = ME_TAG_SEPARATOR;
    me_push(&v, row, ME_ITEM, grow);
    *(uint64_t *)row = ME_TAG_ACTION;
    row[ME_ID_AT] = (uint8_t)strlen(id);
    memcpy(row + ME_ID_AT + 1, id, strlen(id));
    me_push(&v, row, ME_ITEM, grow);
    row[ME_ID_AT] = 0;
    me_push(&v, row, ME_ITEM, grow);
    me_add_menu_items(&v, &f, ME_MESSAGE, "MessageMenuAPI", 1, message);
    size_t at = me_has(&v, id);
    assert(at == v.len - 1 && at >= (clear ? 3u : 2u));
    assert(me_line_at(&v, at - (clear ? 3 : 2), ME_ITEM));
    if (clear) {
        uint8_t *item = v.ptr + (at - 2) * ME_ITEM;
        assert(*(uint64_t *)item == ME_TAG_ACTION && item[ME_COLOR_AT] == 2);
        struct me_rc *rc = *(struct me_rc **)(item + ME_CLICK_AT);
        assert(!strcmp(rc->d.plugin, "MessageLogger") && !strcmp(rc->d.action, "clear"));
    }
    free(v.ptr);
}
int main(int argc, char **argv) {
    assert(argc == 2);
    folder = argv[1];
    me_reload();
    for (size_t i = 0; i < me_n; i++) {
        const struct me_entry *e = &me_list[i];
        if (!strcmp(e->plugin, "ContextMenuAPI"))
            printf("%s %s %d %s %s %d%d%d\n", e->action, ME_KIND[e->kind], e->top, e->group ? e->group : "-",
                   e->by ? e->by : "-", e->picture, e->custom, e->manage);
    }
    // a menu on a picture: the entry of the same name as the picture's submenu stays away
    struct me_entry whole = me_list[0];
    whole.kind = ME_MESSAGE;
    for (size_t i = 0; i < me_n; i++)
        if (me_list[i].group && !strcmp(me_list[i].group, "Look Up")) whole.plugin = me_list[i].plugin;
    whole.label = "Look Up";
    me_target.message = 5;
    assert(!me_doubled(&whole, 5));
    me_target_set(ME_PICTURE, "x", 1);
    assert(me_doubled(&whole, 5) && !me_doubled(&whole, 6));
    whole.label = "Deep";
    assert(!me_doubled(&whole, 5));
    check_history("report", 7, 1);
    check_history("delete", 8, 1);
    check_history("report", 9, 0);
    check_server(7, 1, 1, 1);
    check_server(7, 0, 1, 1);
    check_server(7, 0, 0, 1);
    check_server(8, 1, 1, 0);
    return 0;
}
"""
)
out = native_c.run(code, TMP)
if out is None:
    print("(no C compiler: the parser wasn't run)")
else:
    assert sorted(out.splitlines()) == [
        "below server 0 - some-row 001",
        "deep message 0 - - 000",
        "high message 1 - - 000",
        "one picture 1 Look Up - 000",
        "own emoji 1 - - 010",
        "words text 1 - - 000",
    ], out


def click(line):
    del seen[:]
    oncord_native.REQUESTS.write_text(line + "\n", encoding="utf-8")
    oncord_native.apply_requests()
    for _ in range(100):
        if seen:
            break
        time.sleep(0.01)
    return seen


oncord_native.hooks["menu_click"] = lambda plugin, action, a, b, menu="message", target="": menus.menu_click(
    menu, plugin, action, a, b, wait=True, target=target
)
assert click(f"?{N}\tone\t1\t2\tpicture\thttps://cdn.example/a%2520b.png") == [
    ("1", "2", "https://cdn.example/a%20b.png")
]
assert click(f"?{N}\town\t1\t2\temoji\t555") == [("1", "2", "555")]
assert click(f"?{N}\twords\t1\t2\ttext\ttwo%0awords%09é") == [("1", "2", "two\nwords\té")]
assert menus.menu_click("picture", N, "words", "1", "2", target="x") is None, "an entry of another menu"

PNG = b"\x89PNG\r\n\x1a\n" + bytes(32)
got = {}
V = "BiggerStreamPreview"
turn_on(N, V)
oncord_api.user_menu(V, "show", "Show", handler, picture=lambda uid, gid: got.get(uid))


def load(path):
    f = tflow.tflow()
    f.request = tutils.treq(method=b"GET", path=path.encode(), host="cdn.discordapp.com", port=443)
    f.request.headers["host"] = "cdn.discordapp.com"
    kept, http_traffic._later = http_traffic._later, lambda flow, req, plugin, work, rest, hook: got.update(res=work())
    got.pop("res", None)
    try:
        http_traffic.request(f)
    finally:
        http_traffic._later = kept
    return got.get("res") or f.response


assert load(f"/oncord/user/{V}/show/7/0/1.png").status_code == 404, "nothing to show"
got["7"] = PNG
res = load(f"/oncord/user/{V}/show/7/0/1.png?size=64")
assert (res.status_code, res.content, res.headers["content-type"]) == (200, PNG, "image/png")
got["7"] = b"<html>"
assert load(f"/oncord/user/{V}/show/7/0/2.png").status_code == 404, "not a picture"
for path in (f"/oncord/user/{V}/none/7/0/1.png", "/oncord/user/../../x", "/oncord/"):
    assert load(path).status_code == 404, path
got["7"] = PNG
turn_on(N)
assert load(f"/oncord/user/{V}/show/7/0/3.png").status_code == 404, "its plugin is off"

top = {}
danger = []
for (menu, plugin, action), e in menus._menu.items():
    if e["place"] == "danger":
        danger.append((menu, plugin, action))
    elif e["place"] and plugin in P and plugin != N and not action.endswith("-yes") and menu not in menus.TARGETS:
        top.setdefault(menu, set()).add(plugin)
assert danger == [("message", "MessageLogger", "clear"), ("server", "MessageLogger", "clear")]
assert all(len(v) <= 3 for v in top.values()), top
print("menu targets ok")
