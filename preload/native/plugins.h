// SPDX-License-Identifier: GPL-3.0-or-later
// Native plugins: plugins/<plugin>/native.c and native.addr.h, listed in plugins.list. Adding one:
// docs/native-plugins.md.

// A plugin runs only if it has a table for the running build and every function, data entry and
// patch in it has the expected bytes, checked before any hook goes in.

#if defined(ONCORD_NO_TABLES)   // no OS at all, as on an Intel Mac (tests/test_native_no_tables.py)
#define NATIVE_LINUX 0
#define NATIVE_WINDOWS 0
#define NATIVE_MAC 0
#define NATIVE_OS "none"
#elif defined(_WIN32)
#define NATIVE_LINUX 0
#define NATIVE_WINDOWS 1
#define NATIVE_MAC 0
#define NATIVE_OS "Windows"
#elif defined(__APPLE__)
#define NATIVE_LINUX 0
#define NATIVE_WINDOWS 0
#if defined(__aarch64__)
#define NATIVE_MAC 1            // Apple Silicon (arm64 and arm64e)
#else
#define NATIVE_MAC 0            // Intel Macs: nothing native is ported
#endif
#define NATIVE_OS "macOS"
#else
#define NATIVE_LINUX 1
#define NATIVE_WINDOWS 0
#define NATIVE_MAC 0
#define NATIVE_OS "Linux"
#endif

// Tables

#define NATIVE_MAX_FNS 28
#define NATIVE_MAX_DATA 8
#define NATIVE_MAX_PATCHES 16

// A function (or its start), or a constant: {addr, len, fnv}. Linux and macOS vaddr, Windows RVA.
struct native_fn {
    uintptr_t addr;
    size_t len;
    uint64_t fnv;
};
// The first bytes, START(...), which hook() moves to the trampoline. x86-64: 14 or more, whole
// instructions, nothing rip-relative, no relative jumps or calls. arm64: exactly 16, no branches or
// pc-relative loads.
struct native_start {
    const uint8_t *p;
    size_t n;
};
// A fixed rewrite of a few bytes: FROM(...) must be there, TO(...) goes there.
struct native_patch {
    uintptr_t addr;
    const uint8_t *from;
    size_t nfrom;
    const uint8_t *to;
    size_t nto;
};
struct native_build {
    const char *version;                      // as BUILDS has it ("2.0.101989"); {0} ends the list
    struct native_fn fn[NATIVE_MAX_FNS];      // code, indexed by the plugin's own enum
    struct native_start start[NATIVE_MAX_FNS];// for each function it hooks
    struct native_fn data[NATIVE_MAX_DATA];   // constants it relies on, in Phoenix's read-only data
    struct native_patch patch[NATIVE_MAX_PATCHES];
};
// A function this OS doesn't need, in the middle of the others: [DL_WAIT] = NOT_HERE. A row that is just missing
// keeps the plugin off.
#define NATIVE_AWAY 1
#define NOT_HERE {0, 0, NATIVE_AWAY}
#define NATIVE_BYTES(...) (const uint8_t[]){__VA_ARGS__}, sizeof((const uint8_t[]){__VA_ARGS__})
#define START(...) {NATIVE_BYTES(__VA_ARGS__)}
#define FROM(...) NATIVE_BYTES(__VA_ARGS__)
#define TO(...) NATIVE_BYTES(__VA_ARGS__)
// an arm64 instruction word, as its 4 bytes in memory
#define A64(x) (x) & 0xff, ((x) >> 8) & 0xff, ((x) >> 16) & 0xff, (uint32_t)(x) >> 24

struct native_plugin {
    const char *name;                    // NAME in plugins/<plugin>/plugin.py: its switch in native-state.txt
    const struct native_build *builds;   // this OS's table, ended by {NULL}
    // fn[0..nfn) and data[0..ndata) must be in every build entry, or say NOT_HERE. Entries past those are optional:
    // checked where present, and install has to look whether they are.
    int nfn, ndata;
    // Called once at start, if the build fits, even when the plugin is off: a hook that checks
    // native_on() each time makes the switch work live. A plugin read only at start does nothing
    // then (RESTART_NEEDED in its plugin.py).
    void (*install)(const struct native_build *b);
    struct native_plugin *prev;          // the list (see NATIVE_PLUGIN)
    const struct native_build *b;        // the entry for the running build, once checked
};

