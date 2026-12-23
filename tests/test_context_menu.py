# SPDX-License-Identifier: GPL-3.0-or-later
"""ContextMenuAPI: plugins' entries in the menus of a person and of a server.
Covers the proxy's half, the native half's text contract, and its entries parser
and server row ids, compiled and run (that part needs a C compiler).
The hooks need a logged-in Phoenix: tests/live-checklist.md. No network."""

import pathlib
import re
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import native_c

from parity_common import ROOT, P, notes, turn_on

import oncord_api
import oncord_native

TMP = pathlib.Path(tempfile.mkdtemp())
oncord_native.DIR = TMP
oncord_native.STATE = TMP / "native-state.txt"
oncord_native.REQUESTS = TMP / "native-requests.txt"

calls = []  # every request a plugin made: (method, path, yours?)


def fake(routes):
    def api(method, path, body=None, timeout=10):
        calls.append((method, path, oncord_api.user_triggered()))
        for (m, p), res in routes.items():
            if m == method and (p == path or (p.endswith("*") and path.startswith(p[:-1]))):
                return res
        return 404, None

    return api


def threads():
    import threading

    return [t for t in threading.enumerate() if t.name.startswith("oncord-menu-")]


def click(plugin, action, a, b, menu):
    """A click as the native side reports it, through the bridge and core."""
    oncord_native.REQUESTS.write_text(f"?{plugin}\t{action}\t{a}\t{b}\t{menu}\n")
    del notes[:]
    oncord_native.apply_requests()
    for t in threads():
        t.join(10)
    return list(notes)


# registering
entries = {(p, a, m): label for p, a, label, _icon, m, *_ in oncord_api.menu_entries()}
want = {
    ("ViewIcons", "avatar", "user"): "Open Avatar",
    ("ViewIcons", "banner", "user"): "Open Profile Banner",
    ("ViewIcons", "icon", "server"): "Open Server Icon",
    ("ViewIcons", "banner", "server"): "Open Server Banner",
    ("BiggerStreamPreview", "preview", "user"): "Open Stream Picture",
    ("CopyUserURLs", "copy", "user"): "Copy Profile Link",
    ("ShowHiddenThings", "modview", "user"): "Show Mod View",
    ("ShowHiddenThings", "hidden", "server"): "Show Hidden Things",
    ("ExpressionManager", "clone", "message"): "Clone Emojis Into This Server",
}
for k, label in want.items():
    assert entries.get(k) == label, (k, entries.get(k))
# the message menu's list stays message-only; the same (plugin, action) may be in two menus
assert all(len(e) == 4 for e in oncord_api.message_menu_entries())
assert ("ViewIcons", "avatar") in {(p, a) for p, a, _l, _i in oncord_api.message_menu_entries()}
assert not calls, "registering an entry must not call Discord"
for reg in (oncord_api.user_menu, oncord_api.server_menu):
    for bad in [("Bad Name", "x", "L"), ("P", "a b", "L"), ("P", "x", "  ")]:
        try:
            reg(*bad, lambda *a: None)
            raise AssertionError(f"accepted {bad}")
        except ValueError:
            pass

# the entries file: message lines keep 4 fields, user/server lines say their menu
oncord_native.hooks["menu_entries"] = oncord_api.menu_entries
oncord_native.write_menu()
text = oncord_native.menu_path().read_text(encoding="utf-8")
assert "ViewIcons\tavatar\tOpen Avatar\t\tuser\n" in text, text
assert "ViewIcons\ticon\tOpen Server Icon\t\tserver\n" in text, text
assert "ViewIcons\tbanner\tOpen Server Banner\t\tserver\tshow\n" in text, text
assert "BiggerStreamPreview\tpreview\tOpen Stream Picture\t\tuser\thide\n" in text, text
assert "CopyEmojiMarkdown\tcopy\tCopy Emoji Codes\tCopy\tmessage\thide\n" in text, text
assert "ImageFilename\tnames\tShow Picture Names\tImageFile\tmessage\thide\n" in text, text
assert "ExpressionManager\tclone\tClone Emojis Into This Server\tReactionPlus\tmessage\thide\n" in text, text
assert "ViewIcons\tbanner\tOpen Profile Banner\t\tuser\tshow\n" in text, text
for line in text.splitlines():
    f = line.split("\t")
    if len(f) > 4 and f[4] in ("button", "hover"):  # tests/test_message_buttons.py
        continue
    assert (
        len(f) == 4
        or (len(f) == 5 and f[4] in ("user", "server", "role", "group"))
        or (len(f) == 6 and f[4] in ("message", "user", "server", "role", "group") and f[5] in ("hide", "show"))
        or (
            len(f) == 7
            and f[4] in ("message", "user", "server", "role", "group")
            and f[5] in ("", "hide", "show")
            and f[6]
        )
    ), line

