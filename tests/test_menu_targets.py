# SPDX-License-Identifier: GPL-3.0-or-later
"""Where plugin entries stand in Phoenix's menus, and those about a picture, an emoji or marked text: the file for
menu_entries.h, the clicks that come back, and the pictures for Discord's viewer. No network, no Phoenix."""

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

# the file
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

# as the C side reads it
code = (
    native_c.MENU
    + r"""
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


# clicks: what was right-clicked comes back whole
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

# a picture for Discord's viewer: from the plugin, never from Discord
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

# only what Vencord has in the menu itself stands there; the menus stay short
top = {}
for (menu, plugin, action), e in menus._menu.items():
    if e["place"] and plugin in P and plugin != N and not action.endswith("-yes") and menu not in menus.TARGETS:
        top.setdefault(menu, set()).add(plugin)
assert all(len(v) <= 3 for v in top.values()), top
print("menu targets ok")
