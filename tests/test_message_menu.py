# SPDX-License-Identifier: GPL-3.0-or-later
"""MessageMenuAPI: plugins' entries in the menu of a message. The proxy's half and the native half's text
contract."""

import pathlib
import re
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from helpers import FakeApi

from parity_common import ROOT, P, notes, sent, set_setting, turn_on

import oncord
import oncord_api
import oncord_native

TMP = pathlib.Path(tempfile.mkdtemp())
oncord_native.DIR = TMP
oncord_native.STATE = TMP / "native-state.txt"
oncord_native.REQUESTS = TMP / "native-requests.txt"

calls = []  # every request a plugin made: (method, path, yours?)


def fake(routes):
    return FakeApi(routes, calls, record=lambda method, path, body: (method, path, oncord_api.user_triggered()))


def click(plugin, action, cid="10", mid="20"):
    """A click as the native side reports it, through the bridge and core."""
    oncord_native.REQUESTS.write_text(f"?{plugin}\t{action}\t{cid}\t{mid}\n")
    del notes[:]
    oncord_native.apply_requests()
    for t in list(threading_threads()):
        t.join(10)
    return list(notes)


def threading_threads():
    import threading

    return [t for t in threading.enumerate() if t.name.startswith("oncord-menu-")]


# registering
entries = oncord_api.message_menu_entries()
names = {(p, a): (label, icon) for p, a, label, icon in entries}
want = {
    ("CopyEmojiMarkdown", "copy"),
    ("ImageFilename", "names"),
    ("HideMedia", "toggle"),
    ("ReplaceGoogleSearch", "search"),
    ("ViewIcons", "avatar"),
    ("JumpToTop", "top"),
}
assert want <= set(names), sorted(names)
assert not calls, "registering an entry must not call Discord"
for bad in [("Bad Name", "x"), ("P", "a\tb"), ("P", "")]:
    try:
        oncord_api.message_menu(bad[0], bad[1], "L", lambda c, m: None)
        raise AssertionError(f"accepted {bad}")
    except ValueError:
        pass
try:
    oncord_api.message_menu("P", "x", "", lambda c, m: None)
    raise AssertionError("accepted an empty label")
except ValueError:
    pass

# the entries file the native side reads: Plugin<TAB>action<TAB>label<TAB>icon
oncord_native.hooks["menu_entries"] = oncord_api.message_menu_entries
oncord_native.write_menu()
text = oncord_native.menu_path().read_text(encoding="utf-8")
assert oncord_native.menu_path().parent == TMP
assert "CopyEmojiMarkdown\tcopy\tCopy Emoji Codes\tCopy\n" in text, text
assert all(len(line.split("\t")) == 4 for line in text.splitlines()), text
oncord_api.message_menu("TestPlugin", "tab", "Has\ta tab", lambda c, m: None)
oncord_native.write_menu()
assert "TestPlugin\ttab\tHas a tab\t\n" in oncord_native.menu_path().read_text(encoding="utf-8")

# clicks
seen = []
oncord_api.message_menu(
    "TestPlugin", "echo", "Echo", lambda c, m: seen.append((c, m, oncord_api.user_triggered())) or f"{c}/{m}"
)
t = oncord_api.message_menu_click("TestPlugin", "echo", "10", "20", wait=True)
assert t is not None and seen == [("10", "20", True)], seen  # yours: user_action
assert notes[-1] == "10/20"
assert oncord_api.message_menu_click("TestPlugin", "nope", "10", "20") is None
assert oncord_api.message_menu_click("TestPlugin", "echo", "10", "x") is None
assert oncord_api.message_menu_click("TestPlugin", "echo", "0", "20") is None
oncord_api.message_menu("TestPlugin", "boom", "Boom", lambda c, m: 1 / 0)
oncord_api.message_menu_click("TestPlugin", "boom", "1", "2", wait=True)  # logged, not raised

