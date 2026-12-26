// SPDX-License-Identifier: GPL-3.0-or-later
// A link to an emoji's picture on Discord's CDN is drawn as the emoji. One to a sticker is left out
// while plugin.py says (native-fake-nitro-stickers.txt: sticker id, 1) that the message shows the
// sticker itself.

// Phoenix keeps a message's text as nodes and gets others only for the drawing (message_text.h), so
// copying, editing and replying use the text as it was written.

// Only with nodes that are proven to be laid out as below, see fnl_proven(). Otherwise links stay
// links.

#include "../../preload/native/chat_rows.h"
#include "../../preload/native/message_text.h"

// A node: its kind, then words. In the walk of mentions.h, which jumps by the kind, each reads the words named here;
// a string or list is {capacity, address, length}. The same on every system.
struct fnl_node {
    uint8_t kind, moves;              // moves: of an emoji
    uint64_t w[10];                   // from +8
};
_Static_assert(sizeof(struct fnl_node) == 0x58, "a node");
enum {
    FNL_TEXT = 0,                     // string at w[0]
    FNL_LIST = 16,                    // lists of nodes, one after the other
    FNL_LINE_END = 18,
    FNL_URL = 21,                     // an address as it is: string at w[0]
    FNL_LINK = 22,                    // [nodes](address): string at w[3], nodes at w[6]
    FNL_EMOJI = 31                    // id in w[0], name: string at w[1]
};
#define FNL_KINDS 39
#define FNL_DEEP 16
#define FNL_NAME 32

static struct cr_table *fnl_stickers;

// 1 to 10 are styles, spoilers and headings, 13 to 15 quotes and the like: nodes at w[0]. 11 is
// code: a string.
static int fnl_holds_nodes(uint8_t kind) { return (kind >= 1 && kind <= 10) || (kind >= 13 && kind <= 15); }

// Phoenix's own walk through the nodes proves the layout. In a Phoenix without tables it's only found if all its code is
// the same but for addresses: the size of a node and where it reads each word are in there. Left is the table that says
// which code each kind goes to. Its hash is over their places in the walk, and the same in every build so far.
#if NATIVE_MAC
#define FNL_TABLE_AT 0x15c            // adrp and add: the table, adr: what its steps of 4 bytes count from
#define FNL_TABLE_HASH 0x3253291db2f7d1b8
#elif NATIVE_WINDOWS
#define FNL_TABLE_AT 0x258            // lea rcx, [rip + the table]
#define FNL_TABLE_HASH 0xedd02eae2306d8f6
#else
#define FNL_TABLE_AT 0x1fa
#define FNL_TABLE_HASH 0xf059b004e70f2919
#endif
static int fnl_proven(const uint8_t *walk) {
    const uint8_t *code = walk + FNL_TABLE_AT, *table;
    uint32_t places[FNL_KINDS];
#if NATIVE_MAC
    uint32_t w[3];
    uint16_t steps[FNL_KINDS];
    memcpy(w, code, sizeof w);
    if ((w[0] & 0x9f000000) != 0x90000000 || (w[1] & 0xffc00000) != 0x91000000 || (w[2] & 0x9f000000) != 0x10000000) return 0;
    int64_t pages = (int64_t)((uint64_t)((w[0] >> 5 & 0x7ffff) << 2 | (w[0] >> 29 & 3)) << 43) >> 43;
    table = (const uint8_t *)(((uintptr_t)code & ~(uintptr_t)0xfff) + (uintptr_t)(pages * 4096) + (w[1] >> 10 & 0xfff));
    uint32_t from = FNL_TABLE_AT + 8 + ((w[2] >> 5 & 0x7ffff) << 2 | (w[2] >> 29 & 3));
    if (!mem_read(steps, table, sizeof steps)) return 0;
    for (int i = 0; i < FNL_KINDS; i++) places[i] = from + 4u * steps[i];
#else
    int32_t to;
    if (code[0] != 0x48 || code[1] != 0x8d || code[2] != 0x0d) return 0;
    memcpy(&to, code + 3, 4);
    table = code + 7 + to;
    if (!mem_read(places, table, sizeof places)) return 0;
    for (int i = 0; i < FNL_KINDS; i++) places[i] += (uint32_t)(uintptr_t)table - (uint32_t)(uintptr_t)walk;
#endif
    return fnv1a((const uint8_t *)places, sizeof places) == FNL_TABLE_HASH;
}