# clicks
seen = []
oncord_api.user_menu("TestPlugin", "u", "U", lambda uid, gid: seen.append(("u", uid, gid, oncord_api.user_triggered())))
oncord_api.server_menu("TestPlugin", "s", "S", lambda gid: seen.append(("s", gid, oncord_api.user_triggered())))
assert oncord_api.menu_click("user", "TestPlugin", "u", "7", "9", wait=True)
assert oncord_api.menu_click("user", "TestPlugin", "u", "7", "0", wait=True)  # a DM: no server
assert oncord_api.menu_click("server", "TestPlugin", "s", "9", "0", wait=True)
assert seen == [("u", "7", "9", True), ("u", "7", None, True), ("s", "9", True)], seen
assert oncord_api.menu_click("user", "TestPlugin", "u", "0", "9") is None
assert oncord_api.menu_click("user", "TestPlugin", "u", "x", "9") is None
assert oncord_api.menu_click("server", "TestPlugin", "u", "9", "0") is None  # a user entry isn't a server one
assert oncord_api.menu_click("message", "TestPlugin", "u", "9", "1") is None

# through the bridge: a plugin that's off gets nothing; an unknown menu word is ignored
calls.clear()
turn_on("ContextMenuAPI")
assert click("ViewIcons", "icon", "5", "0", "server") == [] and not calls
oncord_native.REQUESTS.write_text("?ViewIcons\ticon\t5\t0\tchannel\n")
oncord_native.apply_requests()
assert not calls

# the plugins
GET_ONLY = {"ViewIcons", "BiggerStreamPreview", "CopyUserURLs", "ShowHiddenThings"}

# ViewIcons
vi = P["ViewIcons"]
turn_on("ViewIcons")
opened = []
vi.open_link = lambda link: opened.append(link) or True
vi.users.clear()
vi.guilds.clear()
vi.member_avatars.clear()
oncord_api.api = vi.api = fake(
    {
        ("GET", "/users/77/profile"): (
            200,
            {"user": {"id": "77", "username": "bob", "avatar": "abc"}, "user_profile": {"banner": "bnr"}},
        ),
        ("GET", "/guilds/5"): (200, {"id": "5", "name": "Srv", "icon": "ic", "banner": None}),
    }
)
calls.clear()
assert click("ViewIcons", "avatar", "77", "0", "user") == []
assert opened == ["https://cdn.discordapp.com/avatars/77/abc.webp?size=1024"], opened
assert click("ViewIcons", "banner", "77", "0", "user") == []
assert opened[-1] == "https://cdn.discordapp.com/banners/77/bnr.webp?size=1024", opened
vi.member_avatars["77"] = {"5": {"avatar": "sa", "banner": None}}
assert click("ViewIcons", "avatar", "77", "5", "user") == [
    "Server avatar here: https://cdn.discordapp.com/guilds/5/users/77/avatars/sa.webp?size=1024"
]
assert click("ViewIcons", "icon", "5", "0", "server") == []
assert opened[-1] == "https://cdn.discordapp.com/icons/5/ic.webp?size=1024"
assert click("ViewIcons", "banner", "5", "0", "server") == ["Srv has no banner."]
vi.open_link = lambda link: False  # no browser: the link is shown
assert click("ViewIcons", "icon", "5", "0", "server") == [
    "Icon of Srv: https://cdn.discordapp.com/icons/5/ic.webp?size=1024"
]
assert calls and all(m == "GET" and yours for m, _p, yours in calls), calls
assert [p for _m, p, _y in calls].count("/users/77/profile") == 1, "a person's profile is asked for once"

