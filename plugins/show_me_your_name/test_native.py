# SPDX-License-Identifier: GPL-3.0-or-later
"""ShowMeYourName's native.c: which names show, and how chat_rows.h puts the first one in."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import CC, KEEP, NATIVE, defines, function, run  # noqa: E402

SRC = (pathlib.Path(__file__).resolve().parent / "native.c").read_text(encoding="utf-8")
CR = (NATIVE / "chat_rows.h").read_text(encoding="utf-8")
START = (
    KEEP
    + r"""
#include <stdio.h>
#include <stdlib.h>
#define CR_NAME_MAX 200
"""
)
PICK = (
    START
    + r"""
#define SMYN "ShowMeYourName"
static const char *mode, *friends;
static int display;
static const char *native_setting(const char *p, const char *k, const char *t) {
    (void)p, (void)t;
    return !strcmp(k, "mode") ? mode : friends;
}
static int native_setting_on(const char *p, const char *k, int d) { (void)p, (void)k, (void)d; return display; }
PLUGIN
int main(int argc, char **argv) {
    (void)argc;
    mode = argv[1], friends = argv[2], display = atoi(argv[3]);
    char *part[2 * SMYN_PARTS];
    smyn_split(argv[4], part);
    struct smyn_names n;
    if (!smyn_pick(part, argv[5], &n)) printf("left\n");
    else printf("%s|%s\n", n.first, n.second ? n.second : "");
    return 0;
}
"""
)
SWAP = (
    START
    + r"""