static void fnl_say_active(int pid);

// Should a message hold something that can't be, links stay links until Discord starts again.
static int fnl_off;
static int fnl_odd(void) {
    if (!__atomic_exchange_n(&fnl_off, 1, __ATOMIC_RELAXED)) {
        fprintf(stderr, "[oncord] FakeNitro: a message isn't made as expected, links stay links\n");
        fnl_say_active(0);
    }
    return 0;
}
#define FNL_MOST (1 << 20)

// A string or list is {capacity, address, length}, with things that start at multiples of `align`.
static int fnl_fits(const uint64_t *w, uint64_t align) {
    if (!w[2]) return 1;
    return (w[2] <= FNL_MOST && w[0] >= w[2] && w[1] > 0xffff && w[1] >> 56 == 0 && !(w[1] % align)) || fnl_odd();
}

// What is in them is looked at when it's their turn.
static int fnl_nodes_fit(const struct fnl_node *in, size_t n) {
    for (size_t i = 0; i < n; i++) {
        const struct fnl_node *k = &in[i];
        if (k->kind >= FNL_KINDS) return fnl_odd();
        if ((k->kind == FNL_TEXT || k->kind == FNL_URL) && !fnl_fits(k->w, 1)) return 0;
        if ((fnl_holds_nodes(k->kind) || k->kind == FNL_LIST) && !fnl_fits(k->w, 8)) return 0;
        if (k->kind == FNL_LINK && (!fnl_fits(k->w + 3, 1) || !fnl_fits(k->w + 6, 8))) return 0;
    }
    return 1;
}

static const char *fnl_string(const uint64_t *w, size_t *n) {
    *n = (size_t)w[2];
    return (const char *)(uintptr_t)w[1];
}

struct fnl_picture {
    int sticker, moves;
    uint64_t id;
    char name[FNL_NAME + 1];
};

static int fnl_skip(const char **s, size_t *n, const char *what) {
    size_t k = strlen(what);
    if (*n < k || memcmp(*s, what, k)) return 0;
    *s += k;
    *n -= k;
    return 1;
}

static void fnl_add_name(char *name, const char *s, size_t n) {
    size_t have = strlen(name);
    for (size_t i = 0; i < n && have < FNL_NAME; i++) {
        char c = s[i], low = (char)(c | 0x20);
        if ((low >= 'a' && low <= 'z') || (c >= '0' && c <= '9') || c == '_') name[have++] = c;
    }
    name[have] = 0;
}

// plugin.py has the same rules (PICTURE).
static int fnl_read(const char *s, size_t n, struct fnl_picture *p) {
    static const char *const endings[] = {"png", "gif", "webp", "jpg", "jpeg", "avif"};
    memset(p, 0, sizeof *p);
    if (!s || !fnl_skip(&s, &n, "https://")) return 0;
    if (!fnl_skip(&s, &n, "cdn.discordapp.com/") && !fnl_skip(&s, &n, "media.discordapp.net/")) return 0;
    p->sticker = fnl_skip(&s, &n, "stickers/");
    if (!p->sticker && !fnl_skip(&s, &n, "emojis/")) return 0;
    size_t digits = 0;
    for (; digits < n && s[digits] >= '0' && s[digits] <= '9'; digits++) {
        if (digits == 19) return 0;
        p->id = p->id * 10 + (uint64_t)(s[digits] - '0');
    }
    if (digits < 17 || s[0] == '0') return 0;
    s += digits;
    n -= digits;
    if (!fnl_skip(&s, &n, ".")) return 0;
    size_t e = 0;
    while (e < n && s[e] != '?') e++;
    int known = 0;
    for (size_t i = 0; i < sizeof endings / sizeof *endings; i++)
        known |= strlen(endings[i]) == e && !memcmp(endings[i], s, e);
    if (!known) return 0;
    p->moves = e == 3 && s[0] == 'g';
    while (e < n) {
        s += e + 1;
        n -= e + 1;
        for (e = 0; e < n && s[e] != '&'; e++) {}
        if (e > 5 && !memcmp(s, "name=", 5) && !p->name[0]) fnl_add_name(p->name, s + 5, e - 5);
        if (e == 13 && !memcmp(s, "animated=true", 13)) p->moves = 1;
    }
    return 1;
}

