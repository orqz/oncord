// SPDX-License-Identifier: GPL-3.0-or-later
// FakeNitro: emojis and stickers that need Nitro can be picked for a message; plugin.py sends a
// link to their picture instead. Only the "needs Nitro" answer for messages is changed to "usable".

// What is unlocked is first written to native-fake-nitro.txt, and stays locked if that fails. The
// file starts with Phoenix's pid, then has a line per thing learned (a later one replaces an
// earlier one):
//   emoji     id  server  1 = animated
//   sticker   id  server  format
//   emojis    channel  server or 0  links: 1, 0 or ?  1 = usable outside their server  1 = animated
//             ones usable
//   stickers  channel  server or 0  links: 1, 0 or ?  1 = usable outside their server
// "links": may you post links with a preview there.

#include "native.addr.h"

#define FNIT_FILE "native-fake-nitro.txt"
#define FNIT_FOR_MESSAGE 3                // `use`
#define FNIT_NEEDS_NITRO 2                // FNIT_EMOJI's answers
#define FNIT_USABLE 0xff
#define FNIT_STICKER_NEEDS_NITRO 1        // FNIT_STICKER's answers
#define FNIT_STICKER_USABLE 0
#define FNIT_LOTTIE 3
#define FNIT_EMBED_LINKS (1ull << 14)
#define FNIT_IDS 32768                    // emojis and stickers it can remember, a power of 2
#define FNIT_CHANNELS 64
#define FNIT_LOOK_MS 1000                 // the picker asks per sticker; permissions are looked up this often

typedef uint8_t (*fnit_emoji_fn)(const uint8_t *where, uint64_t server, const void *roles, uint64_t nroles, const uint8_t *emoji);
typedef uint8_t (*fnit_sticker_fn)(const uint8_t *where, const uint8_t *sticker);
typedef void *(*fnit_where_fn)(void *out, void *store, uint64_t channel, uint32_t use);
typedef uint64_t (*fnit_allowed_fn)(void *store, uint64_t channel);

static fnit_emoji_fn fnit_orig_emoji;
static fnit_sticker_fn fnit_orig_sticker;
static fnit_where_fn fnit_orig_where;
static fnit_allowed_fn fnit_allowed;

// All below is under this lock, the writing to the file too.
static char fnit_busy;
static FILE *fnit_file;                   // kept open: a server's emojis are written one by one while you scroll
static uint64_t fnit_ids[FNIT_IDS];       // what is in the file, hashed
static size_t fnit_nids;
static struct fnit_channel {
    char kind;                            // 'e' or 's'
    uint64_t id;
    char line[112];
} fnit_channels[FNIT_CHANNELS];
static size_t fnit_next_channel;

// Writes a line at once. 0 if it couldn't.
static int fnit_write(const char *line) {
    if (!fnit_file) {
        char path[512], first[24];
        path_of(path, sizeof path, FNIT_FILE);
        fnit_file = fopen(path, "w");
        if (!fnit_file) return 0;
#if !NATIVE_WINDOWS   // oncord's own FILE there doesn't hold anything back
        setvbuf(fnit_file, NULL, _IONBF, 0);
#endif
        snprintf(first, sizeof first, "%ld\n", (long)getpid());
        fputs(first, fnit_file);
    }
    fputs(line, fnit_file);
    return !ferror(fnit_file);
}

// Makes sure this emoji or sticker is in the file. 0 if it isn't.
static int fnit_note(const char *kind, uint64_t id, uint64_t server, int detail) {
    if (!id) return 0;
    int ok = 1;
    lock(&fnit_busy);
    size_t i = (size_t)((id * 0x9e3779b97f4a7c15ull) >> 49);
    while (fnit_ids[i] && fnit_ids[i] != id) i = (i + 1) & (FNIT_IDS - 1);
    if (!fnit_ids[i]) {
        char line[80];
        snprintf(line, sizeof line, "%s\t%llu\t%llu\t%d\n", kind, (unsigned long long)id, (unsigned long long)server, detail);
        ok = fnit_nids < FNIT_IDS / 4 * 3 && fnit_write(line);
        if (ok) {
            fnit_ids[i] = id;
            fnit_nids++;
        }
    }
    unlock(&fnit_busy);
    return ok;
}

// Notes what may be used in a channel, if that isn't what the file says already.
static void fnit_note_channel(char kind, void *store, uint64_t channel, uint64_t server, int everywhere, int animated) {
    if (!store || !channel) return;
    char links = '1', line[112];
    if (server) {
        uint64_t may = fnit_allowed(store, channel);
        if (!may) links = '?';   // none at all: Phoenix doesn't know yet
        else if (!(may & FNIT_EMBED_LINKS)) links = '0';
    }
    int n = snprintf(line, sizeof line, "%s\t%llu\t%llu\t%c\t%d", kind == 'e' ? "emojis" : "stickers",
        (unsigned long long)channel, (unsigned long long)server, links, everywhere);
    snprintf(line + n, sizeof line - (size_t)n, kind == 'e' ? "\t%d\n" : "\n", animated);
    lock(&fnit_busy);
    size_t i = 0;
    while (i < FNIT_CHANNELS && (fnit_channels[i].kind != kind || fnit_channels[i].id != channel)) i++;
    if (i == FNIT_CHANNELS) {
        i = fnit_next_channel;
        fnit_next_channel = (i + 1) % FNIT_CHANNELS;
        fnit_channels[i].line[0] = 0;
    }
    if (strcmp(fnit_channels[i].line, line) && fnit_write(line)) {
        fnit_channels[i].kind = kind;
        fnit_channels[i].id = channel;
        memcpy(fnit_channels[i].line, line, sizeof line);
    }
    unlock(&fnit_busy);
}