# BiggerStreamPreview
bsp = P["BiggerStreamPreview"]
turn_on("BiggerStreamPreview")
bsp.streams.clear()
bsp.open_link = lambda link: opened.append(link) or True
bsp.api = fake({("GET", "/streams/guild:5:6:77/preview"): (200, {"url": "https://media.example/p.jpg"})})
calls.clear()
assert click("BiggerStreamPreview", "preview", "77", "5", "user") == ["77 isn't streaming (as far as oncord has seen)."]
assert not calls
bsp.note({"user_id": "77", "guild_id": "5", "channel_id": "6", "self_stream": True})
assert click("BiggerStreamPreview", "preview", "77", "5", "user") == [] and opened[-1] == "https://media.example/p.jpg"
assert calls == [("GET", "/streams/guild:5:6:77/preview", True)]

# CopyUserURLs
cu = P["CopyUserURLs"]
turn_on("CopyUserURLs")
copied = []
cu.copy_text = lambda t: copied.append(t) or True
assert click("CopyUserURLs", "copy", "77", "0", "user") == ["Copied https://discord.com/users/77"] and copied == [
    "https://discord.com/users/77"
]
cu.copy_text = lambda t: False
assert click("CopyUserURLs", "copy", "77", "5", "user") == [
    "Couldn't reach the clipboard; here it is: https://discord.com/users/77"
]

# ShowHiddenThings
sh = P["ShowHiddenThings"]
turn_on("ShowHiddenThings")
sh.timeouts.clear()
sh.servers.clear()
sh.api = fake(
    {
        ("GET", "/guilds/5/members/77"): (
            200,
            {
                "user": {"id": "77", "username": "bob"},
                "nick": "Bobby",
                "joined_at": "2024-01-01T00:00:00+00:00",
                "roles": ["8"],
            },
        )
    }
)
calls.clear()
assert click("ShowHiddenThings", "modview", "77", "0", "user")[0].startswith("Open it on someone in a server")
assert not calls
out = click("ShowHiddenThings", "modview", "77", "5", "user")[0]
assert out.startswith("**Bobby** in 5") and "Roles: <@&8>" in out, out
assert calls == [("GET", "/guilds/5/members/77", True)]
sh.note_guild({"id": "5", "name": "Srv", "features": ["INVITES_DISABLED"]})
calls.clear()
assert click("ShowHiddenThings", "hidden", "5", "0", "server") == ["**Srv**\nInvites paused"]
assert not calls, "what was seen isn't asked for"
assert click("ShowHiddenThings", "hidden", "6", "0", "server") == ["Nothing hidden seen in 6."]
assert calls == [("GET", "/guilds/6", True)], "READY left this server out"

# ExpressionManager: the only one that writes, and only on the click
em = P["ExpressionManager"]
turn_on("ExpressionManager", "MessageMenuAPI")
em.download = lambda url, **k: b"GIF89a"
oncord_api.api = em.api = fake(
    {
        ("GET", "/channels/10"): (200, {"id": "10", "guild_id": "5"}),
        ("GET", "/channels/11"): (200, {"id": "11", "type": 1}),
        ("GET", "/channels/10/messages?limit=1&around=20"): (200, [{"id": "20", "content": "<:old:1> <a:new:2>"}]),
        ("GET", "/guilds/5/emojis"): (200, [{"id": "1", "name": "old"}]),
        ("POST", "/guilds/5/emojis"): (201, {"id": "3", "name": "new"}),
    }
)
calls.clear()
oncord_native.REQUESTS.write_text("?ExpressionManager\tclone\t11\t20\n")
del notes[:]
oncord_native.apply_requests()
for t in threads():
    t.join(10)
assert notes == ["That message isn't in a server."], notes
assert not any(m == "POST" for m, _p, _y in calls)
oncord_native.REQUESTS.write_text("?ExpressionManager\tclone\t10\t20\n")
oncord_native.apply_requests()
for t in threads():
    t.join(10)
assert not any(m == "POST" for m, _p, _y in calls), "it asks first"
oncord_native.REQUESTS.write_text("?ExpressionManager\tclone-yes\t10\t20\n")
del notes[:]
oncord_native.apply_requests()
for t in threads():
    t.join(10)
assert notes == ["Cloned new as <a:new:3>"], notes
posts = [c for c in calls if c[0] == "POST"]
assert posts == [("POST", "/guilds/5/emojis", True)], calls  # one, the emoji the server lacked, yours

