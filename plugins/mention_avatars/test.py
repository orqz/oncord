# SPDX-License-Identifier: GPL-3.0-or-later
"""MentionAvatars: the address table, the addresses the proxy writes, and the C compiled with stand-ins for
Phoenix's functions."""

import io
import pathlib
import platform
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from helpers import remove  # noqa: E402
from native_c import KEEP, NATIVE, function, run

from parity_common import P  # noqa: E402

p = check_native.native_plugins()["mention_avatars"]
assert p["name"] == "MentionAvatars" and set(p["os"]) == {"linux", "windows", "mac"}, p["os"].keys()
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"MA_WALK", "MA_RUN", "MA_INLINE", "MA_URL", "MA_DEALLOC", "MA_CONTENT", "MA_PREP"}, osname
    assert set(t["start"]) == {"MA_WALK", "MA_RUN", "MA_URL", "MA_CONTENT", "MA_PREP"}, osname
    # the call sites are only needed on Windows (native.addr.h, MA_PREP)
    assert set(t.get("data", {})) == ({"MA_D_SITE1", "MA_D_SITE2"} if osname == "windows" else set()), osname
src_c = (NATIVE.parent.parent / "plugins" / "mention_avatars" / "native.c").read_text(encoding="utf-8")
assert "MA_PREP_DETOUR" in src_c and "ma_prep_sites" in src_c
# the walk and run rows are RoleColorEverywhere's (mentions.h hooks them once for both)
rce = check_native.native_plugins()["role_color_everywhere"]
for osname in ("linux", "windows", "mac"):
    a, b = p["os"][osname]["2.0.101989"], rce["os"][osname]["2.0.101989"]
    assert a["fn"]["MA_WALK"] == b["fn"]["RCE_WALK"] and a["fn"]["MA_RUN"] == b["fn"]["RCE_RUN"], osname
    assert a["start"]["MA_WALK"] == b["start"]["RCE_WALK"] and a["start"]["MA_RUN"] == b["start"]["RCE_RUN"]

# the proxy's half
ma = P["MentionAvatars"]
tmp = pathlib.Path(tempfile.mkdtemp())
ma.FILE.path = tmp / "native-mention-avatars.txt"
ma.FILE.clear()
assert (
    ma.avatar_url({"id": str(5 << 22), "avatar": None})
    == "https://cdn.discordapp.com/oncord/mention/embed/avatars/5.png"
)
assert (
    ma.avatar_url({"id": "77", "avatar": "abc"})
    == "https://cdn.discordapp.com/oncord/mention/avatars/77/abc.webp?size=64"
)
assert (
    ma.avatar_url({"id": "77", "avatar": "a_x"})
    == "https://cdn.discordapp.com/oncord/mention/avatars/77/a_x.webp?size=64"
)
assert (
    ma.avatar_url({"id": "77", "avatar": "abc"}, ({"avatar": "srv"}, "5"))
    == "https://cdn.discordapp.com/oncord/mention/guilds/5/users/77/avatars/srv.webp?size=64"
)
assert ma.avatar_url({"id": "x"}) is None
ma.on_dispatch(
    "MESSAGE_CREATE",
    {
        "id": "9",
        "channel_id": "3",
        "guild_id": "5",
        "content": "<@77> <@78>",
        "mentions": [{"id": "77", "avatar": "abc"}, {"id": "78", "avatar": None, "member": {"avatar": "m"}}],
    },
)
text = ma.FILE.path.read_text(encoding="utf-8")
assert "77\thttps://cdn.discordapp.com/oncord/mention/avatars/77/abc.webp?size=64\n" in text, text
assert "78\thttps://cdn.discordapp.com/oncord/mention/guilds/5/users/78/avatars/m.webp?size=64\n" in text, text
remove(ma.FILE.path)
ma.on_dispatch("MESSAGE_CREATE", {"id": "10", "channel_id": "3", "content": "hi", "mentions": []})
assert not ma.FILE.path.exists(), "nothing new: nothing written"
assert ma.avatar_url({"id": "79", "username": "n"}) is None, "no avatar field: not known, no default picture"
# every user object seen, not only mentions: your own account, friends, members, authors
ma.on_dispatch(
    "READY",
    {
        "user": {"id": "1", "username": "me", "avatar": "selfie"},
        "users": [
            {"id": "2", "username": "friend", "avatar": "f"},
            {"id": "3", "username": "plain", "avatar": None},
            {"id": "78", "username": "srv", "avatar": "glob"},
        ],
        "guilds": [{"id": "5", "name": "g", "icon": "i"}],
    },
)
text = ma.FILE.path.read_text(encoding="utf-8")
assert "1\thttps://cdn.discordapp.com/oncord/mention/avatars/1/selfie.webp?size=64\n" in text, text
assert "2\thttps://cdn.discordapp.com/oncord/mention/avatars/2/f.webp?size=64\n" in text
assert "3\thttps://cdn.discordapp.com/oncord/mention/embed/avatars/" in text, "avatar null: Discord's default"
assert "78\thttps://cdn.discordapp.com/oncord/mention/guilds/5/users/78/avatars/m.webp?size=64\n" in text, (
    "a server picture stays"
)
assert "\n5\t" not in text, "a server isn't a user"
ma.on_response(
    type("R", (), {"oncord_path": "/guilds/5/members"})(),
    [{"user": {"id": str(n), "username": "u", "avatar": "h"}} for n in range(100, 140)],
)
assert list(ma.FILE.lines)[-1] == "1", "your own account stays newest"
py = (ROOT / "plugins" / "mention_avatars" / "plugin.py").read_text(encoding="utf-8")
src = (NATIVE.parent.parent / "plugins" / "mention_avatars" / "native.c").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and "NATIVE = True" in py and "native_on(MA_NAME)" in src