static uint64_t fnit_u64(const uint8_t *p, size_t at_) { return *(const uint64_t *)(p + at_); }

static uint8_t fnit_emoji(const uint8_t *where, uint64_t server, const void *roles, uint64_t nroles, const uint8_t *emoji) {
    uint8_t is = fnit_orig_emoji(where, server, roles, nroles, emoji);
    if (is != FNIT_NEEDS_NITRO || where[FNIT_W_USE] != FNIT_FOR_MESSAGE || !emoji[0] || !native_on("FakeNitro")) return is;
    return fnit_note("emoji", fnit_u64(emoji, FNIT_E_ID), server, emoji[FNIT_E_ANIMATED] & 1) ? FNIT_USABLE : is;
}

static void *fnit_where(void *out, void *store, uint64_t channel, uint32_t use) {
    void *r = CALL_OUT(fnit_orig_where, out, store, channel, use);
    const uint8_t *w = out;
    if ((uint8_t)use == FNIT_FOR_MESSAGE && native_on("FakeNitro"))
        fnit_note_channel('e', store, channel, w[FNIT_W_SERVER] ? fnit_u64(w, FNIT_W_SERVER_ID) : 0,
            w[FNIT_W_EVERYWHERE] & 1, w[FNIT_W_ANIMATED] & 1);
    return r;
}

static uint8_t fnit_sticker(const uint8_t *where, const uint8_t *sticker) {
    static uint64_t last;      // the channel looked up last, and when: only to save time, so no lock
    static long long last_at;
    static int last_everywhere;
    uint8_t is = fnit_orig_sticker(where, sticker);
    uint64_t in = fnit_u64(where, FNIT_SW_SERVER);
    if (is > FNIT_STICKER_NEEDS_NITRO || in > 1 || !native_on("FakeNitro")) return is;
    uint64_t channel = fnit_u64(where, FNIT_SW_CHANNEL);
    int everywhere = where[FNIT_SW_EVERYWHERE] & 1;
    long long now = nf_now_ms();
    if (channel != __atomic_load_n(&last, __ATOMIC_RELAXED) || everywhere != __atomic_load_n(&last_everywhere, __ATOMIC_RELAXED) ||
        now - __atomic_load_n(&last_at, __ATOMIC_RELAXED) >= FNIT_LOOK_MS) {
        fnit_note_channel('s', (void *)fnit_u64(where, FNIT_SW_STORE), channel, in ? fnit_u64(where, FNIT_SW_SERVER_ID) : 0,
            everywhere, 0);
        __atomic_store_n(&last, channel, __ATOMIC_RELAXED);
        __atomic_store_n(&last_everywhere, everywhere, __ATOMIC_RELAXED);
        __atomic_store_n(&last_at, now, __ATOMIC_RELAXED);
    }
    uint8_t format = sticker[FNIT_S_FORMAT];
    if (is != FNIT_STICKER_NEEDS_NITRO || !sticker[FNIT_S_SERVER] || !format || format == FNIT_LOTTIE || format > 4) return is;
    return fnit_note("sticker", fnit_u64(sticker, FNIT_S_ID), fnit_u64(sticker, FNIT_S_SERVER_ID), format) ? FNIT_STICKER_USABLE : is;
}

#if NATIVE_MAC
// arm64: `out` comes in x8; the stub hands it on as the last argument
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_fnit_where_thunk\n"
    "_oncord_fnit_where_thunk:\n"        // where(out: x8, store: x0, channel: x1, use: w2)
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_fnit_where\n");
void oncord_fnit_where_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_fnit_where(void *out, void *store, uint64_t channel, uint32_t use) {
    return fnit_where(out, store, channel, use);
}
#define FNIT_WHERE_DETOUR ((void *)oncord_fnit_where_thunk)
#else
#define FNIT_WHERE_DETOUR ((void *)fnit_where)
#endif

// What a channel allows must be noted before anything is unlocked, so its hook goes in first.
static void fnit_install(const struct native_build *b) {
    fnit_allowed = (fnit_allowed_fn)NATIVE_AT(b, FNIT_ALLOWED);
    fnit_orig_where = (fnit_where_fn)native_hook(b, FNIT_WHERE, FNIT_WHERE_DETOUR);
    if (fnit_orig_where) fnit_orig_emoji = (fnit_emoji_fn)native_hook(b, FNIT_EMOJI, (void *)fnit_emoji);
    if (fnit_orig_emoji) fnit_orig_sticker = (fnit_sticker_fn)native_hook(b, FNIT_STICKER, (void *)fnit_sticker);
    if (!fnit_orig_sticker) fprintf(stderr, "[oncord] FakeNitro: couldn't hook everything, some stay locked\n");
    else LOG("FakeNitro: hooked the emoji and sticker checks\n");
}

NATIVE_PLUGIN(fake_nitro, "FakeNitro", FNIT_BUILDS, FNIT_NFN, FNIT_NDATA, fnit_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&fake_nitro)