# the read-only plugins' menu handlers never write
for name in GET_ONLY:
    path = pathlib.Path(P[name].__file__)
    body = path.read_text(encoding="utf-8")
    menus = re.findall(r"^def menu_\w+\(.*?(?=^def |^\w|\Z)", body, re.M | re.S)
    assert menus, name
    for m in menus:
        assert not re.search(r'api\("(POST|PUT|PATCH|DELETE)"', m), (name, m[:60])

# when an entry shows
# a when() is asked only on menu_update, and only flips of the entry's default reach the file
asked = []
oncord_api.user_menu("TestPlugin", "w", "W", lambda uid, gid: None, when=lambda uid: asked.append(uid) or uid == "7")
oncord_api.user_menu(
    "TestPlugin", "v", "V", lambda uid, gid: None, when=lambda uid: {"7": False}.get(uid), shown_unknown=True
)
oncord_api.user_menu("TestPlugin", "x", "X", lambda uid, gid: None, when=lambda uid: 1 / 0)  # a bug: logged
assert asked == []
flushed = []
oncord_api.hooks["menu_when_changed"] = lambda: flushed.append(1)
oncord_api.menu_update("user", "7", "8", None, "0", "x")
assert asked == ["7", "8"] and flushed == [1], (asked, flushed)
oncord_api.menu_update("user", "7")  # same answers: nothing to write
assert flushed == [1] and asked == ["7", "8", "7"]
lines = oncord_api.menu_when_lines()
assert ("TestPlugin", "w", "user", "7") in lines and ("TestPlugin", "v", "user", "7") in lines
assert not any(ln[3] == "8" for ln in lines if ln[1] in ("w", "v")) and not any(ln[1] == "x" for ln in lines), lines
oncord_api.menu_update("server", "7")  # another menu: these aren't asked
assert asked == ["7", "8", "7"]
oncord_native.hooks["menu_when_lines"] = oncord_api.menu_when_lines
oncord_native.write_when_now()
wtext = (TMP / oncord_native.WHEN_FILE).read_text(encoding="utf-8")
assert "TestPlugin\tw\tuser\t7\n" in wtext and "TestPlugin\tv\tuser\t7\n" in wtext, wtext
before = len(flushed)
# answers are kept per entry, the oldest go first
oncord_api.user_menu("TestPlugin", "w", "W", lambda uid, gid: None, when=lambda uid: True)
oncord_api.menu_update("user", *[str(10**6 + i) for i in range(oncord_api.MENU_KEEP + 10)])
got = oncord_api._answers[("user", "TestPlugin", "w")]
assert len(got) == oncord_api.MENU_KEEP and str(10**6) not in got and len(flushed) > before
for a in ("w", "v", "x"):
    oncord_api._menu.pop(("user", "TestPlugin", a))
    oncord_api._answers.pop(("user", "TestPlugin", a), None)

# messages_in: what the plugins learn from
mi = oncord_api.messages_in
msg = {"id": "20", "channel_id": "10", "content": "hi"}
assert mi("MESSAGE_CREATE", msg) == [msg] and mi("MESSAGE_UPDATE", {"id": "20", "channel_id": "10"}) == []
assert mi(data=[msg, {"x": 1}], path="/channels/10/messages") == [msg]
assert mi(data=msg, path="/channels/10/messages/20") == [msg]
assert mi(data={"items": [{"message": msg}]}, path="/channels/10/messages/pins") == [msg]
assert mi(data={"messages": [[msg]]}, path="/guilds/5/messages/search") == [msg]
assert mi(data=[msg], path="/users/@me/channels") == []


def shown(menu, plugin, action, ident):
    e = oncord_api._menu[(menu, plugin, action)]
    got = oncord_api._answers.get((menu, plugin, action), {}).get(ident)
    return e["unknown"] if got is None else got


class Req:
    def __init__(self, path, method="GET"):
        self.oncord_path, self.method = path, method


