# SPDX-License-Identifier: GPL-3.0-or-later
"""NoServerTags on the line above a reply and in a message's header (chat_rows.h: cr_reply_hook, cr_head_before)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, function, run

from parity_common import ME, P, dispatch, turn_on

HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CR_MAX_CALLBACKS 4
#define CR_NAME_MAX 200
struct cr_table { const char *me; };
static int on;
static int native_on(const char *name) { return on && !strcmp(name, "NoServerTags"); }
static void cr_reload(struct cr_table *t) { (void)t; }
static const char *cr_opt(struct cr_table *t, const char *key) { return strcmp(key, "me") ? NULL : t->me; }
static int mem_read(void *to, const void *from, size_t n) { return memcpy(to, from, n) != NULL; }
static struct cr_table table, *nst_table = &table;
%(hook)s
%(hide)s
static uint8_t preview[0x318], before[0x318];
static void *builder(CR_PARAMS) {
    uint64_t tag;
    memcpy(&tag, (uint8_t *)a1 + 0x270, 8);
    printf("%%s", tag == ~0ull ? "none" : "tag");
    for (size_t i = 0; i < sizeof preview; i++)   /* nothing else may change */
        if ((i < 0x270 || i >= 0x278) && preview[i] != before[i]) printf(" changed %%zx", i);
    return a13;
}
static void *after(void *node, uint64_t message) { printf(" %%u", (unsigned)message); return node; }
static void show(uint64_t known, uint64_t author) {
    for (size_t i = 0; i < sizeof preview; i++) preview[i] = (uint8_t)(i * 7);
    memcpy(preview, &known, 8);
    memcpy(preview + 8, &author, 8);
    memcpy(before, preview, sizeof preview);
    void *r = cr_reply_hook(0, preview, (void *)5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, before);
    printf("%%s%%s\n", r == before ? "" : " lost", memcmp(before, preview, sizeof preview) ? " not put back" : "");
}
/* The header: a row, the message it points at, and that one's author */
static uint64_t row[0x101], message[0x40], person[8];
static int asked;
static int count(uint64_t author) { asked++; return nst_hide(author); }
static void *header(CR_PARAMS) {
    printf("%%s", row[0xf0] == ~0ull ? "none" : "tag");
    return a13;
}
static void head(uint64_t tag, void *stored, uint64_t author) {
    row[0xf0] = tag, row[0xfc] = (uint64_t)(uintptr_t)stored;
    message[0x3c] = (uint64_t)(uintptr_t)person, person[7] = author, asked = 0;
    void *r = cr_head_hook(0, row, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, before);
    printf(" %%d%%s%%s\n", asked, r == before ? "" : " lost", row[0xf0] == tag ? "" : " not put back");
}
int main(void) {
    cr_orig_reply = builder;
    cr_reply_cbs[cr_nreply++] = after;
    show(1, 7);            /* no NoServerTags in this Phoenix */
    cr_no_tag = nst_hide;
    show(1, 7);            /* switched off */
    on = 1;
    show(1, 7);            /* you aren't known yet */
    table.me = "8";
    show(1, 7);
    show(1, 8);            /* yours */
    show(0, 8);            /* an author without an id: what is there is no id */
    oncord_cr_orig_head = header;
    cr_no_tag = count;
    head(4, message, 7);
    head(4, message, 8);   /* yours */
    head(4, NULL, 0);      /* unknown */
    head(~0ull, message, 7);   /* no tag: nobody is asked, that's most messages */
    on = 0;
    head(4, message, 7);
    return 0;
}
"""


def test_hook():
    cr = (NATIVE / "chat_rows.h").read_text(encoding="utf-8")
    args = cr[cr.index("#define CR_PARAMS") : cr.index("typedef int (*cr_name_fn)")]
    hook = cr[cr.index("typedef void *(*cr_reply_fn)") : cr.index("static int cr_hook_previews")]
    head = cr[cr.index("#define CR_H_TAG") : cr.index("__attribute__((unused)) static int cr_hook_head")]
    plugin = (ROOT / "plugins/no_server_tags/native.c").read_text(encoding="utf-8")
    out = run(HARNESS % {"hook": args + hook + head, "hide": function(plugin, "nst_hide")}).splitlines()
    assert out[:6] == ["tag 5", "tag 5", "none 5", "none 5", "tag 5", "none 5"], out
    assert out[6:] == ["none 2", "tag 2", "none 1", "none 0", "tag 1"], out


def test_same_place():
    """Both plugins hook the same function, whichever comes first."""
    plugins = check_native.native_plugins()
    mine, theirs = plugins["no_server_tags"], plugins["reply_timestamp"]
    assert set(mine["os"]) == {"linux", "windows", "mac"}
    for system, builds in mine["os"].items():
        for version, t in builds.items():
            other = theirs["os"][system][version]
            for kind in ("fn", "start"):
                assert t[kind]["NST_REPLY"] == other[kind]["RT_REPLY"], (system, version)


def test_who_you_are():
    p = P["NoServerTags"]
    turn_on("NoServerTags")
    p.FILE.path.unlink(missing_ok=True)
    p.FILE.options.clear()
    dispatch("READY", {"user": {"id": ME}})
    assert p.FILE.path.read_text(encoding="utf-8") == f"@me\t{ME}\n"
    p.FILE.path.unlink()
    p.FILE.options.clear()
    p.on_switch(True)
    assert p.FILE.path.read_text(encoding="utf-8") == f"@me\t{ME}\n"


if __name__ == "__main__":
    test_hook()
    test_same_place()
    test_who_you_are()
    print("reply tag ok")
