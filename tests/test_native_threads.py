# SPDX-License-Identifier: GPL-3.0-or-later
"""Native code that several of Phoenix's threads share: PlatformIndicators' devices, a header's labels
(chat_rows.h) and mem_read. Run again with the sanitizers where the compiler has them."""

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from native_c import CC, CORE, FILES, KEEP, LOCK, NATIVE, ROOT, function, run

if sys.platform != "linux" or not CC:
    print("native threads: Linux with a C compiler only, skipped")
    sys.exit(0)

START = r"""
#include <pthread.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#define LOG(...) do {} while (0)
#define THREADS 4
static long bad;
static void wrong(int is) { if (is) __atomic_add_fetch(&bad, 1, __ATOMIC_RELAXED); }
"""
MAIN = r"""
int main(int argc, char **argv) {
    pthread_t t[THREADS];
    start(argc > 1 ? argv[1] : "");
    for (size_t i = 0; i < THREADS; i++) pthread_create(&t[i], NULL, thread, (void *)(i + 1));
    for (size_t i = 0; i < THREADS; i++) pthread_join(t[i], NULL);
    printf("%ld wrong\n", bad);
    return 0;
}
"""


def check(name, code):
    for sanitizer in (None, "address", "thread"):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            out = run(START + code + MAIN, pathlib.Path(d) / "file.txt", sanitizer=sanitizer)
        if out is None:
            print(f"{name}: no {sanitizer} sanitizer here, skipped")
        else:
            assert out == "0 wrong\n", (name, sanitizer, out)
    print(name, "ok")


# PlatformIndicators: the file is replaced while names ask for their user's devices
src = (ROOT / "plugins" / "platform_indicators" / "native.c").read_text(encoding="utf-8")
devices = src[src.index("struct devices {") : src.index("static int platforms_on(void)")]
check(
    "devices",
    FILES
    + r"""
static char platforms_path[512];
enum { DESKTOP, MOBILE, WEB, EMBEDDED, NDEVICES };
static const char *const DEVICE_NAME[NDEVICES] = {"desktop", "mobile", "web", "embedded"};
enum { PLACE_LIST, PLACE_BADGES, PLACE_MESSAGES, NPLACES };
static unsigned gen;   // even: only the list's switch is on, odd: only the badges'
static unsigned state_gen(void) { return __atomic_load_n(&gen, __ATOMIC_RELAXED); }
static __thread unsigned mine;   // a real thread keeps to one state while it draws
static const char *native_setting(const char *plugin, const char *key, const char *type) {
    (void)plugin; (void)type;
    return *key == (mine % 2 ? 'b' : 'l') ? "1" : "0";
}
"""
    + devices
    + function(src, "place_on").replace("state_gen()", "(mine = state_gen())")
    + r"""
#define USERS 500
static void replace_file(int k) {   // everyone online on the desktop, or idle on a phone
    char tmp[600];
    snprintf(tmp, sizeof tmp, "%s.tmp", platforms_path);
    FILE *f = fopen(tmp, "w");
    for (int id = 1; id <= USERS; id++) fprintf(f, "%d\t%s\n", id, k % 2 ? "desktop:online" : "web:dnd mobile:idle");
    fclose(f);
    rename(tmp, platforms_path);
}
static void start(const char *path) {
    snprintf(platforms_path, sizeof platforms_path, "%s", path);
    replace_file(0);
}
static void *thread(void *no) {
    if (no == (void *)1) {
        for (int k = 1; k <= 200; k++) {
            replace_file(k);
            usleep(100);
        }
        return NULL;
    }
    for (int i = 0; i < 4000; i++) {
        struct devices d = devices_for((uint64_t)(i % USERS) + 1), none = devices_for(USERS + 1);
        int desktop = d.rgba[DESKTOP] == 0x23a55aff && !d.rgba[MOBILE] && !d.rgba[WEB];
        int phone = d.rgba[MOBILE] == 0xf0b232ff && d.rgba[WEB] == 0xf23f43ff && !d.rgba[DESKTOP];
        wrong(!desktop && !phone);
        wrong(d.rgba[EMBEDDED] || none.rgba[DESKTOP] || none.rgba[MOBILE]);
        if (i % 8 == 0) __atomic_add_fetch(&gen, 1, __ATOMIC_RELAXED);   // the switches were changed
        int list = place_on(PLACE_LIST);
        wrong(list != !(mine % 2));
        int badges = place_on(PLACE_BADGES);
        wrong(badges != (int)(mine % 2));
    }
    return NULL;
}
""",
)