calls.clear()
# BiggerStreamPreview: only while they stream
bsp.streams.clear()
assert not shown("user", "BiggerStreamPreview", "preview", "88")
bsp.note({"user_id": "88", "channel_id": "6", "self_stream": True})
assert shown("user", "BiggerStreamPreview", "preview", "88")
bsp.on_dispatch("VOICE_STATE_UPDATE", {"user_id": "88", "channel_id": "6", "self_stream": False})
assert not shown("user", "BiggerStreamPreview", "preview", "88")
# ViewIcons: banners, shown until known to be missing
vi.users.clear()
vi.guilds.clear()
vi.member_avatars.clear()
assert shown("user", "ViewIcons", "banner", "90")
vi.on_response(Req("/users/90/profile"), {"user": {"id": "90", "username": "a"}, "user_profile": {}})
assert not shown("user", "ViewIcons", "banner", "90")
vi.on_response(Req("/users/91/profile"), {"user": {"id": "91", "username": "b"}, "user_profile": {"banner": "x"}})
assert shown("user", "ViewIcons", "banner", "91")
assert shown("server", "ViewIcons", "banner", "50")
vi.on_dispatch("GUILD_UPDATE", {"id": "50", "banner": None})
assert not shown("server", "ViewIcons", "banner", "50")
vi.on_dispatch("GUILD_UPDATE", {"id": "50", "banner": "b"})
assert shown("server", "ViewIcons", "banner", "50")
# CopyEmojiMarkdown and ImageFilename: messages seen with custom emojis / pictures
ce, imf = P["CopyEmojiMarkdown"], P["ImageFilename"]
ce.has_custom.clear()
imf.has_images.clear()
assert not shown("message", "CopyEmojiMarkdown", "copy", "30")
ce.on_dispatch("MESSAGE_CREATE", {"id": "30", "channel_id": "10", "content": "<:a:1>"})
ce.on_response(Req("/channels/10/messages"), [{"id": "31", "channel_id": "10", "content": "plain"}])
assert shown("message", "CopyEmojiMarkdown", "copy", "30") and not shown("message", "CopyEmojiMarkdown", "copy", "31")
ce.on_dispatch("MESSAGE_REACTION_ADD", {"message_id": "31", "emoji": {"id": "4", "name": "z"}})
assert shown("message", "CopyEmojiMarkdown", "copy", "31")
imf.on_response(
    Req("/channels/10/messages"),
    [
        {"id": "32", "channel_id": "10", "content": "", "attachments": [{"url": "https://cdn.example/a/cat.png"}]},
        {"id": "33", "channel_id": "10", "content": "no pictures"},
    ],
)
assert shown("message", "ImageFilename", "names", "32") and not shown("message", "ImageFilename", "names", "33")
# ExpressionManager: custom emojis the message's server doesn't have
em.message_emojis.clear()
em.server_emojis.clear()
em.on_dispatch("MESSAGE_CREATE", {"id": "40", "channel_id": "10", "guild_id": "5", "content": "<:old:1>"})
em.on_dispatch("MESSAGE_CREATE", {"id": "41", "channel_id": "11", "content": "<:old:1>"})  # a DM
assert shown("message", "ExpressionManager", "clone", "40")  # the server's emojis aren't known yet
assert not shown("message", "ExpressionManager", "clone", "41")
em.on_dispatch("GUILD_EMOJIS_UPDATE", {"guild_id": "5", "emojis": [{"id": "1"}]})
assert not shown("message", "ExpressionManager", "clone", "40")  # it has that one
em.on_dispatch("MESSAGE_REACTION_ADD", {"message_id": "40", "guild_id": "5", "emoji": {"id": "2", "name": "n"}})
assert shown("message", "ExpressionManager", "clone", "40")
assert not shown("message", "ExpressionManager", "clone", "99")  # never seen
assert not calls, "learning when an entry applies never calls Discord"