#define RUST_ALLOC 0
#define fits(b, what) can_alloc
#define at(what) ((void *)rust_alloc)
typedef void *(*alloc_fn)(size_t size, size_t align);
static int can_alloc = 1;
static void *rust_alloc(size_t size, size_t align) { return size % align ? NULL : malloc(size); }
static int mem_read(void *to, const void *from, size_t n) { return from ? memcpy(to, from, n) != NULL : 0; }
static void cr_smol(uint8_t out[24], const char *s) { memset(out, 0, 24); out[0] = (uint8_t)strlen(s); memcpy(out + 1, s, strlen(s)); }
PLUGIN
static const char *want;
static int shown;
static const char *first(uint64_t id, const char *name, size_t n) { (void)id, (void)name, (void)n; return want; }
static void told(int in) { shown = in; }
static uint64_t *arc_of(const char *s, uint64_t count) {
    uint64_t *a = calloc(1, 16 + strlen(s) + 8);
    a[0] = count, a[1] = 1;
    memcpy(a + 2, s, strlen(s));
    return a;
}
/* a node with one child: a node, or the box that draws `name` */
static uint64_t *node_of(uint32_t kind, void *data) {
    uint64_t *n = calloc(1, 0x200);
    n[0] = n[1] = 1;
    n[CR_N_CHILD / 8] = 0xabcd00000000 | kind, n[CR_N_CHILD / 8 + 1] = (uint64_t)(uintptr_t)data, n[CR_N_CHILDREN / 8] = 1;
    return n;
}
int main(void) {
    uint64_t *drawn, *longer = arc_of("a name of more than 23 letters", 3);
    cr_first_name = first, cr_first_shown = told;
    for (int i = 0; i < 6; i++) {
        const char *name = i == 1 ? "a name of more than 23 letters" : "Bobby";
        uint64_t *arc = arc_of(name, 2), *box = calloc(1, 0x168);
        void *a1 = arc, *a2 = (void *)strlen(name);
        drawn = calloc(1, 0x68);
        drawn[0] = i == 3 ? 2 : 1;                       /* 3: someone else has it too */
        cr_smol((uint8_t *)drawn + CR_D_NAME, i == 2 ? "Other" : i == 1 ? "" : name);   /* 2: it draws something else */
        if (i == 1) {
            uint64_t *smol = drawn + CR_D_NAME / 8;
            smol[0] = 0x19, smol[1] = (uint64_t)(uintptr_t)longer, smol[2] = strlen(name);
        }
        box[CR_B_DRAWN / 8] = (uint64_t)(uintptr_t)drawn;
        void *node = i < 4 ? node_of(0, node_of(10, box)) : NULL;   /* 4, 5: a name without a font */
        can_alloc = i != 5;
        want = "bob", shown = -1;
        cr_swap_name(7, &a1, &a2, node);
        const uint8_t *smol = (const uint8_t *)drawn + CR_D_NAME;
        printf("%d %.*s", shown, (int)(smol[0] < 24 ? smol[0] : 0), smol + 1);
        printf(" %.*s %d %d\n", (int)(size_t)a2, (char *)a1 + 16, (int)*(uint64_t *)a1, (int)arc[0]);
    }
    printf("%d\n", (int)longer[0]);
    want = NULL, shown = -1;
    void *a1 = arc_of("Bobby", 1), *was = a1, *a2 = (void *)5;
    cr_swap_name(7, &a1, &a2, NULL);
    printf("%d %d\n", shown, a1 == was);
    return 0;
}
"""
)


def pick(shown, line, mode="user-nick", friends="dms", display=0):
    fns = ("smyn_low", "smyn_same", "smyn_is", "smyn_split", "smyn_pick")
    code = "\n".join(
        [SRC[SRC.index("enum smyn_part {") : SRC.index("static struct cr_table")], *(function(SRC, f) for f in fns)]
    )
    return run(PICK.replace("PLUGIN", code), mode, friends, str(display), "\x1f".join(line), shown).strip()


def test_names():
    if not CC:
        return
    bob = ("bob1987", "Bob", "", "")
    assert pick("Bobby", bob) == "bob1987|Bobby"
    assert pick("Bobby", bob, "nick-user") == "Bobby|bob1987"
    assert pick("Bobby", bob, "user") == "bob1987|" and pick("Bobby", bob, "nick") == "Bobby|"
    assert pick("Bob", bob) == "bob1987|Bob", "no nickname that Phoenix knows: the display name"
    assert pick("BOB1987", bob) == "BOB1987|", "never the same name twice"
    for nick in ("bob", "Bob"):
        assert pick("Bobby", ("bob", nick, "", ""), "nick-user") == "Bobby|bob"
        assert pick(nick, ("bob", nick, "", ""), "nick-user") == nick + "|"
    assert pick("Bobby", bob, display=1) == "Bob|Bobby" and pick("Bob", bob, display=1) == "Bob|"
    assert pick("al", ("al", "", "", ""), display=1) == "al|"
    pal = ("bob1987", "Bob", "Pal", "")
    assert pick("Bobby", pal) == "bob1987|Bobby" and pick("Bob", (*pal[:3], "1")) == "bob1987|Pal"
    assert pick("Bobby", pal, friends="always") == "bob1987|Pal"
    assert pick("Bobby", pal, friends="fallback") == "bob1987|Bobby"
    assert pick("Bob", pal, friends="fallback") == "bob1987|Pal"
    assert pick("Orqz", ("", "", "", "", "bob1987", "Bob", "", "")) == "left", "your own"


def test_swap():
    if not CC:
        return
    code = "\n".join(
        [
            defines(CR, "CR_N_CHILD", "CR_N_CHILDREN", "CR_B_DRAWN", "CR_D_NAME"),
            *(function(CR, f) for f in ("cr_u64", "cr_let_go", "cr_rename")),
            CR[CR.index("static const char *(*cr_first_name)") : CR.index("static void cr_swap_name(")],
            function(CR, "cr_swap_name"),
        ]
    )
    out = run(SWAP.replace("PLUGIN", code)).splitlines()
    long = "a name of more than 23 letters"
    assert out == [
        "1 bob Bobby 2 2",  # in the node; the name itself stays, as only the node is shown
        f"1 bob {long} 2 2",
        "0 Other Bobby 2 2",
        "0 Bobby Bobby 2 2",
        "1 Bobby bob 1 1",  # a new name, and the old one let go
        "0 Bobby Bobby 2 2",
        "2",
        "-1 1",
    ], out


if __name__ == "__main__":
    test_names()
    test_swap()
    print("ShowMeYourName native ok")