# chat_rows.h: each thread builds headers of its own; a label may only land in its own message's header
rows = (NATIVE / "chat_rows.h").read_text(encoding="utf-8")
hooks = rows[rows.index("typedef int (*cr_name_fn)") : rows.index("// Hook the name producer (function i_name")]
line = "\n".join(ln for ln in rows.splitlines() if ln.startswith(("#define CR_S_", "#define CR_LABEL_GAP")))
row = rows[rows.index("static void cr_put(") : rows.index("// Hooks with many arguments")]
args = rows[rows.index("#define CR_ARGS") : rows.index("// Names in message headers")]
check(
    "header labels",
    KEEP
    + line
    + r"""
struct node { uint64_t message; uint8_t style[0x280]; int kids; struct node *kid[4]; };
static __thread struct node pool[8];
static __thread int npool;
static void *new_node(void) { struct node *n = &pool[npool++]; memset(n, 0, sizeof *n); return n; }
static void *(*cr_node_new)(void) = new_node;
static uint8_t *style(void **node) { return ((struct node *)*node)->style; }
static uint8_t *(*cr_node_style)(void **node) = style;
static void *cr_text_node(const char *text, uint32_t rgba) { (void)text; (void)rgba; return new_node(); }
static void *cr_add(void *node, void *child) { struct node *n = node; n->kid[n->kids++ & 3] = child; return n; }
static void cr_hsla(uint32_t rgba, float out[4]) { (void)rgba; memset(out, 0, 16); }
"""
    + row
    + args
    + hooks
    + r"""
static void *producer(CR_PARAMS) { (void)a13; usleep(a0 ? 1 : 0); return new_node(); }
static void *line_builder(void *metrics, void *lead, void *name, void **extras) {
    (void)metrics; (void)lead; (void)name;
    return extras[0];
}
static void *label(void *line, uint64_t message) {
    struct node *n = new_node();
    n->message = message;
    return cr_after_name(line, n);
}
static void start(const char *path) {
    (void)path;
    cr_orig_name = producer;
    cr_orig_line[0] = cr_orig_line[1] = line_builder;
    cr_label_cbs[cr_nlabel++] = label;
    cr_icon_cbs[cr_nicon++] = label;
}
static void *thread(void *no) {
    for (uint64_t i = 0; i < 2000; i++) {
        uint64_t id = (uint64_t)(uintptr_t)no * 10000 + i;
        uint32_t none = 0;
        void *extras[4] = {0};
        npool = 0;
        void *name = cr_name_hook((void *)(uintptr_t)id, 0, 0, &none, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
        const struct node *r = cr_line_hook0(NULL, NULL, name, extras);
        // the text strut, the icon, the label
        wrong(!r || r->kids != 3 || r->kid[1]->message != id || r->kid[2]->message != id);
    }
    return NULL;
}
""",
)

# mem_read: each thread gets the bytes it asked for, or none
image = (CORE / "image.c").read_text(encoding="utf-8")
image = image[image.index("#else\n") :]
check(
    "mem_read",
    LOCK
    + function(image, "mem_read")
    + r"""
static void start(const char *path) { (void)path; }
static void *thread(void *no) {
    uint8_t mine[512], got[512];
    memset(mine, (int)(uintptr_t)no, sizeof mine);
    for (size_t i = 0; i < 5000; i++) {
        size_t n = i % sizeof mine + 1;
        memset(got, 0, sizeof got);
        wrong(!mem_read(got, mine, n) || memcmp(got, mine, n));
        wrong(mem_read(got, (void *)16, n));
    }
    return NULL;
}
""",
)