# the native half's contract
c = (ROOT / "plugins" / "context_menu_api" / "native.c").read_text(encoding="utf-8")
h = (ROOT / "preload" / "native" / "menu_entries.h").read_text(encoding="utf-8")
addr = (ROOT / "plugins" / "context_menu_api" / "native.addr.h").read_text(encoding="utf-8")
assert 'plugins/context_menu_api/native.c"' in (ROOT / "preload" / "native" / "plugins.list").read_text(
    encoding="utf-8"
)
# macOS: every hook goes through an x8 stub, and the person entry through the wrapping one
mac = addr.split("#elif NATIVE_MAC")[1]
assert all(f"[{n}]" in mac for n in ("CM_USER", "CM_ROWS", "CM_SROWS", "CM_SELECT", "CM_SBUILD", "CM_SSUB")), (
    "macOS table"
)
assert len(re.findall(r"\[CMD_\w+_SITE\]\s*=\s*\{0x[0-9a-f]+,\s*0x4,", mac)) == 4, "a site is one bl"
assert all(f"[{n}]" in mac for n in ("CM_RMENU", "CM_RPROFILE", "CM_RDEPLOY")), "macOS: the role menu"
assert "ME_AROUND_STUB(oncord_cm_rmenu_stub" in c
for n in ("rows", "srows", "sbuild", "ssub", "select", "gmenu"):
    assert f"ME_X8_STUB(oncord_cm_{n}_stub, cm_{n});" in c, n
assert "ME_AROUND_STUB(oncord_cm_user_stub" in c and "#define ME_AROUND_STUB" in h
assert "native_on(CM_NAME)" in c and "ME_USER, CM_NAME" in c and "ME_SERVER, g, 0" in c
assert P["ContextMenuAPI"].NATIVE and P["ContextMenuAPI"].NAME == "ContextMenuAPI"
# each return site: a call instruction (5 bytes e8, or 6 bytes ff 15), per OS
for os_, body in re.findall(r"#(?:el)?if NATIVE_(LINUX|WINDOWS)(.*?)(?=#elif|#endif)", addr, re.S):
    sites = re.findall(r"\[CMD_\w+\]\s*=\s*\{0x[0-9a-f]+,\s*0x([56]),", body)
    assert len(sites) >= 3, (os_, sites)

