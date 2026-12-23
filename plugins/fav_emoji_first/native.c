// SPDX-License-Identifier: GPL-3.0-or-later
// FavoriteEmojiFirst: your favourites first in the ":" suggestions. plugin.py writes the favourites to native-fav-emojis.txt, one a line: a server
// emoji's id, or a normal one's name.
// Phoenix cuts its list before a favourite further down is seen, so it's asked for more, and what is
// over its limit is dropped here, after the favourites have moved to the front.

#include "native.addr.h"

#define FEF_NAME "FavoriteEmojiFirst"
#define FEF_ROW 0x130          // one suggestion
#define FEF_WANT 5000          // more than Discord has emojis
#define FEF_MAX 2000           // favourites read

struct fef_vec {
    size_t cap;
    uint8_t *ptr;
    size_t len;
};
struct fef_row {               // the start of one
    uint64_t custom, id;       // custom 1: a server emoji, with its id
    size_t cap;
    const char *name;
    size_t name_len;
};
struct fef_favs {
    struct nf_data file;
    size_t n;
    struct fef_fav {
        uint64_t id;           // 0: a normal emoji, by name
        char name[64];
        size_t len;
    } e[];
};
static char fef_path[512];

static struct nf_data *fef_parse(FILE *f, const struct nf_data *was) {
    (void)was;
    size_t room = nf_lines(f);
    if (room > FEF_MAX) room = FEF_MAX;
    struct fef_favs *d = calloc(1, sizeof *d + room * sizeof *d->e);
    if (!d) return NULL;
    char *line = NULL;
    size_t cap = 0;
    while (d->n < room && getline(&line, &cap, f) > 0) {
        size_t len = strcspn(line, "\r\n");
        line[len] = 0;
        if (!len || len >= sizeof d->e->name) continue;
        struct fef_fav *e = &d->e[d->n++];
        char *rest;
        uint64_t id = strtoull(line, &rest, 10);
        e->id = !*rest && len >= 15 ? id : 0;   // "100" is an emoji's name
        memcpy(e->name, line, len + 1);
        e->len = len;
    }
    free(line);
    return &d->file;
}
static struct nf_file fef_file = {.path = fef_path, .parse = fef_parse};

static int fef_is_fav(const struct fef_favs *d, const struct fef_row *r) {
    for (size_t i = 0; i < d->n; i++) {
        const struct fef_fav *e = &d->e[i];
        if (r->custom ? e->id == r->id : !e->id && e->len == r->name_len && !memcmp(e->name, r->name, e->len)) return 1;
    }
    return 0;
}

// Moves the favourites to the front; both parts keep Phoenix's order. Returns how many there are.
static size_t fef_sort(const struct fef_favs *d, uint8_t *rows, size_t n) {
    size_t favs = 0;
    uint8_t *others = malloc(n * FEF_ROW);
    if (!others) return 0;
    for (size_t i = 0; i < n; i++) {
        uint8_t *row = rows + i * FEF_ROW;
        if (!fef_is_fav(d, (const struct fef_row *)row)) memcpy(others + (i - favs) * FEF_ROW, row, FEF_ROW);
        else if (favs++ != i) memcpy(rows + (favs - 1) * FEF_ROW, row, FEF_ROW);   // that place was copied already
    }
    memcpy(rows + favs * FEF_ROW, others, (n - favs) * FEF_ROW);
    free(others);
    return favs;
}

typedef struct fef_vec *(*fef_search_fn)(struct fef_vec *out, void *state, void *place, const char *text, size_t text_len,
    size_t limit, void *emoticon, uint8_t flag);
static fef_search_fn fef_orig;
static const struct native_build *fef_b;

#if NATIVE_MAC
// arm64: out comes in x8, and the seven others fit in x0 to x6. So both stubs only move out, to or
// from x7, and jump: nothing of them is on the stack.
__asm__(
    ".text\n.p2align 2\n"
    ".private_extern _oncord_fef_stub\n"
    "_oncord_fef_stub:\n"
    "    mov x7, x8\n"
    "    b _oncord_fef_search\n"
    ".private_extern _oncord_fef_call\n"
    "_oncord_fef_call:\n"
    "    mov x8, x7\n"
    "    adrp x16, _oncord_fef_tramp@PAGE\n"
    "    ldr x16, [x16, _oncord_fef_tramp@PAGEOFF]\n"
    "    br x16\n");
void oncord_fef_stub(void);
void oncord_fef_call(void *state, void *place, const char *text, size_t text_len, size_t limit, void *emoticon,
    uint64_t flag, struct fef_vec *out);
__attribute__((used, visibility("hidden"))) uintptr_t oncord_fef_tramp;
#define FEF_CALL(out, state, place, text, len, limit, emoticon, flag) \
    oncord_fef_call(state, place, text, len, limit, emoticon, flag, out)
#define FEF_DETOUR ((void *)oncord_fef_stub)
#else
#define FEF_CALL(...) fef_orig(__VA_ARGS__)
#define FEF_DETOUR ((void *)fef_search)
#endif

static struct fef_vec *fef_search(struct fef_vec *out, void *state, void *place, const char *text, size_t text_len,
    size_t limit, void *emoticon, uint8_t flag) {
    size_t have = 0;
    if (native_on(FEF_NAME)) {
        nf_enter();
        const struct fef_favs *d = (const struct fef_favs *)nf_get(&fef_file);
        have = d ? d->n : 0;
        nf_leave();
    }
    FEF_CALL(out, state, place, text, text_len, have && limit && limit < FEF_WANT ? FEF_WANT : limit, emoticon, flag);
    if (!have) return out;
    nf_enter();   // again: Phoenix's search can take a while, and nothing old is freed meanwhile
    const struct fef_favs *d = (const struct fef_favs *)nf_get(&fef_file);
    if (d && out->len > 1) fef_sort(d, out->ptr, out->len);
    nf_leave();
    if (limit && out->len > limit) {
        size_t over = out->len - limit;
        out->len = limit;
        ((void (*)(void *, size_t))NATIVE_AT(fef_b, FEF_DROP))(out->ptr + limit * FEF_ROW, over);
    }
    return out;
}
#if NATIVE_MAC
__attribute__((used, visibility("hidden"))) void oncord_fef_search(void *state, void *place, const char *text,
    size_t text_len, size_t limit, void *emoticon, uint64_t flag, struct fef_vec *out) {
    fef_search(out, state, place, text, text_len, limit, emoticon, (uint8_t)flag);
}
#endif

static void fef_install(const struct native_build *b) {
    fef_b = b;
    path_of(fef_path, sizeof fef_path, "native-fav-emojis.txt");
    fef_orig = (fef_search_fn)native_hook(b, FEF_SEARCH, FEF_DETOUR);
#if NATIVE_MAC
    oncord_fef_tramp = (uintptr_t)RAW(fef_orig);
#endif
    LOG(FEF_NAME ": %s\n", fef_orig ? "hooked the suggestions" : "couldn't hook");
}

NATIVE_PLUGIN(fav_emoji_first, "FavoriteEmojiFirst", FEF_BUILDS, FEF_NFN, FEF_NDATA, fef_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&fav_emoji_first)