# a role's own icon, or the drawn one
import oncord_guilds

oncord_guilds._role("5", {"id": "300000000000000001", "name": "a", "icon": "abc"})
oncord_guilds._role("5", {"id": "300000000000000002", "name": "b"})
rids = [f"30000000000000000{n}" for n in (1, 2, 3)]  # nobody has told oncord about the third
content = " ".join(f"<@&{r}>" for r in rids)
ma.on_dispatch("MESSAGE_CREATE", {"id": "11", "channel_id": "3", "content": content, "mentions": []})
drawn = "https://cdn.discordapp.com/oncord/mention/role/"
want = [f"https://cdn.discordapp.com/role-icons/{rids[0]}/abc.webp?size=64", drawn, drawn]
assert [ma.FILE.lines[r] for r in rids] == want

# the pictures themselves
from mitmproxy.test import tflow
from PIL import Image

from parity_common import turn_on

import http_traffic

turn_on("MentionAvatars")
asked = []


def fake_fetch(url, agent=""):
    asked.append(url)
    out = io.BytesIO()
    Image.new("RGB", (128, 128), "red").save(out, "PNG")
    return out.getvalue()


def get(path):
    flow = tflow.tflow()
    flow.request.host, flow.request.path = "cdn.discordapp.com", path
    flow.request.headers["host"] = "cdn.discordapp.com"
    http_traffic.request(flow)
    return flow.response


pictures_module = sys.modules["pictures"]
real_fetch, pictures_module.fetch = pictures_module.fetch, fake_fetch
try:
    res = get("/oncord/mention/avatars/77/abc.webp?size=64")
    assert asked == ["https://cdn.discordapp.com/avatars/77/abc.webp?size=64"]
    face = Image.open(io.BytesIO(res.content))
    assert face.size == (64, 64) and face.getpixel((32, 32)) == (255, 0, 0, 255), "the picture"
    assert all(face.getpixel(p)[3] == 0 for p in ((1, 1), (62, 1), (10, 10), (53, 53))), "round"
    get("/oncord/mention/avatars/77/abc.webp?size=64")
    assert len(asked) == 1, "kept"
    icon = Image.open(io.BytesIO(get("/oncord/mention/role/7ee0a8.png").content))
    assert icon.getpixel((25, 23)) == (0x7E, 0xE0, 0xA8, 255) and icon.getpixel((1, 1))[3] == 0
    for path in ("/oncord/mention/../secret", "/oncord/other/x.png", "/oncord/mention/role/zzzzzz.png"):
        assert get(path).status_code == 404, path
    assert len(asked) == 1, "nothing of ours goes to Discord"
finally:
    pictures_module.fetch = real_fetch