// 0 if the text has a space: then it's somebody's words, not a name.
static int fnl_text_name(const struct fnl_node *in, size_t n, char *name, int deep) {
    if (!fnl_nodes_fit(in, n)) return 0;
    for (size_t i = 0; i < n; i++) {
        size_t len;
        const char *s = fnl_string(in[i].w, &len);
        if (in[i].kind == FNL_TEXT) {
            for (size_t j = 0; j < len; j++)
                if (s[j] == ' ') return 0;
            fnl_add_name(name, s, len);
        } else if (fnl_holds_nodes(in[i].kind) && deep < FNL_DEEP) {
            if (!fnl_text_name((const struct fnl_node *)s, len, name, deep + 1)) return 0;
        }
    }
    return 1;
}

// Does the text before an address say that it stays one? A backslash, or what is left of
// \[name](address).
static int fnl_stays(const struct fnl_node *before) {
    size_t n;
    if (!before || before->kind != FNL_TEXT) return 0;
    const char *s = fnl_string(before->w, &n);
    return (n && s[n - 1] == '\\') || (n > 1 && s[n - 1] == '(' && s[n - 2] == ']');
}

enum {
    FNL_KEEP,
    FNL_DRAW,
    FNL_DROP
};
static int fnl_swap(const struct fnl_node *in, const struct fnl_node *before, struct fnl_node *out, struct mt_extra **extra) {
    struct fnl_picture p;
    char said[FNL_NAME + 1] = "";
    size_t n;
    const char *s = fnl_string(in->kind == FNL_LINK ? in->w + 3 : in->w, &n);
    if (!fnl_read(s, n, &p) || (in->kind == FNL_URL && fnl_stays(before))) return FNL_KEEP;
    if (p.sticker) return cr_get(fnl_stickers, p.id) ? FNL_DROP : FNL_KEEP;
    if (in->kind == FNL_LINK) {
        const char *inside = fnl_string(in->w + 6, &n);
        if (!fnl_text_name((const struct fnl_node *)inside, n, said, 0)) return FNL_KEEP;
    }
    const char *name = p.name[1] ? p.name : said[0] && said[1] ? said
                                                               : "emoji";
    char *own = mt_new(extra, FNL_NAME + 1);
    if (!own) return FNL_KEEP;
    memcpy(own, name, strlen(name) + 1);
    *out = (struct fnl_node){.kind = FNL_EMOJI, .moves = (uint8_t)p.moves, .w = {p.id, strlen(own), (uint64_t)(uintptr_t)own, strlen(own)}};
    return FNL_DRAW;
}

static const struct fnl_node *fnl_nodes(const struct fnl_node *in, uint64_t *count, struct mt_extra **extra, int deep);