# the parser and the server row ids, compiled and run
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
static char the_path[512];
static void cr_path(char *out, size_t n, const char *file) { (void)file; snprintf(out, n, "%%s", the_path); }
static const char *kept(const char *s) { return strdup(s); }
#define LOG(...) do {} while (0)
static int native_on(const char *name) { return strcmp(name, "Off") != 0; }
%(enum)s
%(kinds)s
%(defs)s
%(when_enum)s
%(structs)s
%(slot)s
%(files)s
%(reload)s
#define CM_ID_PREFIX "oncord-"
%(our)s
static uint64_t *me_when_keys;
static size_t me_when_mask;
static char me_when_path[512];
static struct timespec me_when_mtime;
%(when)s
int main(int argc, char **argv) {
    snprintf(the_path, sizeof the_path, "%%s", argv[1]);
    me_reload();
    snprintf(me_when_path, sizeof me_when_path, "%%s", argv[2]);
    me_when_reload();
    for (size_t i = 0; i < me_n; i++)
        printf("when %%s %%s %%d%%d%%d\n", me_list[i].plugin, me_list[i].action, me_applies(&me_list[i], 7),
               me_applies(&me_list[i], 8), me_applies(&me_list[i], 0));
    printf("count user 7=%%zu 8=%%zu\n", me_count(1, 7), me_count(1, 8));
    printf("count group 7=%%zu 8=%%zu\n", me_count(ME_GROUP, 7), me_count(ME_GROUP, 8));
    for (size_t i = 0; i < me_n; i++)
        printf("%%s|%%s|%%s|%%s|%%d|%%d\n", me_list[i].plugin, me_list[i].action, me_list[i].label,
               me_list[i].icon_name ? me_list[i].icon_name : "-", me_list[i].kind, me_list[i].slot);
    const char *ids[] = {"oncord-0", "oncord-1", "oncord-2", "oncord-9", "oncord-", "oncordx1", "mark-guild-read"};
    for (size_t i = 0; i < sizeof ids / sizeof *ids; i++) {
        uint8_t t[24] = {0};
        t[0] = (uint8_t)strlen(ids[i]);
        memcpy(t + 1, ids[i], strlen(ids[i]));
        printf("%%s=%%d\n", ids[i], cm_our_slot(t));
    }
    uint8_t heap[24] = {0x19};   /* a heap id: never ours */
    printf("heap=%%d\n", cm_our_slot(heap));
    return 0;
}
"""
code = HARNESS % {
    "enum": re.search(r"^enum \{\s*ME_MESSAGE.*?;", h, re.M | re.S).group(0),
    "kinds": re.search(r"^static const char \*const ME_KIND.*?;", h, re.M).group(0),
    "defs": native_c.defines(h, "ME_MAX", "ME_SLOTS"),
    "structs": "\n".join(
        re.search(rf"^struct {n} \{{.*?\}};", h, re.M | re.S).group(0) for n in ("me_entry", "me_slot")
    )
    + "\nstatic struct me_entry me_list[ME_MAX];\nstatic size_t me_n;\nstatic char me_path[512];\nstatic struct timespec me_mtime;\n"
    + "static struct me_slot me_slots[ME_SLOTS];\nstatic int me_nslots;\n",
    "when_enum": re.search(r"^enum \{\s*ME_ALWAYS.*?;", h, re.M | re.S).group(0),
    "when": "\n".join(
        native_c.function(h, f) for f in ("me_when_key", "me_when_reload", "me_when_listed", "me_applies", "me_count")
    ),
    "slot": native_c.function(h, "me_slot"),
    "reload": native_c.function(h, "me_reload"),
    "files": native_c.FILES,
    "our": native_c.function(c, "cm_our_slot"),
}
menu_file = TMP / "menu.txt"
menu_file.write_text(
    "A\tone\tOne\tCopy\n"  # a message entry (no 5th field)
    "B\ttwo\tTwo\t\tuser\n"
    "C\tthree\tThree\t\tserver\n"
    "D\tfour\tFour\t\tchannel\n"  # a menu this build doesn't know: skipped
    "E\tfive\t\t\tuser\n"  # no label: skipped
    "A\tone\tOne again\t\tserver\n"  # the same name in another menu: its own slot
    "F\tsix\tSix\t\tuser\thide\n"  # shown only for the ids listed
    "G\tseven\tSeven\t\tuser\tshow\n"  # shown except for the ids listed
    "Off\tx\tX\t\tuser\n"  # its plugin is off
    "J\tten\tTen\t\tgroup\tshow\n"
    "H\teight\tEight\t\tuser\t\tOff\n"  # hidden while Off is on: it's off, so shown
    "I\tnine\tNine\t\tuser\tshow\tB\n"
    + f"K\tlong\t{'é' * 300}\t\tuser\n",  # over 512 bytes: still one line, no character cut
    encoding="utf-8",
)  # hidden while B is on (it is)
when_file = TMP / "when.txt"
when_file.write_text("F\tsix\tuser\t7\nG\tseven\tuser\t7\nF\tsix\tserver\t8\nG\tseven\tuser\tx\nJ\tten\tgroup\t8\n")
out = native_c.run(code, menu_file, when_file)
if out is None:
    print("(no C compiler: the parser wasn't run)")
else:
    lines = out.splitlines()
    when = [x for x in lines if x.startswith(("when ", "count "))]
    assert when == [
        "when A one 111",
        "when B two 111",
        "when C three 111",
        "when A one 111",
        "when F six 100",
        "when G seven 011",
        "when Off x 000",
        "when J ten 101",
        "when H eight 111",
        "when I nine 000",
        "when K long 111",
        "count user 7=4 8=4",
        "count group 7=1 8=0",
    ], when
    lines = [x for x in lines if x not in when]
    assert lines.pop(10) == f"K|long|{'é' * 300}|-|1|10", lines
    assert lines[:7] == [
        "A|one|One|Copy|0|0",
        "B|two|Two|-|1|1",
        "C|three|Three|-|2|2",
        "A|one|One again|-|2|3",
        "F|six|Six|-|1|4",
        "G|seven|Seven|-|1|5",
        "Off|x|X|-|1|6",
    ], lines
    assert lines[7:10] == ["J|ten|Ten|-|4|7", "H|eight|Eight|-|1|8", "I|nine|Nine|-|1|9"], lines
    ids = dict(x.split("=") for x in lines[10:])
    assert ids == {
        "oncord-0": "-1",
        "oncord-1": "-1",
        "oncord-2": "2",
        "oncord-9": "-1",
        "oncord-": "-1",
        "oncordx1": "-1",
        "mark-guild-read": "-1",
        "heap": "-1",
    }, ids
# our ids fit inline (a 24-byte text: the length byte and at most 23 more)
assert len("oncord-" + str(int(native_c.defines(h, "ME_SLOTS").split()[-1]) - 1)) <= 23
print("ContextMenuAPI ok")