# the C half
FAKES = r"""
static int on = 1;
static int native_on(const char *n) { (void)n; return on; }
static uint64_t link[8]; static uint8_t style[MN_STYLE];
static int runs, inlines; static uint8_t pushed[0x48]; static const void *pushed_style;
static int gaps, after_run;
static void *fake_run(MN_PARAMS) {
    if (after_run) { runs++; return a0; }
    /* the gap after the avatar: a run of its own, the mention's style and link, before the @name */
    if (a2 == (void *)3 && !memcmp(a1, "\xe2\x80\xaf", 3)) {
        if (runs || a3 != (void *)style || a4 != (void *)link || a0 != (void *)0xb0 || !inlines) { puts("bad gap"); exit(1); }
        gaps++;
        return a0;
    }
    runs++; return a0;
}
static void *fake_walk(MN_PARAMS) {
    ((mn_fwd_fn)the_run)((void *)0xb0, "@x", (void *)2, style, link, 0, 0, 0, 0, 0, 0, 0);
    return a1;
}
static void fake_inline(void *builder, void *item, const void *st) {
    if (builder != (void *)0xb0) { puts("bad builder"); exit(1); }
    if (runs && !after_run) { puts("pushed after the run"); exit(1); }
    inlines++; memcpy(pushed, item, 0x48); pushed_style = st;
}
static size_t freed;
static void fake_dealloc(void *ptr, size_t size, size_t align) { (void)align; freed = size; free(ptr); }
static void *fake_alloc(size_t n, size_t a) { (void)a; return malloc(n); }
struct str { size_t cap; char *ptr; size_t len; };
static struct str *fake_url(struct str *out, const void *media, uint64_t id, uint64_t animated, const void *o) {
    (void)media; (void)animated; (void)o;
    char *p = malloc(64); int n = snprintf(p, 64, "emoji/%llu", (unsigned long long)id);
    *out = (struct str){64, p, (size_t)n};
    return out;
}
static const char *cr_get(struct cr_table *t, uint64_t id) { (void)t; return id == 7 ? "https://cdn.example/a/7.webp" : id == 8 ? "https://cdn.example/role/" : NULL; }
"""
MAIN = r"""
static void url_is(uint64_t id, const char *want) {
    struct str s; freed = 0;
    ma_url((struct ma_string *)&s, 0, id, 1, 0);
    if (s.len != strlen(want) || memcmp(s.ptr, want, s.len)) { printf("url %llu: %.*s\n", (unsigned long long)id, (int)s.len, s.ptr); exit(1); }
}
/* a message's content: Phoenix's content builder (here: a walk) inside ma_content */
static void *content_walk(MN_PARAMS) { return ((mn_fwd_fn)the_walk)(MN_PASS); }
static void walk_in_content(void) {
    ma_orig_content = content_walk;
    ma_content((void *)0x5151, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
    if (*ma_content_depth()) { puts("depth not restored"); exit(1); }
}
/* an ordinary message's text: the preparation's call of the generic builder (ma_prep) */
static void walk_in_prep(void) {
    ma_orig_prep = content_walk;
    ma_prep((void *)0x5151, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
    if (*ma_content_depth()) { puts("depth not restored (prep)"); exit(1); }
}
int main(void) {
    struct native_build b = {0};
    ma_b = &b;
    ma_orig_url = (ma_url_fn)fake_url;
    if (mn_hook_before(&b, 0, 1, ma_before)) return 1;
    mn_role_cb = ma_after;
    link[0] = 6; link[1] = 7;
    ((mn_fwd_fn)the_walk)((void *)0x5151, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);   /* outside content: a system message */
    if (inlines || runs != 1) { puts("pushed outside a message's content"); return 1; }
    runs = 0;
    walk_in_content();
    uint64_t w[5]; memcpy(w, pushed, sizeof w);
    if (gaps != 1) { puts("no gap after the avatar"); return 1; }
    if (inlines != 1 || runs != 1 || w[0] != UINT64_MAX || w[1] || w[2] != 1 || w[3] || w[4] != 7 || pushed[0x28] != 0 || pushed_style != style) { puts("bad push"); return 1; }
    url_is(7, "https://cdn.example/a/7.webp");
    if (freed != 64) { puts("old string not freed"); return 1; }
    runs = 0; inlines = 0;
    walk_in_prep();
#if NATIVE_WINDOWS   /* not from the preparation's calls: the builder's other uses (reply previews, topics) */
    if (inlines || runs != 1) { puts("pushed outside the preparation"); return 1; }
#else
    if (inlines != 1 || runs != 1) { puts("no push in an ordinary message's text"); return 1; }
#endif
    link[1] = 5ull << 22; runs = 0; inlines = 0; gaps = 0;   /* picture not known: no avatar at all */
    walk_in_content();
    if (inlines || gaps || runs != 1) { puts("pushed for someone whose picture isn't known"); return 1; }
    url_is(1234, "emoji/1234");                       /* a real emoji: untouched */
    if (freed) { puts("freed a real emoji's"); return 1; }
    link[0] = 7; link[1] = 1; link[2] = 8; runs = 0; inlines = 0;   /* a role: after its name, in its colour */
    uint32_t colour = 0xab7ee0a8;
    memset(style + MN_VARIANT_AT, 0, 4); memcpy(style + MN_COLOUR_AT, &colour, 4);
    after_run = 1;
    walk_in_content();
    after_run = 0;
    memcpy(w, pushed, sizeof w);
    if (inlines != 1 || runs != 2 || w[4] != 8) { puts("no icon after a role"); return 1; }
    url_is(8, "https://cdn.example/role/7ee0a8.png");
    link[0] = 7; link[1] = 0; runs = 0; inlines = 0;               /* @everyone */
    walk_in_content();
    if (inlines) { puts("pushed for @everyone"); return 1; }
    link[0] = 6; link[1] = 9; on = 0; runs = 0;
    walk_in_content();
    if (inlines || runs != 1) { puts("pushed while off"); return 1; }
    url_is(7, "emoji/7");                             /* off: Phoenix's own */
    puts("ok");
    return 0;
}
"""
header = (NATIVE / "mentions.h").read_text(encoding="utf-8")
code = (
    r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#ifndef NATIVE_WINDOWS
#define NATIVE_WINDOWS 0
#endif
#define LOG(...) ((void)0)
"""
    + KEEP
    + r"""
struct native_build { int x; };
struct cr_table;
typedef void *(*alloc_fn)(size_t, size_t);
enum { RUST_ALLOC, MA_INLINE = 2, MA_DEALLOC = 4 };
static void *native_hook(const struct native_build *b, int i, void *detour);
static void *the_walk, *the_run;
"""
    + header
    + FAKES
    + r"""
static void *native_hook(const struct native_build *b, int i, void *detour) {
    (void)b; if (i == 0) { the_walk = detour; return (void *)fake_walk; } the_run = detour; return (void *)fake_run;
}
static void *at(int i) { (void)i; return (void *)fake_alloc; }
#define NATIVE_AT(b, i) ((i) == MA_INLINE ? (uintptr_t)fake_inline : (uintptr_t)fake_dealloc)
#define MA_NAME "MentionAvatars"
#define MA_ITEM 0x48
#define MA_ANIMATED_AT 0x28
#define MA_NOTED 256
#define MA_BLURPLE 0x7c87f5
#define MA_GAP "\xe2\x80\xaf"
static const struct native_build *ma_b;
static struct cr_table *ma_table;
static uint64_t ma_noted[MA_NOTED];
static uint32_t ma_tint[MA_NOTED];
static unsigned ma_next;
"""
    + "\n".join(function(src, f) for f in ("ma_is_noted",))
    + r"""
typedef void (*ma_inline_fn)(void *builder, void *item, const void *style);
THREAD_VAR(int, ma_content_depth)
static mn_fwd_fn ma_orig_content, ma_orig_prep;
static uintptr_t ma_prep_sites[2];
"""
    + function(src, "ma_wanted")
    + function(src, "ma_picture")
    + function(src, "ma_before")
    + function(src, "ma_after")
    + function(src, "ma_content")
    + function(src, "ma_prep")
    + function(src, "ma_address")
    + r"""
struct ma_string { size_t cap; char *ptr; size_t len; };
typedef struct ma_string *(*ma_url_fn)(struct ma_string *out, const void *media, uint64_t id, uint64_t animated, const void *options);
typedef void (*ma_dealloc_fn)(void *ptr, size_t size, size_t align);
static ma_url_fn ma_orig_url;
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
"""
    + function(src, "ma_url")
    + MAIN
)
out = run(code)
if out is None:
    print("MentionAvatars: table and proxy ok; no C compiler, C half skipped")
    sys.exit(0)
assert out.strip() == "ok", out
if platform.machine().lower() in ("x86_64", "amd64"):  # the Windows half has x64 assembly in it
    out = run("#define NATIVE_WINDOWS 1\n" + code)
    assert out.strip() == "ok", ("windows", out)
print("MentionAvatars ok")