# through the bridge: only plugins that are on, only well formed lines
oncord_native.hooks["menu_click"] = oncord.menu_click
pl = P["CopyEmojiMarkdown"]
msg = {"id": "20", "channel_id": "10", "content": "<:blob:111> <a:dance~1:222>"}
oncord_api.api = pl.api = fake({("GET", "/channels/10/messages?limit=1&around=20"): (200, [msg])})
copied = []
pl.copy_text = lambda text: copied.append(text) or True
turn_on()  # everything off
assert click("CopyEmojiMarkdown", "copy") == [] and not calls and not copied
turn_on("CopyEmojiMarkdown")
oncord_native.REQUESTS.write_text("?CopyEmojiMarkdown\tcopy\t10\n?CopyEmojiMarkdown\tcopy\tx\t20\n")
oncord_native.apply_requests()
for th in threading_threads():
    th.join(10)
assert not calls, calls
out = click("CopyEmojiMarkdown", "copy")
assert copied == ["<:blob:111> <a:dance:222>"], copied
assert out == ["Copied `<:blob:111>` `<a:dance:222>`"], out
assert calls == [("GET", "/channels/10/messages?limit=1&around=20", True)], calls
pl.copy_text = lambda text: False
assert "Couldn't reach the clipboard" in click("CopyEmojiMarkdown", "copy")[0]
oncord_api.api = pl.api = fake({})
assert click("CopyEmojiMarkdown", "copy") == ["Couldn't read that message."]
oncord_api.api = pl.api = fake(
    {("GET", "/channels/10/messages?limit=1&around=20"): (200, [{"id": "20", "content": "plain"}])}
)
assert click("CopyEmojiMarkdown", "copy") == ["That message has no custom emojis."]

# ImageFilename: the names, shown
pl = P["ImageFilename"]
turn_on("ImageFilename")
oncord_api.api = pl.api = fake(
    {
        ("GET", "/channels/10/messages?limit=1&around=20"): (
            200,
            [
                {
                    "id": "20",
                    "attachments": [
                        {"url": "https://cdn.discordapp.com/attachments/1/2/cat.png", "content_type": "image/png"}
                    ],
                }
            ],
        )
    }
)
assert click("ImageFilename", "names") == ["cat.png"]

# HideMedia: hides, then shows; the server id comes from the channel
pl = P["HideMedia"]
turn_on("HideMedia")
del calls[:], sent[:]
media = {"id": "20", "channel_id": "10", "content": "x", "attachments": [{"id": "1", "url": "u"}]}
oncord_api.api = pl.api = fake(
    {
        ("GET", "/channels/10/messages?limit=1&around=20"): (200, [media]),
        ("GET", "/channels/10"): (200, {"id": "10", "guild_id": "5", "type": 0}),
    }
)
pl.seen.clear()
assert click("HideMedia", "toggle") == []  # quiet: the message changes in front of you
assert "20" in pl.hidden()
ev, data = sent[-1]
assert ev == "MESSAGE_UPDATE" and data["attachments"] == [] and data["guild_id"] == "5", sent[-1]
assert click("HideMedia", "toggle") == [] and "20" not in pl.hidden()
assert sent[-1][1]["attachments"], sent[-1]
assert all(m == "GET" and yours for m, _p, yours in calls), calls
oncord_api.api = pl.api = fake(
    {("GET", "/channels/10/messages?limit=1&around=21"): (200, [{"id": "21", "content": "x"}])}
)
assert click("HideMedia", "toggle", mid="21") == ["That message has no attachments, embeds or stickers."]

# ReplaceGoogleSearch: the chosen engine (Google at first) opens in the browser
pl = P["ReplaceGoogleSearch"]
turn_on("ReplaceGoogleSearch")
oncord_api.api = pl.api = fake(
    {("GET", "/channels/10/messages?limit=1&around=20"): (200, [{"id": "20", "content": "hello world"}])}
)
opened = []
pl.open_link = lambda url: opened.append(url) or True
assert click("ReplaceGoogleSearch", "search") == [] and opened == ["https://www.google.com/search?q=hello%20world"], (
    opened
)
del opened[:]
set_setting("ReplaceGoogleSearch", "replacementEngine", "DuckDuckGo")
assert click("ReplaceGoogleSearch", "search") == [] and opened == ["https://duckduckgo.com/?q=hello%20world"], opened
pl.open_link = lambda url: False
assert click("ReplaceGoogleSearch", "search") == ["Couldn't open your browser."]
oncord_api.api = pl.api = fake(
    {("GET", "/channels/10/messages?limit=1&around=20"): (200, [{"id": "20", "content": ""}])}
)
assert click("ReplaceGoogleSearch", "search") == ["Nothing to look up: the message is only pictures or embeds."]

