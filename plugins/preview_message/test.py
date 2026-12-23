# SPDX-License-Identifier: GPL-3.0-or-later
"""PreviewMessage: the local message, and native.c's reading of the message box with a stand-in for Phoenix."""

import pathlib
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import CC, function, struct

from parity_common import P, turn_on

HERE = pathlib.Path(__file__).resolve().parent
SRC = (HERE / "native.c").read_text(encoding="utf-8")
DRAFT = (HERE.parents[1] / "preload" / "native" / "draft.h").read_text(encoding="utf-8")
TEXT = "**hi** <@5> <@5> <@&77>\n> 100% \u2028\U0001f604\ttab"

HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define NATIVE_WINDOWS 0
struct native_build { int x; };
static const char *requests_path;
static uint8_t map[64], *entity;
static void *vt[4];
static uint32_t asked[2];
struct two { void *p[2]; };
static struct two read_it(void *m, uint32_t a, uint32_t b) {
    asked[0] = a, asked[1] = b;
    struct two r = {{m == map + 0x28 ? entity : NULL, vt}};
    return r;
}
#define NATIVE_AT(b, i) ((void *)read_it)
#define NATIVE_DATA(b, i) ((const void *)((i) == 1 ? "RichTextState---" : "\0\0\0\0"))
static size_t composer_offset(const uint8_t *i) { (void)i; return 0x10; }
static uint8_t is[16];
static void cp_type_of(uintptr_t fn, uint8_t out[16], const void *self) { (void)fn; (void)self; memcpy(out, is, 16); }
PARTS
int main(int argc, char **argv) {
    (void)argc;
    requests_path = argv[1];
    const char *text = argv[2];
    static uint8_t state[0x80], pane[0x40];
    uint32_t id[2] = {7, 9};
    size_t n = strlen(text), len = 0;
    memcpy(pane + 0x10, id, 8);
    memcpy(state + 0x38, &text, 8), memcpy(state + 0x40, &n, 8);
    struct draft_rows r = {NULL, 0, 1, 2};
    entity = state;
    printf("%d", draft_text(&r, map, pane, &len) != NULL);        /* another type */
    memcpy(is, "RichTextState---", 16);
    const char *t = draft_text(&r, map, pane, &len);
    printf(" %d %u.%u", t == text && len == n, asked[0], asked[1]);
    printf(" %d%d%d", pmsg_has_text("", 0), pmsg_has_text(" \n\t", 3), pmsg_has_text(" a", 2));
    n = DR_LONGEST + 1, memcpy(state + 0x40, &n, 8);
    printf(" %d", draft_text(&r, map, pane, &len) != NULL);
    entity = NULL;
    printf(" %d", draft_text(&r, map, pane, &len) != NULL);        /* gone */
    printf(" %d\n", pmsg_ask(400000000000000001, text, strlen(text)));
    return 0;
}
"""


def native_request(text):
    parts = "\n".join(re.findall(r"^#define DR_.*", DRAFT, re.M)) + "\n" + struct(DRAFT, "draft_rows") + "\n"
    parts += "\n".join(function(DRAFT, n) for n in ("draft_entity", "draft_text")) + "\n"
    parts += "\n".join(function(SRC, n) for n in ("pmsg_has_text", "pmsg_ask"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        c, exe, out = (pathlib.Path(d) / n for n in ("t.c", "t", "requests"))
        c.write_text(HARNESS.replace("PARTS", parts), encoding="utf-8")
        subprocess.run([CC, "-w", "-o", str(exe), str(c)], check=True)
        said = subprocess.run([str(exe), str(out), text], check=True, capture_output=True, text=True).stdout
        assert said == "0 1 7.9 001 0 0 1\n", said
        return out.read_text(encoding="ascii")


def test_native():
    if not CC or sys.platform == "win32":
        print("skipped: no C compiler")
        return
    line = native_request(TEXT)
    assert line.count("\n") == 1 and len(line.splitlines()) == 1 and line.startswith("!PreviewMessage\tshow 4000")
    shown = click(line.rstrip("\n").split("\t", 1)[1])
    assert shown[0]["content"] == TEXT


def click(args):
    p, shown = P["PreviewMessage"], []
    before, p.send_event = p.send_event, lambda event, data: shown.append(data) if event == "MESSAGE_CREATE" else None
    try:
        p.on_command(args)
    finally:
        p.send_event = before
    return shown


def test_preview():
    import account
    import discord_users
    import local_only
    import oncord_guilds

    turn_on("PreviewMessage")
    account.on_ready({"user": {"id": "1", "username": "mika", "avatar": None}})
    discord_users.learn({"id": "5", "username": "suki", "avatar": None})
    oncord_guilds.on_dispatch("CHANNEL_CREATE", {"id": "30", "guild_id": "20", "type": 0, "name": "lounge"})
    (m,) = click("show 30 %2a%2ahi%2a%2a%20%3c%405%3e%20%3c%406%3e%20%3c%40%2677%3e%20%20")
    assert m["content"] == "**hi** <@5> <@6> <@&77>"
    assert (m["channel_id"], m["guild_id"], m["author"]["id"], m["flags"]) == ("30", "20", "1", 64)
    assert [u["id"] for u in m["mentions"]] == ["5"] and m["mention_roles"] == ["77"]
    assert local_only.is_ours(m["id"]), "what is done with it stays on this PC"
    assert "guild_id" not in click("show 31 hey")[0], "a DM"
    for bad in ("", None, "show", "show x hey", "show 30 %20%0a", "hide 30 hey"):
        assert click(bad) == [], bad


if __name__ == "__main__":
    test_preview()
    test_native()
    print("PreviewMessage ok")