// Registers a plugin, at the end of its native.c. Each links to the one before it:
//     NATIVE_PLUGIN(my_plugin, "MyPlugin", MY_BUILDS, MY_NFN, MY_NDATA, my_install);
//     #undef NATIVE_PLUGINS
//     #define NATIVE_PLUGINS (&my_plugin)
#define NATIVE_PLUGIN(var, name_, builds_, nfn_, ndata_, install_) \
    static struct native_plugin var = {name_, builds_, nfn_, ndata_, install_, NATIVE_PLUGINS, NULL}
#define NATIVE_PLUGINS NULL

// The same for a plugin that is only byte patches (FROM/TO in its native.addr.h), written at start
// if it's on. what_ says what they do, for the log. Its install is var##_install.
#define NATIVE_PATCH_PLUGIN(var, name_, builds_, nfn_, ndata_, what_) \
    static void var##_install(const struct native_build *b) { \
        if (!native_on(name_)) return; \
        if (native_patch_all(b)) fprintf(stderr, "[oncord] " name_ ": couldn't patch, off\n"); \
        else LOG(name_ ": " what_ "\n"); \
    } \
    NATIVE_PLUGIN(var, name_, builds_, nfn_, ndata_, var##_install)

// What plugins call

// Is the plugin on? Cheap enough to call per frame.
static int native_on(const char *name) { return plugin_on(name); }

// Function i of the plugin's build (cast it to its type to call it).
#define NATIVE_AT(b, i) CODE(base + (b)->fn[i].addr)
// A data entry: its address in memory.
#define NATIVE_DATA(b, i) ((const void *)(base + (b)->data[i].addr))

// Hooks function i with its START bytes. Returns the trampoline, or NULL if it couldn't.
__attribute__((unused)) static void *native_hook(const struct native_build *b, int i, void *detour) {
    const struct native_start *s = &b->start[i];
    if (!s->p) return NULL;
    return hook(NATIVE_AT(b, i), s->p, s->n, detour);
}

// Writes bytes into Phoenix's code.
#if NATIVE_MAC
static int native_poke(uint8_t *at_, const uint8_t *bytes, size_t n) {
    return write_code(RAW(at_), bytes, n);
}
#elif defined(__APPLE__)
static int native_poke(uint8_t *at_, const uint8_t *bytes, size_t n) {
    (void)at_;
    (void)bytes;
    (void)n;
    return -1;
}
#else
static int native_poke(uint8_t *at_, const uint8_t *bytes, size_t n) {
    if (make_writable(at_, n, 1)) return -1;
    memcpy(at_, bytes, n);
    make_writable(at_, n, 0);
    __builtin___clear_cache((char *)at_, (char *)at_ + n);
    return 0;
}
#endif

static int native_patch_fits(const struct native_patch *p) {
    return p->nfrom && p->nfrom == p->nto && p->addr >= code_start && p->addr + p->nfrom <= code_end &&
        !memcmp((const uint8_t *)(base + p->addr), p->from, p->nfrom);
}

// Applies every patch of the build, all or none. 0 when done.
static int native_patch_all(const struct native_build *b) {
    size_t n = 0;
    while (n < NATIVE_MAX_PATCHES && b->patch[n].addr) n++;
    for (size_t i = 0; i < n; i++)
        if (!native_patch_fits(&b->patch[i])) return -1;
    for (size_t i = 0; i < n; i++)
        if (native_poke((uint8_t *)(base + b->patch[i].addr), b->patch[i].to, b->patch[i].nto)) {
            while (i--) native_poke((uint8_t *)(base + b->patch[i].addr), b->patch[i].from, b->patch[i].nfrom);
            return -1;
        }
    return 0;
}

// The plugins

#include "plugins.list"

static struct native_plugin *const native_plugin_list = NATIVE_PLUGINS;

// The index of the first entry that doesn't fit (data: 100 + index, a patch: 200 + index), or -1
static int native_misfit(const struct native_plugin *p, const struct native_build *b) {
    for (int i = 0; i < NATIVE_MAX_FNS; i++) {
        const struct native_fn *f = &b->fn[i];
        if (!f->addr && (i >= p->nfn || f->fnv == NATIVE_AWAY)) continue;
        if (!f->addr || f->addr < code_start || f->addr + f->len > code_end ||
            fnv1a((const uint8_t *)(base + f->addr), f->len) != f->fnv)
            return i;
        const struct native_start *s = &b->start[i];
        if (s->p && (s->n > f->len || memcmp((const uint8_t *)(base + f->addr), s->p, s->n)))
            return i;
    }
    // data is in the image whose functions were just checked, so its address is mapped
    for (int i = 0; i < NATIVE_MAX_DATA; i++) {
        const struct native_fn *f = &b->data[i];
        if (!f->addr && i >= p->ndata) continue;
        if (!f->addr || fnv1a((const uint8_t *)(base + f->addr), f->len) != f->fnv) return 100 + i;
    }
    for (int i = 0; i < NATIVE_MAX_PATCHES && b->patch[i].addr; i++)
        if (!native_patch_fits(&b->patch[i])) return 200 + i;
    return -1;
}

// The entry of the running build. In a Phoenix without tables, FIND_BASE's with the places that core/found.c found: a
// row that isn't there is empty, so it keeps the plugin off if the plugin needs it.
static const struct native_build *native_entry(const struct native_build *builds) {
    const struct native_build *b = builds;
    while (b && b->version && strcmp(b->version, table_version())) b++;
    if (!b || !b->version) return NULL;
    if (!found_in_use) return b;
    struct native_build *n = malloc(sizeof *n);
    if (!n) return NULL;
    *n = *b;
    n->version = B->version;
    for (int i = 0; i < NATIVE_MAX_FNS + NATIVE_MAX_DATA; i++) {
        struct native_fn *f = i < NATIVE_MAX_FNS ? &n->fn[i] : &n->data[i - NATIVE_MAX_FNS];
        if (!f->addr) continue;
        struct fn now = {f->addr, f->len, f->fnv};
        if (!here(&now)) {
            now = (struct fn){0};
            if (i < NATIVE_MAX_FNS) n->start[i].p = NULL;
        }
        *f = (struct native_fn){now.addr, now.len, now.fnv};
    }
    for (int i = 0; i < NATIVE_MAX_PATCHES && n->patch[i].addr; i++) {
        struct native_patch *p = &n->patch[i];
        uint8_t *bytes = p->nfrom == p->nto ? malloc(2 * p->nfrom) : NULL;
        if (!bytes) return NULL;
        memcpy(bytes, p->from, p->nfrom);
        memcpy(bytes + p->nfrom, p->to, p->nto);
        p->from = bytes;
        p->to = bytes + p->nfrom;
        if (!patch_here(&p->addr, bytes, bytes + p->nfrom, p->nfrom)) return NULL;   // all or none
    }
    return n;
}

// Finds and checks each plugin's entry for the running build. Must run before any hook goes in: a
// hook changes the bytes a later check would read.
static void native_plugins_check(void) {
    for (struct native_plugin *p = native_plugin_list; p; p = p->prev) {
        const struct native_build *b = native_entry(p->builds);
        p->b = NULL;
        if (!b) {
            if (native_on(p->name)) fprintf(stderr, "[oncord] %s: not ported to Phoenix %s on " NATIVE_OS " yet, off\n", p->name, B->version);
            else LOG("%s: not ported to this build\n", p->name);
            set_unfit(p->name);
            continue;
        }
        int bad = native_misfit(p, b);
        if (bad >= 0) {
            fprintf(stderr, "[oncord] %s: %s %d isn't what it was written for, off\n", p->name,
                bad >= 200 ? "patch" : bad >= 100 ? "data"
                                                  : "function",
                bad % 100);
            set_unfit(p->name);
            continue;
        }
        p->b = b;
    }
}

// After oncord's own hooks: installs each plugin that fits.
static void native_plugins_install(void) {
    for (struct native_plugin *p = native_plugin_list; p; p = p->prev)
        if (p->b) p->install(p->b);
}