# ViewIcons: the author's avatar opens
pl = P["ViewIcons"]
turn_on("ViewIcons")
oncord_api.api = pl.api = fake(
    {
        ("GET", "/channels/10/messages?limit=1&around=20"): (
            200,
            [{"id": "20", "author": {"id": "77", "username": "bob", "avatar": "abc"}}],
        )
    }
)
opened = []
pl.open_link = lambda url: opened.append(url) or True
assert click("ViewIcons", "avatar") == [] and opened == ["https://cdn.discordapp.com/avatars/77/abc.webp?size=1024"], (
    opened
)
pl.open_link = lambda url: False
assert click("ViewIcons", "avatar")[0].startswith("**bob**\nAvatar: https://cdn.discordapp.com/avatars/77/abc.webp")

# JumpToTop: the first message's link, copied
pl = P["JumpToTop"]
turn_on("JumpToTop")
pl.guild_of.clear()
oncord_api.api = pl.api = fake(
    {
        ("GET", "/channels/10"): (200, {"id": "10", "guild_id": "5", "type": 0}),
        ("GET", "/channels/10/messages?after=0&limit=1"): (200, [{"id": "11"}]),
    }
)
copied = []
pl.copy_text = lambda text: copied.append(text) or True
assert click("JumpToTop", "top") == ["Copied the link to this channel's first message."]
assert copied == ["https://discord.com/channels/5/10/11"], copied

# the native half's contract
c = (ROOT / "plugins" / "message_menu_api" / "native.c").read_text(encoding="utf-8")
h = (ROOT / "preload" / "native" / "menu_entries.h").read_text(encoding="utf-8")
# the click lines, exactly what oncord_native.apply_requests reads
assert re.search(r'fprintf\(f, "\?%s\\t%s\\t%llu\\t%llu\\n"', h), "click line format changed"
assert re.search(r'fprintf\(f, "\?%s\\t%s\\t%llu\\t%llu\\t%s\\n"', h), "user/server click line format changed"
assert '"native-message-menu.txt"' in h and oncord_native.MENU_FILE == "native-message-menu.txt"
assert "native_on(gate)" in h and "native_on(e->plugin)" in h and "native_on(d->plugin)" in h
kinds = re.search(r"ME_KIND\[ME_KINDS\] = \{(.*?)\}", h, re.S).group(1)
assert tuple(re.findall(r'"(\w+)"', kinds)) == oncord_api.MENUS
assert "ME_MESSAGE, MM_NAME" in c
addr = (ROOT / "plugins" / "message_menu_api" / "native.addr.h").read_text(encoding="utf-8")
# macOS arm64: the same eight functions, the layouts pinned whole, and the sret calls and stubs (out in x8)
sys.path.insert(0, str(ROOT / "tests"))
import check_native

mm = check_native.native_plugins()["message_menu_api"]
assert set(mm["os"]) == {"linux", "windows", "mac"}, mm["os"].keys()
mac = mm["os"]["mac"]["2.0.101989"]
assert set(mac["fn"]) == set(mm["os"]["linux"]["2.0.101989"]["fn"]) and set(mac["start"]) == {"MM_BUILD"}
assert all(mac["fn"][k][1] > 0x40 for k in ("MM_CORE", "MM_FLATTEN", "MM_SUBNEW")), "layouts checked whole"
assert "oncord_mm_build_stub" in c and "MM_DETOUR" in c and "oncord_mm_orig = (void *)mm_orig_build" in c
assert h.count("CALL_OUT(f->") == 6 and "f->props(" not in h and "f->with_id(" not in h
assert "ME_X8_STUB(oncord_me_sub_stub, oncord_me_sub_build)" in h and "ME_SUB_CALL" in h
print("MessageMenuAPI ok")