static int fnl_inside(const struct fnl_node *in, struct fnl_node *out, struct mt_extra **extra, int deep) {
    size_t n;
    const void *list = fnl_string(in->w, &n);
    if (fnl_holds_nodes(in->kind)) {
        uint64_t now = n;
        const struct fnl_node *other = fnl_nodes(list, &now, extra, deep + 1);
        if (other == list) return 0;
        *out = *in;
        out->w[1] = (uint64_t)(uintptr_t)other;
        out->w[2] = now;
        return 1;
    }
    if (in->kind != FNL_LIST) return 0;
    const uint64_t (*was)[3] = list;
    uint64_t (*points)[3] = NULL;
    for (size_t i = 0; i < n; i++) {
        if (!fnl_fits(was[i], 8)) return 0;
        uint64_t now = was[i][2];
        const struct fnl_node *of = (const struct fnl_node *)(uintptr_t)was[i][1];
        const struct fnl_node *other = fnl_nodes(of, &now, extra, deep + 1);
        if (other == of) continue;
        if (!points) {
            if (!(points = mt_new(extra, n * sizeof *points))) return 0;
            memcpy(points, was, n * sizeof *points);
        }
        points[i][1] = (uint64_t)(uintptr_t)other;
        points[i][2] = now;
    }
    if (!points) return 0;
    *out = *in;
    out->w[1] = (uint64_t)(uintptr_t)points;
    return 1;
}

// `in` itself if nothing changes. A sticker's link goes with its line.
static const struct fnl_node *fnl_nodes(const struct fnl_node *in, uint64_t *count, struct mt_extra **extra, int deep) {
    struct fnl_node *out = NULL;
    size_t n = (size_t)*count, have = 0;
    if (deep >= FNL_DEEP || !fnl_nodes_fit(in, n)) return in;
    for (size_t i = 0; i < n; i++) {
        struct fnl_node now;
        int is = in[i].kind == FNL_URL || in[i].kind == FNL_LINK ? fnl_swap(&in[i], i ? &in[i - 1] : NULL, &now, extra)
            : fnl_inside(&in[i], &now, extra, deep)              ? FNL_DRAW
                                                                 : FNL_KEEP;
        if (is != FNL_KEEP && !out) {
            if (!(out = mt_new(extra, n * sizeof *out))) return in;
            memcpy(out, in, i * sizeof *out);
            have = i;
        }
        if (is == FNL_DROP) {
            if (have && out[have - 1].kind == FNL_LINE_END) have--;
            else if (!have && i + 1 < n && in[i + 1].kind == FNL_LINE_END) i++;
        } else if (out) out[have++] = is == FNL_DRAW ? now : in[i];
    }
    if (!out) return in;
    *count = have;
    return out;
}

static const void *fnl_text(const void *nodes, uint64_t *count, struct mt_extra **extra) {
    if (!native_on("FakeNitro") || __atomic_load_n(&fnl_off, __ATOMIC_RELAXED)) return nodes;
    uint64_t n = *count;
    if (n > FNL_MOST || (uintptr_t)nodes % 8) return fnl_odd(), nodes;
    const void *other = fnl_nodes(nodes, &n, extra, 0);
    if (other == nodes || __atomic_load_n(&fnl_off, __ATOMIC_RELAXED)) return nodes;
    if (!native_setting_on("FakeNitro", "showLinks", 1)) return nodes;
    *count = n;
    return other;
}

// For plugin.py: links are drawn as what they show in the Phoenix with this pid (0: they aren't).
static void fnl_say_active(int pid) {
    char path[512];
    path_of(path, sizeof path, "native-fake-nitro-active");
    FILE *f = fopen(path, "w");
    if (!f) return;
    fprintf(f, "%d\n", pid);
    fclose(f);
}

static void fnl_install(const struct native_build *b) {
    fnl_stickers = cr_table("native-fake-nitro-stickers.txt");
    int in = fnl_stickers && b->fn[FNIT_PREP].addr && b->fn[FNIT_WALK].addr &&
        fnl_proven((const uint8_t *)(base + b->fn[FNIT_WALK].addr)) && !mt_hook(b, FNIT_PREP, FNIT_D_SITE1);
    if (in) mt_nodes_cb = fnl_text;
    else fprintf(stderr, "[oncord] FakeNitro: the text of messages isn't made as expected, links stay links\n");
    fnl_say_active(in ? (int)getpid() : 0);
}
